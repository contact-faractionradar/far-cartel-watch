# Cartel Watch: handoff (Sat Dec 5, evening)

Submitted on ETHGlobal (6 of 6). Deadline Sun Dec 6 20:00 Istanbul. Judging to ~Dec 10.

## Still to do (one item)
Live replication LIVE-hedera-C1-02 runs in the background on Hedera (nohup, sim/live.py).
When data/live/LIVE-hedera-C1-02/summary.json exists:
1. cd C:/cw; git pull (user added an AI_USE file via GitHub web; never overwrite it)
2. cd hedera; node evidence.mjs        (posts the run record to HCS)
3. python verify_onchain.py data/live/LIVE-hedera-C1-02
   Expect 1 differing round: round 103, pool B volume logged 0 by a stale RPC read
   (on chain 35.48). Driver patched at round 106 to re-read zero volumes.
4. README: add the replication (Delta, verdict) and state the round-103 glitch openly.
   python analysis/charts.py; scripts/redact_paths.py logs; commit; push.
5. No bond settlement for this run (prereg v5). Optional: ERC-8004 feedback.
6. ETHGlobal form, How it's made: "500 of 500 live rounds" -> "699 of 700 (one stale read, documented)".
   Touch no other field. Never touch the AI field (useOfAI).
If it is past Sun 20:00 Istanbul: skip steps 4-6 (no changes during judging).

## Do not
- Change code or the repo after the deadline until results.
- DM judges or sponsor staff.
- Revoke the GitHub token before Dec 10 (expires Dec 10 anyway).

## DONE (Dec 5, ~18:40)
All steps above completed: C1-02 Delta 0.996, HCS seq 63, on-chain 199/200 (round 103 documented), README + page pushed (e04c6e7, CI green), form line updated to 699 of 700. Nothing left before the deadline.
