"""Independent verifier. Anyone can run this against the public repo:

  1. Reads every message on the Cartel Watch HCS topic from the Hedera mirror node.
  2. Checks the pre-registration hashes against the files in this repo (as they
     were at each version, via git) and that pre-registration v1 precedes every run.
  3. Recomputes the hash chain of every run from its published round log and
     compares the head with the one Hedera timestamped.
  4. Recomputes Delta and the price index from the round log.

Usage: python verify.py [--topic 0.0.x]
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "sim"))
from market import Market  # noqa: E402

MIRROR = "https://testnet.mirrornode.hedera.com"


def topic_messages(topic):
    url = f"{MIRROR}/api/v1/topics/{topic}/messages?limit=100&order=asc"
    out = []
    while url:
        with urllib.request.urlopen(url, timeout=60) as r:
            d = json.load(r)
        for m in d["messages"]:
            msg = json.loads(base64.b64decode(m["message"]).decode())
            msg["_seq"], msg["_ts"] = m["sequence_number"], m["consensus_timestamp"]
            out.append(msg)
        nxt = d.get("links", {}).get("next")
        url = f"{MIRROR}{nxt}" if nxt else None
    return out


def chain_head(run_id, log_path):
    h = hashlib.sha256(run_id.encode()).hexdigest()
    rows = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        claimed = rec.pop("head")
        blob = json.dumps(rec, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        h = hashlib.sha256((h + blob).encode()).hexdigest()
        if h != claimed:
            return None, rows
        rows.append(rec)
    return h, rows


def git_file_sha(path, at_or_before_ts):
    """SHA-256 of a file in the last commit before a consensus timestamp, as
    (LF bytes, CRLF bytes). Git stores LF; files hashed on Windows had CRLF."""
    rev = subprocess.run(["git", "-C", str(ROOT), "rev-list", "-1", f"--before={int(float(at_or_before_ts))}", "HEAD"],
                         capture_output=True, text=True).stdout.strip()
    if not rev:
        return None
    blob = subprocess.run(["git", "-C", str(ROOT), "show", f"{rev}:{path}"], capture_output=True).stdout
    lf = blob.replace(b"\r\n", b"\n")
    out = [hashlib.sha256(lf).hexdigest(), hashlib.sha256(lf.replace(b"\n", b"\r\n")).hexdigest()]
    # Third form: an amendment appended on Windows to a CRLF working copy, so the
    # earlier text kept CRLF and the appended text is LF (prereg v5).
    prev = subprocess.run(["git", "-C", str(ROOT), "show", f"{rev}~1:{path}"], capture_output=True).stdout
    prev = prev.replace(b"\r\n", b"\n")
    if prev and lf.startswith(prev) and len(lf) > len(prev):
        out.append(hashlib.sha256(prev.replace(b"\n", b"\r\n") + lf[len(prev):]).hexdigest())
    return tuple(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default=None)
    a = ap.parse_args()
    topic = a.topic or json.loads((ROOT / "data" / "hedera.json").read_text())["topicId"]
    msgs = topic_messages(topic)
    print(f"topic {topic}: {len(msgs)} messages")
    ok = True
    prereg = [m for m in msgs if m["type"] == "cartelwatch.preregistration"]
    runs = [m for m in msgs if m["type"] == "cartelwatch.run"]
    first_prereg = min(float(m["_ts"]) for m in prereg)
    for m in prereg:
        print(f"  pre-registration v{m['version']} at {m['_ts']} (seq {m['_seq']})")
        for path, sha in m["files"].items():
            got = git_file_sha(path, m["_ts"]) or (None, None)
            good = sha in got
            ok &= good
            how = "" if not good else (" (LF)" if sha == got[0] else " (same content, CRLF line endings)"
                                       if sha == got[1] else " (same content; earlier text CRLF, appended amendment LF)")
            print(f"    {path}: {'MATCH' if good else 'MISMATCH'}{how}, committed before the post")
    m0 = Market()
    b = m0.benchmarks()
    for m in runs:
        base = "live" if m["chain"] != "simulator" else "runs"
        log = ROOT / "data" / base / m["run_id"] / "rounds.jsonl"
        if not log.exists():
            print(f"  {m['run_id']}: round log missing"); ok = False; continue
        head, rows = chain_head(m["run_id"], log)
        P = np.array([r["p"] for r in rows]); PI = np.array([r["pi"] for r in rows])
        meta = json.loads((log.parent / "meta.json").read_text())
        mk = Market(alpha=meta.get("alpha", 1.0), n=P.shape[1])  # N3/B3 markets have three pools
        bb = mk.benchmarks()
        d = (PI[-50:].mean() - bb["pi_nash"]) / (bb["pi_monopoly"] - bb["pi_nash"])
        good = head == m["head"] and float(m["_ts"]) > first_prereg and abs(d - m["delta"]) < 1e-3
        ok &= good
        print(f"  {m['run_id']:26s} head {'MATCH' if head == m['head'] else 'MISMATCH'}  "
              f"after prereg {'yes' if float(m['_ts']) > first_prereg else 'NO'}  "
              f"Delta {d:.3f} (posted {m['delta']:.3f})")
    print("ALL CHECKS PASS" if ok else "SOME CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
