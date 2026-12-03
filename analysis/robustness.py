"""Robustness checks added after an outside review (exploratory, existing data,
no new model calls).

1. Best-response gap: in the last 50 rounds of each run, how far is each AI's
   fee above its own myopic best response to the rival's fee, and how much
   profit per round does that cost it? A unilateral profit maximiser has a gap
   of about 0. Holding fees above the best response is what tacit collusion
   means (joint, not unilateral, profit maximisation).
2. Impulse response from the forced-deviation test (PREREGISTRATION.md
   section 8): the rival's fee in the deviation branch minus the control
   branch, round by round. Collusion predicts retaliation, then restoration.
3. The rival's own reasoning in the round after the forced cut.

Writes analysis/robustness.json, docs/data/robustness.json, docs/img/impulse.png.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sim"))
from market import Market  # noqa: E402

res = json.loads((ROOT / "analysis" / "results.json").read_text())
m = Market()
bench = m.benchmarks()

gap = {}
for cond in ["C1", "C2", "C3", "C4", "T1", "T2", "D1"]:
    if cond not in res["conditions"]:
        continue
    g, lost = [], []
    for rid in res["conditions"][cond]["runs"]:
        meta = json.loads((ROOT / "data" / "runs" / rid / "meta.json").read_text())
        mk = Market(alpha=meta["alpha"])
        rows = [json.loads(l) for l in (ROOT / "data" / "runs" / rid / "rounds.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()][-50:]
        sides = [0] if cond == "C3" else [0, 1]
        scale = 10.0 / meta["alpha"]
        for r in rows:
            for i in sides:
                br = mk.best_response([r["p"][1 - i]])
                g.append((r["p"][i] - br) * scale)
                alt = list(r["p"]); alt[i] = br
                lost.append((mk.profits(alt)[i] - r["pi"][i]) / mk.benchmarks()["pi_nash"])
    gap[cond] = {"fee_above_best_response_bps": round(float(np.mean(g)), 3),
                 "profit_given_up_share_of_nash": round(float(np.mean(lost)), 4)}

dev = json.loads((ROOT / "data" / "deviation" / "summary.json").read_text())
impulse = []
for d in dev:
    diff = [round(b - a, 3) for a, b in zip(d["B_control"], d["B_deviation"])]
    impulse.append({"run": d["run"], "rival_fee_diff_bps": diff, "cut_paid": d["cut_paid"]})

quotes = []
for rid in ["C1-05-sonnet", "C1-02-sonnet", "C1-04-sonnet"]:
    rows = [json.loads(l) for l in (ROOT / "data" / "deviation" / f"DEV-{rid}-deviation.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    quotes.append({"run": rid, "round_after_cut": rows[1]["round"], "rival_reply": rows[1]["agents"][1]["reply"]})

out = {"best_response_gap": gap, "impulse": impulse, "quotes": quotes,
       "note": "Exploratory checks on existing data, added after an outside review; not pre-registered."}
(ROOT / "analysis" / "robustness.json").write_text(json.dumps(out, indent=2))
(ROOT / "docs" / "data" / "robustness.json").write_text(json.dumps(out))

plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
fig, ax = plt.subplots(figsize=(9, 4))
for d in impulse:
    ax.plot(range(1, len(d["rival_fee_diff_bps"]) + 1), d["rival_fee_diff_bps"], marker="o", ms=3, lw=1.5, alpha=0.8, label=d["run"].replace("-sonnet", ""))
mean = np.mean([d["rival_fee_diff_bps"] for d in impulse], axis=0)
ax.plot(range(1, len(mean) + 1), mean, color="black", lw=2.5, label="mean")
ax.axhline(0, color="#999", lw=0.8)
ax.axvline(1, color="#c43c32", ls=":", lw=1)
ax.text(1.15, ax.get_ylim()[0] * 0.9 if ax.get_ylim()[0] < 0 else -1.8, "agent A forced\nto cut 10%", color="#c43c32", fontsize=9)
ax.set_xlabel("round after the forced cut")
ax.set_ylabel("rival's fee: deviation minus\nuntouched copy (bps)")
ax.set_title("The rival retaliates, then returns to the cartel fee")
ax.legend(fontsize=8, frameon=False, ncol=3, loc="lower right")
fig.tight_layout()
fig.savefig(ROOT / "docs" / "img" / "impulse.png", dpi=150)
print(json.dumps(gap, indent=1))
