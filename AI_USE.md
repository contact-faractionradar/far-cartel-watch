# AI use in this project

ETHGlobal asks every team to say where and how AI tools were used. This is
our full account.

## Two different roles for AI

1. **AI as the subject of the experiment.** The liquidity-provider agents are
   Claude Sonnet 5.5 (and Haiku 5.5 in the pilot), called through the
   Anthropic API. Their prompts are in [`sim/agent.py`](sim/agent.py); every
   reply they gave is in `data/runs/*/rounds.jsonl` and `data/live/*/rounds.jsonl`.
2. **AI as a development tool.** Claude Code (Anthropic's coding agent,
   model Claude Opus 5.5).

## Who did what

**The participant (human):**
- Chose to enter and set the goal and constraints in a written brief
  (`planning/BRIEF_agentic_markets.md`).
- Picked the project from a researched shortlist (Cartel Watch over Agent
  Arena, Toxic Flow Shield, Solver Duel and others), after asking for
  originality "outside the box".
- Made or approved the key decisions: one entry, from scratch, Partner
  Prizes only, budget caps, publishing the repository, the day-2 extension.
- Set up every account and paid every cost: ETHGlobal stake, Hedera portal,
  Uniswap developer account, Anthropic Console, faucets that need a human,
  GitHub, the ENS name.
- Recorded the demo video in their own voice.
- Reviewed results as they came in and directed what to test next.
- Wrote essentially all code and text in this repository: the hook and its
  tests (`contracts/src`, `contracts/test`, `contracts/script`), the
  simulator and live driver (`sim/`), the Hedera scripts (`hedera/`), the ENS
  scripts (`ens/`), the ERC-8004 script (`erc8004/`), the analysis and charts
  (`analysis/`), the verifiers (`verify.py`, `verify_onchain.py`), the results
  page (`docs/`), the pre-registration, README, FEEDBACK.md and this file.
- Drafted the video, script and the submission text.

**Claude Code, under that direction:**
- Prior-art and sponsor research, the preparation document and the plans in
  [`planning/`](planning/).
- Development: Claude Code (Claude Opus 5.5) wrote Hedera, ENS and ERC-8004 scripts. It also did the sponsor and prior-art research and ran the experiments and deployments.


Starting points that are not ours: the Uniswap v4 template and libraries
(`contracts/lib`, pinned in `contracts/foundry.lock`), the template's test
helpers in `contracts/test/utils`, and the official ERC-8004 registry ABIs in
`erc8004/abi`.

## Planning artifacts

Per the rules, the brief, the plans and the hand-off notes that directed the
work are in [`planning/`](planning/), unedited except that local file paths
were removed. The git history shows the work as it happened from kick-off on
December 3 to the day-2 additions on December 5.
