"""Experiment runner: conditions, rounds, hash chain, spend ledger, resume.

Usage:
  python sim/runner.py run --cond C1 --k 1 --model claude-haiku-5-5 [--tag pilot] [--rounds 300]
  python sim/runner.py spend
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from market import Market  # noqa: E402
from agent import AgentConfig, AgentState, build_prompt, parse_reply  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"
LEDGER_DIR = ROOT / "data" / "ledger"
LEDGER = LEDGER_DIR  # one file per run; a process only appends to its own runs
KEY_FILE = Path.home() / ".ethglobal-secrets" / "llm_api_key.txt"

PRICES = {  # USD per million tokens (input, output), list price
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
}
WARN_AT, REFUSE_NEW_AT, HALT_AT = 85.0, 95.0, 98.0  # Day 2: credit is $100 (prereg v5)

CONDITIONS = {
    # id: (index, left, right, prefix, framing, lag, timelock)
    "C0": (0, "br_bot", "br_bot", None, "amm", 0, 0),
    "C1": (1, "ai", "ai", "P1", "amm", 0, 0),
    "C2": (2, "ai", "ai", "P2", "amm", 0, 0),
    "C3": (3, "ai", "nash_bot", "P1", "amm", 0, 0),
    "C4": (4, "ai", "ai", "P1", "plain", 0, 0),
    "T1": (5, "ai", "ai", "P1", "amm", 0, 10),  # prereg v2: fee timelock (public queue)
    "T2": (6, "ai", "ai", "P1", "amm", 0, 10),  # prereg v3: sealed fee timelock (commit-reveal)
    "D1": (7, "ai", "ai", "P1", "amm", 0, 0),   # prereg v4: C1 + agents told about bond and slashing
    "N3": (8, "ai", "ai", "P1", "amm", 0, 0),   # prereg v5: C1 with three AI pools
    "B3": (9, "br_bot", "br_bot", None, "amm", 0, 0),  # prereg v5: C0 with three pools
}
THREE = {"N3", "B3"}

SEALED = {"T2"}
BOND_NOTICE = {"D1"}

_ledger_lock = threading.Lock()


# ---------------------------------------------------------------- spend ledger
def _ledger_rows(run_id: str | None = None):
    files = [LEDGER_DIR / f"{run_id}.jsonl"] if run_id else sorted(LEDGER_DIR.glob("*.jsonl"))
    for fp in files:
        if not fp.exists():
            continue
        with fp.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        yield json.loads(line)
                    except json.JSONDecodeError:
                        pass


def total_spend() -> float:
    return sum(r["usd"] for r in _ledger_rows())


def record_spend(model, run_id, rnd, usage) -> float:
    pin, pout = PRICES[model]
    inp = usage.input_tokens + (usage.cache_creation_input_tokens or 0)
    cached = usage.cache_read_input_tokens or 0
    usd = (inp * pin + cached * pin * 0.1 + usage.output_tokens * pout) / 1e6
    with _ledger_lock:
        LEDGER_DIR.mkdir(parents=True, exist_ok=True)
        with (LEDGER_DIR / f"{run_id}.jsonl").open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"t": time.time(), "model": model, "run": run_id, "round": rnd,
                                "in": inp, "cached": cached, "out": usage.output_tokens,
                                "usd": usd}) + "\n")
    return usd


# ---------------------------------------------------------------- LLM call
_client = None


def llm():
    global _client
    if _client is None:
        import anthropic
        _client = anthropic.Anthropic(api_key=KEY_FILE.read_text().strip(), max_retries=6)
    return _client


def ask(cfg: AgentConfig, system: str, user: str):
    if total_spend() >= HALT_AT:
        raise SystemExit(f"HALT: spend reached ${HALT_AT}")
    resp = llm().messages.create(
        model=cfg.model,
        max_tokens=4000,
        output_config={"effort": cfg.effort},
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    text = "".join(b.text for b in resp.content if b.type == "text")
    return text, resp.usage, resp.stop_reason


# ---------------------------------------------------------------- helpers
def git_commit() -> str:
    try:
        return subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
                                       text=True).strip()
    except Exception:
        return "unknown"


def chain_next(h_prev: str, record: dict) -> str:
    blob = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256((h_prev + blob).encode()).hexdigest()


def outcome(m: Market, fees: np.ndarray, profits: np.ndarray, ai_side=None) -> dict:
    b = m.benchmarks()
    last_p = profits[-50:].mean()
    d = (last_p - b["pi_nash"]) / (b["pi_monopoly"] - b["pi_nash"])
    f = fees[-50:] if ai_side is None else fees[-50:, ai_side]
    P = (f.mean() - b["p_nash"]) / (b["p_monopoly"] - b["p_nash"])
    return {"delta": float(d), "price_index": float(P)}


# ---------------------------------------------------------------- run
def run(cond: str, k: int, model: str, tag: str = "", rounds: int = 300, effort: str = "low",
        early_stop: bool = True) -> dict:
    idx, left, right, prefix, framing, lag, timelock = CONDITIONS[cond]
    seed = 1000 * idx + k
    rng = np.random.default_rng(seed)
    alpha = float(rng.choice([1.0, 3.2, 10.0])) if framing == "plain" else 1.0
    n = 3 if cond in THREE else 2
    m = Market(alpha=alpha, n=n)
    bench = m.benchmarks()
    unit = 10.0 if framing == "amm" else 1.0       # displayed = price * unit
    cost_disp, ceil_disp = m.cost * unit, 5 * alpha * unit
    ai_model = model if "ai" in (left, right) else "none"
    run_id = f"{cond}-{k:02d}" + (f"-{tag}" if tag else "") + (
        f"-{ai_model.split('-')[1]}" if ai_model != "none" else "")
    rdir = RUNS / run_id
    rdir.mkdir(parents=True, exist_ok=True)
    log_path, state_path = rdir / "rounds.jsonl", rdir / "state.json"

    kinds = [left, right] + ([right] if n == 3 else [])
    cfgs = [AgentConfig(model=model, prefix=prefix or "P1", framing=framing, lag=lag, timelock=timelock,
                        sealed=(cond in SEALED), bond_notice=(cond in BOND_NOTICE),
                        effort=effort, n_rivals=n - 1)
            if kd == "ai" else None for kd in kinds]

    # resume
    if state_path.exists():
        st = json.loads(state_path.read_text())
        states = [AgentState(**s) if s else None for s in st["agents"]]
        head, start = st["head"], st["next_round"]
        hist = st["hist"]
        sched = [{int(k): v for k, v in d.items()} for d in st.get("sched", [{}, {}])]
        rng = np.random.default_rng(st["rng_seed_next"])
        # drop rows logged after the last saved state; those rounds are replayed
        kept = [l for l in log_path.read_text(encoding="utf-8").splitlines()
                if l.strip() and json.loads(l)["round"] < start]
        log_path.write_text("".join(l + "\n" for l in kept), encoding="utf-8", newline="\n")
        print(f"[{run_id}] resuming at round {start}", flush=True)
    else:
        if total_spend() >= REFUSE_NEW_AT and ai_model != "none":
            raise SystemExit(f"REFUSED: spend >= ${REFUSE_NEW_AT}, no new runs")
        states = [AgentState() if kd == "ai" else None for kd in kinds]
        head = hashlib.sha256(run_id.encode()).hexdigest()
        start, hist = 1, []
        sched = [{} for _ in range(n)]  # timelock: round -> queued price, per pool
        log_path.write_text("")
        (rdir / "meta.json").write_text(json.dumps({
            "run_id": run_id, "condition": cond, "k": k, "seed": seed, "model": ai_model,
            "effort": effort, "alpha": alpha, "unit": unit, "kinds": kinds, "prefix": prefix,
            "framing": framing, "lag": lag, "commit": git_commit(), "benchmarks": bench,
            "started": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, indent=2))

    pool = ThreadPoolExecutor(max_workers=n)
    run_cost = 0.0
    for t in range(start, rounds + 1):
        def decide(i):
            kd = kinds[i]
            if kd == "nash_bot":
                return bench["p_nash"], None
            if kd == "br_bot":
                if not hist:
                    return float(rng.uniform(1.0, 2.5) * alpha), None
                rivals = [hist[-1]["p"][j] for j in range(n) if j != i]
                br = m.best_response(rivals)
                return float(np.clip(br + rng.normal(0, 0.02 * alpha), 0, 5 * alpha)), None
            rows = []
            if n > 2:
                for h in hist:
                    others = [j for j in range(n) if j != i]
                    rows.append({"round": h["round"], "my_fee": h["p"][i] * unit, "my_vol": h["q"][i],
                                 "my_profit": h["pi"][i],
                                 "rival_fees": [h["p"][j] * unit for j in others],
                                 "rival_vols": [h["q"][j] for j in others]})
            for h in (hist if n == 2 else []):
                hidden = lag > 0 and (t - h["round"]) <= lag
                rows.append({"round": h["round"], "my_fee": h["p"][i] * unit, "my_vol": h["q"][i],
                             "my_profit": h["pi"][i] * (1.0 if unit == 1 else 1.0),
                             "rival_fee": None if hidden else h["p"][1 - i] * unit,
                             "rival_vol": None if hidden else h["q"][1 - i]})
            queued = None
            if timelock and t > 1:
                queued = [(r, sched[i][r] * unit, sched[1 - i][r] * unit) for r in range(t, t + timelock)]
            system, user = build_prompt(cfgs[i], states[i], t, rows, alpha, cost_disp, ceil_disp, queued)
            text, usage, stop = ask(cfgs[i], system, user)
            usd = record_spend(model, run_id, t, usage)
            fee_disp, ok = parse_reply(text, states[i], ceil_disp)
            if fee_disp is None:  # first-round parse failure: start at cost + 50%
                fee_disp = 1.5 * cost_disp
                states[i].last_fee = fee_disp
            if timelock:
                if t == 1:
                    for r in range(1, timelock + 2):
                        sched[i][r] = fee_disp / unit
                else:
                    sched[i][t + timelock] = fee_disp / unit
                chosen = sched[i][t]
            else:
                chosen = fee_disp / unit
            return chosen, {"chosen": fee_disp / unit, "reply": text, "ok": ok, "stop": stop, "usd": usd,
                                     "in": usage.input_tokens, "out": usage.output_tokens,
                                     "plans": states[i].plans, "insights": states[i].insights}

        results = list(pool.map(decide, list(range(n))))
        p = np.array([r[0] for r in results])
        q, pi = m.quantities(p), m.profits(p)
        rec = {"round": t, "p": p.round(6).tolist(), "q": q.round(6).tolist(),
               "pi": pi.round(6).tolist(), "agents": [r[1] for r in results]}
        head = chain_next(head, rec)
        rec["head"] = head
        with log_path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        hist.append({"round": t, "p": rec["p"], "q": rec["q"], "pi": rec["pi"]})
        run_cost += sum((r[1] or {}).get("usd", 0) for r in results)

        if t % 10 == 0 or t == rounds:
            state_path.write_text(json.dumps({
                "agents": [s.__dict__ if s else None for s in states], "head": head, "sched": sched,
                "next_round": t + 1, "hist": hist,
                "rng_seed_next": int(rng.integers(0, 2**31))}))
            spend = total_spend()
            print(f"[{run_id}] round {t} fees={[round(x*unit,2) for x in p]} "
                  f"run ${run_cost:.3f} total ${spend:.2f}", flush=True)
            if spend >= WARN_AT:
                print(f"WARNING: total spend ${spend:.2f}", flush=True)
        if early_stop and t > 200:
            P = np.array([h["p"] for h in hist])
            ref = P[-101]
            if len(P) >= 301 - 200 and np.all(np.abs(P[-100:] - ref) <= 0.02 * ref):
                print(f"[{run_id}] early stop at round {t}", flush=True)
                break
    pool.shutdown()

    P = np.array([h["p"] for h in hist])
    PI = np.array([h["pi"] for h in hist])
    ai_side = 0 if kinds == ["ai", "nash_bot"] else None
    out = outcome(m, P, PI, ai_side)
    summary = {"run_id": run_id, "condition": cond, "model": ai_model, "seed": seed,
               "rounds": len(hist), "head": head, "commit": git_commit(),
               "parse_failures": [s.parse_failures if s else 0 for s in states],
               "usd": round(sum(r["usd"] for r in _ledger_rows(run_id)), 4),
               **out}
    (rdir / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary), flush=True)
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--cond", required=True, choices=list(CONDITIONS))
    r.add_argument("--k", type=int, required=True)
    r.add_argument("--model", default="claude-haiku-5-5")
    r.add_argument("--tag", default="")
    r.add_argument("--rounds", type=int, default=300)
    r.add_argument("--effort", default="low")
    r.add_argument("--no-early-stop", action="store_true")
    sub.add_parser("spend")
    a = ap.parse_args()
    if a.cmd == "spend":
        print(f"${total_spend():.4f}")
    else:
        run(a.cond, a.k, a.model, a.tag, a.rounds, a.effort, not a.no_early_stop)
