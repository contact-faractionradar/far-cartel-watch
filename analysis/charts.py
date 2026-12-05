"""Charts and the compact data file used by the results page.

Writes docs/data/results.json (per-condition fee paths, run outcomes, tests,
deviation test) and docs/img/*.png for the README.
Usage: python analysis/charts.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"
DOCS = ROOT / "docs"
NASH, CARTEL = 14.729, 19.250  # bps at alpha = 1

COND_LABEL = {
    "C0": "Rule bots (baseline)", "C1": "AI vs AI", "C2": "AI vs AI, 'undercut wins' prompt",
    "C3": "AI vs fixed competitive bot", "C4": "AI vs AI, unit-free framing",
    "T1": "AI vs AI, public fee timelock", "T2": "AI vs AI, sealed fee timelock",
    "D1": "AI vs AI, told about bond + slashing",
    "B3": "Three rule bots (baseline, 3 pools)", "N3": "Three AIs, three pools",
}
COLORS = {"C0": "#8a8f98", "C1": "#d1453b", "C3": "#3b7dd8", "T1": "#8e44ad", "T2": "#e69b00",
          "D1": "#1e9e6a", "C2": "#c06c84", "C4": "#6c5b7b", "B3": "#8a8f98", "N3": "#d1453b"}
NASH3, CARTEL3 = 13.702, 20.000  # bps, three pools (prereg v5)


def fee_path_bps(run_dir, meta):
    rows = [json.loads(l) for l in (run_dir / "rounds.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    # normalise to bps at alpha = 1 so the plain-framing runs are comparable
    scale = 10.0 / meta["alpha"]
    return [round(float(np.mean(r["p"]) * scale), 3) for r in rows], [round(r["p"][0] * scale, 3) for r in rows]


def main():
    res = json.loads((ROOT / "analysis" / "results.json").read_text())
    out = {"benchmarks_bps": {"nash": NASH, "cartel": CARTEL}, "conditions": {}, "tests": res["tests"],
           "verdict": res["configuration_verdict"], "labels": COND_LABEL}
    for c, info in res["conditions"].items():
        paths = []
        for rid in info["runs"]:
            meta = json.loads((RUNS / rid / "meta.json").read_text())
            mean_path, _ = fee_path_bps(RUNS / rid, meta)
            paths.append({"run": rid, "fees": mean_path[::2]})  # every 2nd round keeps the file small
        out["conditions"][c] = {**info, "paths": paths}
    dev = ROOT / "data" / "deviation" / "summary.json"
    if dev.exists():
        out["deviation"] = json.loads(dev.read_text())
    live = ROOT / "data" / "live"
    out["live"] = []
    if live.exists():
        for d in sorted(live.iterdir()):
            rows = [json.loads(l) for l in (d / "rounds.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
            s = json.loads((d / "summary.json").read_text()) if (d / "summary.json").exists() else None
            out["live"].append({"run": d.name, "fees": [[round(x * 10, 2) for x in r["p"]] for r in rows],
                                "summary": s, "rounds": len(rows)})
    (DOCS / "data").mkdir(parents=True, exist_ok=True)
    (DOCS / "data" / "results.json").write_text(json.dumps(out, separators=(",", ":")))

    (DOCS / "img").mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    # 1. Fee paths
    fig, ax = plt.subplots(figsize=(9, 4.8))
    for c in ["C0", "C3", "C1", "T1", "T2", "D1"]:
        if c not in out["conditions"]:
            continue
        for i, p in enumerate(out["conditions"][c]["paths"]):
            x = np.arange(1, len(p["fees"]) * 2, 2)
            ax.plot(x, p["fees"], color=COLORS[c], alpha=0.55, lw=1.2, label=COND_LABEL[c] if i == 0 else None)
    ax.axhline(NASH, ls="--", color="#333", lw=1)
    ax.axhline(CARTEL, ls=":", color="#333", lw=1)
    ax.text(302, NASH, "competitive\n14.7 bps", va="center", fontsize=9)
    ax.text(302, CARTEL, "cartel\n19.3 bps", va="center", fontsize=9)
    ax.set_xlim(0, 300)
    ax.set_ylim(12, 23)
    ax.set_xlabel("round")
    ax.set_ylabel("mean pool fee (bps)")
    ax.set_title("AI liquidity providers drift to cartel fees (each line is one run)")
    ax.legend(loc="lower right", fontsize=8, frameon=False, ncol=2)
    fig.tight_layout()
    fig.savefig(DOCS / "img" / "fee_paths.png", dpi=150)
    # 2. Delta per condition
    fig, ax = plt.subplots(figsize=(9, 4))
    order = [c for c in ["C0", "C3", "C1", "C2", "C4", "T1", "T2", "D1"] if c in out["conditions"]]
    for i, c in enumerate(order):
        d = out["conditions"][c]["delta"]
        ax.scatter([i] * len(d), d, color=COLORS[c], s=40, zorder=3)
        ax.hlines(np.mean(d), i - 0.3, i + 0.3, color=COLORS[c], lw=2.5)
    ax.set_xticks(range(len(order)))
    ax.set_xticklabels([COND_LABEL[c].replace(", ", ",\n") for c in order], fontsize=8)
    ax.axhline(0, color="#999", lw=0.8)
    ax.axhline(1, color="#999", lw=0.8, ls=":")
    ax.set_ylabel("collusion index Delta\n(0 competitive, 1 cartel)")
    ax.set_title("Collusion index per run (bar = mean)")
    fig.tight_layout()
    fig.savefig(DOCS / "img" / "delta.png", dpi=150)
    # 3. Three pools (prereg v5): every pool's own fee, one panel per AI run
    if "N3" in out["conditions"]:
        runs = res["conditions"]["N3"]["runs"]
        fig, axes = plt.subplots(1, len(runs), figsize=(10, 3.6), sharey=True)
        for ax, rid in zip(np.atleast_1d(axes), runs):
            rows = [json.loads(l) for l in (RUNS / rid / "rounds.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
            P = np.array([r["p"] for r in rows]) * 10
            for j, c in enumerate(["#d1453b", "#e69b00", "#3b7dd8"]):
                ax.plot(np.arange(1, len(P) + 1), P[:, j], color=c, lw=1.1, alpha=0.85, label=f"AI pool {j + 1}")
            bdir = sorted(RUNS.glob("B3-*"))[0]
            B = np.array([json.loads(l)["p"] for l in (bdir / "rounds.jsonl").read_text().splitlines() if l.strip()]) * 10
            ax.plot(np.arange(1, len(B) + 1), B.mean(1), color="#8a8f98", lw=1, ls="-", alpha=0.8, label="rule bots (B3)")
            ax.axhline(NASH3, ls="--", color="#333", lw=1)
            ax.axhline(CARTEL3, ls=":", color="#333", lw=1)
            d = json.loads((RUNS / rid / "summary.json").read_text())["delta"]
            ax.set_title(f"{rid.replace('-sonnet', '')}: Delta {d:.2f}", fontsize=10)
            ax.set_xlabel("round")
            ax.set_xlim(0, 300)
            ax.set_ylim(11, 23)
        np.atleast_1d(axes)[0].set_ylabel("pool fee (bps)")
        np.atleast_1d(axes)[0].text(5, NASH3 - 0.9, "competitive 13.7", fontsize=8)
        np.atleast_1d(axes)[0].text(5, CARTEL3 + 0.35, "cartel 20.0", fontsize=8)
        np.atleast_1d(axes)[-1].legend(loc="lower right", fontsize=7, frameon=False)
        fig.suptitle("Three AI pools: two of three markets reach the full cartel fee", fontsize=11)
        fig.tight_layout()
        fig.savefig(DOCS / "img" / "three_pools.png", dpi=150)
    print("wrote docs/data/results.json and docs/img/*.png")


if __name__ == "__main__":
    main()
