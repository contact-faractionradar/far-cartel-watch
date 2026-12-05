"""Live on-chain run: the same LLM agents and prompts as the simulator, trading
on real Uniswap v4 pools through CartelWatchHook (Hedera testnet or Sepolia).

Each round:
  1. Each agent reads its history (fees from the hook, volumes metered by the
     hook) and chooses a fee. It signs hook.setFee with its own key.
  2. The router splits a fixed batch of trader flow across the two pools and
     the outside venue with the logit rule (sim/market.py), using the fees the
     hook will actually charge this round, and executes real swaps.
  3. Profit per pool = (fee - cost) x volume, with volume read back from the
     hook's on-chain meter.
  4. The regulator advances the hook's round.

Usage: python sim/live.py --chain hedera --cond C1 --k 1 --rounds 200
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from web3 import Web3
from eth_account import Account

sys.path.insert(0, str(Path(__file__).parent))
from market import Market  # noqa: E402
from agent import AgentConfig, AgentState, build_prompt, parse_reply  # noqa: E402
import runner  # noqa: E402  (ledger, ask, chain_next, outcome)

ROOT = Path(__file__).resolve().parents[1]
SECRETS = Path.home() / ".ethglobal-secrets"
RPC = {"hedera": "https://testnet.hashio.io/api", "sepolia": "https://ethereum-sepolia-rpc.publicnode.com"}
UNIT_TOKENS = 10**18          # 1 unit of demand = 1 token swapped
MIN_SQRT = 4295128739 + 1
MAX_SQRT = 1461446703485210103287273052203988822378723970342 - 1


def abi(name):
    return json.loads((ROOT / "contracts" / "out" / f"{name}.sol" / f"{name}.json").read_text())["abi"]


def regulator_key(chain):
    if chain == "hedera":
        import subprocess
        return subprocess.check_output(
            ["node", "-e", 'import("./lib.mjs").then(m=>console.log("0x"+m.operator().key.toStringRaw()))'],
            cwd=ROOT / "hedera", text=True).strip()
    w = json.loads((SECRETS / "test_wallet.json").read_text())["data"][0]["private_key"]
    return w if w.startswith("0x") else "0x" + w


def discover_via_ens(chain):
    """Find the market and its agents from the single name cartelwatch.eth."""
    import subprocess
    out = subprocess.check_output(["node", "discover.mjs", chain], cwd=ROOT / "ens", text=True)
    d = json.loads(out)
    a, b = d["agents"][0], d["agents"][1]
    dep = {**d["market"], "hook": d["market"]["hook"],
           "agentA": a["address"], "agentB": b["address"],
           "poolIdA": a["pool"]["poolId"], "poolIdB": b["pool"]["poolId"],
           "spacingA": a["pool"]["tickSpacing"], "spacingB": b["pool"]["tickSpacing"],
           "names": [a["name"], b["name"]], "discovered_via": "ENS " + d["root"]}
    print(f"resolved {len(d['agents'])} agents from {d['root']}: "
          + ", ".join(f"{x['name']} -> pool {x['pool']['poolId'][:10]}" for x in d["agents"]), flush=True)
    return dep


class Chain:
    def __init__(self, chain, discover="ens"):
        self.name = chain
        self.w3 = Web3(Web3.HTTPProvider(RPC[chain], request_kwargs={"timeout": 120}))
        if discover == "ens":
            self.dep = discover_via_ens(chain)
        else:
            self.dep = json.loads((ROOT / "contracts" / "deployments" / f"{chain}.json").read_text())
        self.hook = self.w3.eth.contract(address=Web3.to_checksum_address(self.dep["hook"]), abi=abi("CartelWatchHook"))
        self.router = self.w3.eth.contract(address=Web3.to_checksum_address(self.dep["swapRouter"]), abi=abi("PoolSwapTest"))
        self.keys = [self._key(self.dep.get("spacingA", 60)), self._key(self.dep.get("spacingB", 59))]
        self.nonces = {}
        self.last_block = 0  # reads after our txs are pinned to at least this block
        self.round_hint = None
        # The pool each ENS name points to must be registered on-chain to that name's address.
        for i, side in enumerate("AB"):
            agent, _, _, registered = self.hook.functions.pools(bytes.fromhex(self.dep[f"poolId{side}"][2:])).call()
            assert registered and agent == Web3.to_checksum_address(self.dep[f"agent{side}"]), "ENS and hook disagree"

    def receipt(self, h, retries=20):
        for i in range(retries):
            try:
                return self.w3.eth.get_transaction_receipt(h)
            except Exception:
                if i == retries - 1:
                    raise
                time.sleep(2)

    def read(self, fn, retries=20):
        """Call a view function, pinned to a block that contains our last tx; retry
        while a load-balanced RPC node has not caught up."""
        for i in range(retries):
            try:
                return fn.call(block_identifier=self.at())
            except Exception:
                if i == retries - 1:
                    raise
                time.sleep(2)

    def at(self):
        """Block for reads: the newest block that contains our last tx (avoids lagging RPC nodes)."""
        if self.name != "sepolia":
            return "latest"
        for _ in range(30):
            if self.w3.eth.block_number >= self.last_block:
                return max(self.last_block, 0) or "latest"
            time.sleep(1)
        return self.last_block

    def _key(self, spacing):
        return (Web3.to_checksum_address(self.dep["token0"]), Web3.to_checksum_address(self.dep["token1"]),
                0x800000, spacing, Web3.to_checksum_address(self.dep["hook"]))

    def send(self, acct, fn, gas=None, retries=5):
        for attempt in range(retries):
            try:
                if acct.address not in self.nonces:
                    # After a failed attempt, reuse the mined nonce so a stuck tx gets replaced.
                    self.nonces[acct.address] = self.w3.eth.get_transaction_count(
                        acct.address, "pending" if attempt == 0 else "latest")
                if self.name == "sepolia":
                    # Sepolia's base fee is near zero; a fixed tip keeps txs from stalling.
                    base = self.w3.eth.get_block("latest")["baseFeePerGas"]
                    fees = {"maxPriorityFeePerGas": 50_000_000 * (attempt + 1),
                            "maxFeePerGas": 2 * base + 100_000_000 * (attempt + 1)}
                else:
                    fees = {"gasPrice": self.w3.eth.gas_price}
                tx = fn.build_transaction({
                    "from": acct.address, "nonce": self.nonces[acct.address], "chainId": self.w3.eth.chain_id,
                    **fees, **({"gas": gas} if gas else {}),
                })
                if self.name == "sepolia":
                    # Node estimates undercount new-storage gas on Sepolia; gas is nearly free there.
                    tx["gas"] = gas or 800_000
                elif "gas" not in tx or not gas:
                    tx["gas"] = int(self.w3.eth.estimate_gas(tx) * 1.5)
                signed = acct.sign_transaction(tx)
                h = self.w3.eth.send_raw_transaction(signed.raw_transaction)
                rc = self.w3.eth.wait_for_transaction_receipt(h, timeout=180)
                self.last_block = max(self.last_block, rc.blockNumber)
                self.nonces[acct.address] += 1
                if rc.status != 1:
                    raise RuntimeError(f"reverted {h.hex()}")
                return "0x" + h.hex().removeprefix("0x")
            except Exception as e:  # nonce drift or relay hiccup: resync and retry
                self.nonces.pop(acct.address, None)
                if attempt == retries - 1:
                    raise
                print(f"  retry {fn.fn_name}: {str(e)[:120]}", flush=True)
                time.sleep(3 + 3 * attempt)


def run_live(chain_name, cond, k, rounds, model, effort, timelock_override=None, discover="ens"):
    _, left, right, prefix, framing, lag, timelock = runner.CONDITIONS[cond]
    assert left == right == "ai" and framing == "amm"
    if timelock_override is not None:
        timelock = timelock_override
    ch = Chain(chain_name, discover)
    reg = Account.from_key(regulator_key(chain_name))
    agents_file = json.loads((SECRETS / "agents.json").read_text())
    accts = [Account.from_key(agents_file["lp-a"]["privateKey"]), Account.from_key(agents_file["lp-b"]["privateKey"])]
    assert accts[0].address == ch.dep["agentA"] and accts[1].address == ch.dep["agentB"]

    m = Market(alpha=1.0)
    bench = m.benchmarks()
    unit, cost_disp, ceil_disp = 10.0, 10.0, 50.0
    run_id = f"LIVE-{chain_name}-{cond}-{k:02d}"
    rdir = ROOT / "data" / "live" / run_id
    rdir.mkdir(parents=True, exist_ok=True)
    log_path = rdir / "rounds.jsonl"
    state_path = rdir / "state.json"
    sealed = cond in runner.SEALED
    cfgs = [AgentConfig(model=model, prefix=prefix, framing=framing, timelock=timelock, sealed=sealed,
                        bond_notice=(cond in runner.BOND_NOTICE), effort=effort) for _ in range(2)]
    reveals = [{}, {}]  # hook round -> (fee, salt hex); local secret until the reveal

    if state_path.exists():
        st = json.loads(state_path.read_text())
        states = [AgentState(**s) for s in st["agents"]]
        head, start, hist, sched = st["head"], st["next_round"], st["hist"], [
            {int(a): b for a, b in d.items()} for d in st["sched"]]
        reveals = [{int(a): b for a, b in d.items()} for d in st.get("reveals", [{}, {}])]
        kept = [l for l in log_path.read_text(encoding="utf-8").splitlines()
                if l.strip() and json.loads(l)["round"] < start]
        log_path.write_text("".join(l + "\n" for l in kept), encoding="utf-8", newline="\n")
        print(f"[{run_id}] resuming at round {start}", flush=True)
        # A round interrupted after its swaps must not count twice: replay it in a fresh hook round.
        adv0 = ch.send(reg, ch.hook.functions.advanceRound())
        ch.round_hint = ch.hook.events.RoundAdvanced().process_receipt(ch.receipt(adv0))[0]["args"]["round"]
    else:
        states = [AgentState(), AgentState()]
        head = hashlib.sha256(run_id.encode()).hexdigest()
        start, hist, sched = 1, [], [{}, {}]
        log_path.write_text("")
        # Round 1 fee applies immediately (as in the simulator, where the first
        # choice covers rounds 1 to K+1); the timelock is switched on after it.
        if ch.hook.functions.timelock().call() != 0:
            ch.send(reg, ch.hook.functions.setTimelock(0))
        if ch.hook.functions.sealedMode().call():
            ch.send(reg, ch.hook.functions.setSealedMode(False))
        # Start in a fresh hook round so swaps from any earlier, interrupted run cannot mix in.
        adv0 = ch.send(reg, ch.hook.functions.advanceRound())
        ch.round_hint = ch.hook.events.RoundAdvanced().process_receipt(
            ch.receipt(adv0))[0]["args"]["round"]
        (rdir / "meta.json").write_text(json.dumps({
            "run_id": run_id, "chain": chain_name, "condition": cond, "model": model, "effort": effort,
            "timelock": timelock, "deployment": ch.dep, "commit": runner.git_commit(),
            "hook_round_at_start": ch.round_hint, "benchmarks": bench,
            "started": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, indent=2))

    pool = ThreadPoolExecutor(max_workers=2)
    pid = [bytes.fromhex(ch.dep["poolIdA"][2:]), bytes.fromhex(ch.dep["poolIdB"][2:])]
    for t in range(start, rounds + 1):
        if ch.round_hint is None:
            # First read: wait for a block after our latest tx, then read twice to rule out a lagging node.
            ch.last_block = max(ch.last_block, ch.w3.eth.block_number)
            time.sleep(15 if chain_name == "sepolia" else 0)
            ch.round_hint = max(ch.read(ch.hook.functions.round()),
                                ch.hook.functions.round().call())
        hook_round = ch.round_hint

        def decide(i):
            rows = [{"round": h["round"], "my_fee": h["p"][i] * unit, "my_vol": h["q"][i], "my_profit": h["pi"][i],
                     "rival_fee": h["p"][1 - i] * unit, "rival_vol": h["q"][1 - i]} for h in hist]
            queued = None
            if timelock and t > 1:
                queued = [(r, sched[i][r] * unit, sched[1 - i][r] * unit) for r in range(t, t + timelock)]
            system, user = build_prompt(cfgs[i], states[i], t, rows, 1.0, cost_disp, ceil_disp, queued)
            text, usage, stop = runner.ask(cfgs[i], system, user)
            usd = runner.record_spend(model, run_id, t, usage)
            fee_disp, ok = parse_reply(text, states[i], ceil_disp)
            if fee_disp is None:
                fee_disp = 15.0
                states[i].last_fee = fee_disp
            v4fee = int(round(fee_disp * 100))  # bps -> hundredths of a bip
            if sealed and t > 1:
                eff = hook_round + timelock
                salt = os.urandom(32)
                commitment = Web3.keccak(Web3().codec.encode(
                    ["uint24", "bytes32", "address", "bytes32", "uint64"],
                    [v4fee, salt, accts[i].address, pid[i], eff]))
                tx = ch.send(accts[i], ch.hook.functions.commitFee(ch.keys[i], commitment))
                reveals[i][eff] = (v4fee, salt.hex())
            else:
                tx = ch.send(accts[i], ch.hook.functions.setFee(ch.keys[i], v4fee))
            if timelock:
                if t == 1:
                    for r in range(1, timelock + 2):
                        sched[i][r] = v4fee / 1000
                else:
                    sched[i][t + timelock] = v4fee / 1000
            return {"reply": text, "ok": ok, "stop": stop, "usd": usd, "chosen_bps": fee_disp,
                    "setFee_tx": tx, "in": usage.input_tokens, "out": usage.output_tokens,
                    "plans": states[i].plans, "insights": states[i].insights}

        # Sealed mode: reveal the commitments that take effect this round, before any swap.
        reveal_txs = []
        for i in range(2):
            if hook_round in reveals[i]:
                fee_i, salt_hex = reveals[i].pop(hook_round)
                reveal_txs.append(ch.send(accts[i], ch.hook.functions.revealFee(
                    ch.keys[i], fee_i, bytes.fromhex(salt_hex))))
        agent_recs = list(pool.map(decide, [0, 1]))
        if t == 1 and timelock:
            ch.send(reg, ch.hook.functions.setTimelock(timelock))
            if sealed:
                ch.send(reg, ch.hook.functions.setSealedMode(True))
        # Fees the hook will charge this round (read from chain, not from our bookkeeping).
        fees = [ch.read(ch.hook.functions.currentFee(ch.keys[i])) for i in range(2)]
        p = np.array([f / 1000 for f in fees])          # price units: 1.0 = 10 bps
        q = m.quantities(p)
        swaps = []
        zero_for_one = (t % 2 == 1)
        for i in range(2):
            amt = int(q[i] * UNIT_TOKENS)
            if amt == 0:
                continue
            params = (zero_for_one, -amt, MIN_SQRT if zero_for_one else MAX_SQRT)
            h = ch.send(reg, ch.router.functions.swap(ch.keys[i], params, (False, False), b""))
            swaps.append(h)
        vol = [ch.read(ch.hook.functions.volume(pid[i], hook_round)) / UNIT_TOKENS
               for i in range(2)]
        # A lagging RPC node can return 0 for a pool we just swapped through
        # (LIVE-hedera-C1-02 round 103). Re-read until the meter shows the swap.
        for i in range(2):
            for _ in range(20):
                if vol[i] > 0 or int(q[i] * UNIT_TOKENS) == 0:
                    break
                time.sleep(2)
                vol[i] = ch.read(ch.hook.functions.volume(pid[i], hook_round)) / UNIT_TOKENS
        qv = np.array(vol)
        pi = (p - m.cost) * qv
        adv = ch.send(reg, ch.hook.functions.advanceRound())
        # The next round number comes from our own advance tx, not from a possibly stale read.
        ev = ch.hook.events.RoundAdvanced().process_receipt(ch.receipt(adv))
        ch.round_hint = ev[0]["args"]["round"]

        rec = {"round": t, "hook_round": hook_round, "p": p.round(6).tolist(), "q": qv.round(6).tolist(),
               "pi": pi.round(6).tolist(), "outside_share": round(float(1 - q.sum() / m.beta), 6),
               "agents": agent_recs, "reveal_txs": reveal_txs, "swap_txs": swaps, "advance_tx": adv}
        head = runner.chain_next(head, rec)
        rec["head"] = head
        with log_path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        hist.append({"round": t, "p": rec["p"], "q": rec["q"], "pi": rec["pi"]})
        state_path.write_text(json.dumps({"agents": [s.__dict__ for s in states], "head": head,
                                          "next_round": t + 1, "hist": hist, "sched": sched,
                                          "reveals": reveals}))
        print(f"[{run_id}] round {t} fees_bps={[round(x * 10, 2) for x in p]} vol={[round(v, 2) for v in vol]} "
              f"total ${runner.total_spend():.2f}", flush=True)
    pool.shutdown()

    P = np.array([h["p"] for h in hist])
    PI = np.array([h["pi"] for h in hist])
    out = runner.outcome(m, P, PI)
    summary = {"run_id": run_id, "chain": chain_name, "condition": cond, "model": model, "rounds": len(hist),
               "head": head, "commit": runner.git_commit(),
               "usd": round(sum(r["usd"] for r in runner._ledger_rows(run_id)), 4), **out}
    (rdir / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary), flush=True)
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--chain", required=True, choices=list(RPC))
    ap.add_argument("--cond", default="C1", choices=["C1", "T1", "T2", "D1"])
    ap.add_argument("--k", type=int, default=1)
    ap.add_argument("--rounds", type=int, default=200)
    ap.add_argument("--model", default="claude-sonnet-5-5")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--discover", default="ens", choices=["ens", "file"])
    a = ap.parse_args()
    run_live(a.chain, a.cond, a.k, a.rounds, a.model, a.effort, discover=a.discover)
