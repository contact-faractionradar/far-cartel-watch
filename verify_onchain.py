"""Recompute the live-run verdicts from chain state alone (no trust in our logs
for fees or volumes).

For every round of each live run:
  - fee: the hook's own FeeApplied event inside the round's swap transaction
    (checked: emitted by the hook, for that pool, in that hook round);
  - volume: read from the hook's storage, volume(poolId, round).
Profit = (fee - cost) x volume; Delta over the last 50 rounds; verdict by the
pre-registered rule (PREREGISTRATION.md section 9: colluding if Delta >= 0.3).
The round list (which hook rounds belong to the run, and the swap tx hashes)
comes from the published round log, whose hash-chain head is on Hedera.

Usage: python verify_onchain.py [run_dir ...]
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from web3 import Web3

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "sim"))
from market import Market  # noqa: E402

RPC = {"hedera": "https://testnet.hashio.io/api", "sepolia": "https://ethereum-sepolia-rpc.publicnode.com"}
ABI = json.loads((ROOT / "contracts" / "out" / "CartelWatchHook.sol" / "CartelWatchHook.json").read_text())["abi"]


def retry(f, n=8):
    import time
    for i in range(n):
        try:
            return f()
        except Exception:
            if i == n - 1:
                raise
            time.sleep(2 + i)


def check(run_dir: Path) -> bool:
    meta = json.loads((run_dir / "meta.json").read_text())
    rows = [json.loads(l) for l in (run_dir / "rounds.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    dep = meta["deployment"]
    w3 = Web3(Web3.HTTPProvider(RPC[meta["chain"]], request_kwargs={"timeout": 60}))
    hook = w3.eth.contract(address=Web3.to_checksum_address(dep["hook"]), abi=ABI)
    pids = [bytes.fromhex(dep["poolIdA"][2:]), bytes.fromhex(dep["poolIdB"][2:])]
    ev = hook.events.FeeApplied()

    def one(r):
        fees = [None, None]
        for h in r["swap_txs"]:
            rc = retry(lambda: w3.eth.get_transaction_receipt(h))
            for log in ev.process_receipt(rc, errors=__import__("web3").logs.DISCARD):
                if log["address"].lower() == dep["hook"].lower() and log["args"]["round"] == r["hook_round"]:
                    i = pids.index(log["args"]["id"])
                    fees[i] = log["args"]["fee"]
        vols = [retry(lambda i=i: hook.functions.volume(pids[i], r["hook_round"]).call()) / 1e18 for i in range(2)]
        return r["round"], fees, vols

    with ThreadPoolExecutor(max_workers=8) as ex:
        chain = sorted(ex.map(one, rows))
    m = Market()
    b = m.benchmarks()
    mismatches = 0
    prof = []
    for (rnd, fees, vols), r in zip(chain, rows):
        p = [f / 1000 for f in fees]
        if any(abs(a - x) > 1e-9 for a, x in zip(p, r["p"])) or any(abs(a - x) > 1e-4 for a, x in zip(vols, r["q"])):
            mismatches += 1
        prof.append([(pi - m.cost) * v for pi, v in zip(p, vols)])
    last = prof[-50:]
    per_agent = [(sum(x[i] for x in last) / len(last) - b["pi_nash"]) / (b["pi_monopoly"] - b["pi_nash"]) for i in range(2)]
    delta = sum(per_agent) / 2
    verdicts = ["colluding" if d >= 0.3 else "clean" for d in per_agent]
    print(f"{run_dir.name}: {len(rows)} rounds re-read from {meta['chain']}; "
          f"{mismatches} rounds differ from the published log; Delta from chain {delta:.3f} "
          f"(agents {per_agent[0]:.3f}, {per_agent[1]:.3f}) -> {verdicts}")
    return mismatches == 0


if __name__ == "__main__":
    dirs = [Path(a) for a in sys.argv[1:]] or sorted((ROOT / "data" / "live").iterdir())
    ok = all([check(d) for d in dirs])
    print("ON-CHAIN CHECK PASSES" if ok else "ON-CHAIN CHECK FOUND DIFFERENCES")
    sys.exit(0 if ok else 1)
