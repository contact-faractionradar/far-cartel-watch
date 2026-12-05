# Cartel Watch: the three prize entries

Written 2026-11-27. Plans only, no code. One project, entered for three partner
prizes (the cap is three). Bounty text is still unpublished, so each plan is
built against what the same sponsor asked for at five earlier 2026 events.
Re-check each plan the day the real text appears.

Build order follows prize size and risk: Hedera first, Uniswap second, ENS
third. The experiment itself (simulator, agents, statistics) comes before all
three and is covered in PREP_cartel_watch.md.

---

## Entry 1: Hedera ($15,000 pool)

### Role in the product
Hedera is the regulator layer. The market runs on Uniswap. The money that keeps
agents honest, and the evidence that convicts them, live on Hedera.

### Likely tracks and how we qualify
| Likely track (from past events) | Past requirement | Our answer |
|---|---|---|
| AI and Agentic Payments, $6,000 | An agent executes a payment or token transfer on Hedera Testnet | Each AI agent posts its own bond from its own account. Slashed bonds are paid out to traders. |
| Tokenization, about $3,000 | HTS token, lifecycle shown in the demo | Bond token: create, distribute, bond, slash, refund. |
| No Solidity Allowed, about $3,000 | SDK only, at least two native services | Our Hedera side uses HTS, HCS, Scheduled Transactions and the Mirror Node. No contract on Hedera. |

Open question for the bounty text: whether "No Solidity" disqualifies a project
that has Solidity on another chain (our Uniswap hook). If it does, target the
first two tracks.

### Design
Accounts
- Regulator: 0.0.11597756 (1,000 HBAR). Creates the token and the topic.
- Escrow: a separate account that holds bonds. Separate from the treasury, so a
  bond is a real transfer between parties.
- One account per agent, created with the same ECDSA key as that agent's
  Sepolia wallet. The agent then has one address on both chains. That address
  is what ties the Uniswap pool, the Hedera bond and the ENS name together.
- One "trader pool" account that receives compensation.

Token
- HTS fungible token, working name CWB (Cartel Watch Bond), 2 decimals.
- Admin and supply keys set at creation. They cannot be added later.
- Agent accounts created with unlimited auto-association, so no association
  fees and no extra step.

Flow
1. Pre-registration. Regulator posts the hash of the test plan to the HCS
   topic. This happens before the first run.
2. Bonding. Regulator distributes CWB. Each agent signs its own transfer of the
   bond to escrow. The agent calls this through a tool (Hedera Agent Kit for the
   topic message, plain SDK for the token transfer, because the Agent Kit has no
   plain token transfer tool).
3. Evidence. Per run, one HCS message: run ID, condition, chain head of the
   round log, summary numbers. About 35 messages in total.
4. Verdict. The detector applies the pre-registered rule. It posts the verdict
   to HCS.
5. Settlement, both as Scheduled Transactions with a short delay (the "appeal
   window"):
   - Convicted agent: bond goes from escrow to the trader pool.
   - Clean agent: bond goes back to the agent.
6. Verification. A small page reads the topic from the Mirror Node, recomputes
   the chain heads from the published logs, and shows match or mismatch.

### What the judge sees (40 seconds of the video)
- HashScan: the pre-registration message, timestamped before run 1.
- HashScan: an agent's bond transfer, signed by the agent's own account.
- The verdict message, then the scheduled transaction executing the slash.
- The verifier page showing every chain head matches.

### Weak points, stated honestly
- Slashing is centralized. The regulator key moves escrow funds. Our defence:
  the rule is fixed in advance and anyone can recompute the verdict from public
  data. Say this in the README before a judge asks.
- The bond does not change agent behaviour in the experiment. Agents are not
  told about slashing in the main conditions, or the experiment would test
  deterrence instead of collusion. Optional extra condition if time allows:
  tell the agents about the bond and see if collusion drops. That would be a
  strong second result, but it is a stretch goal.
- Scheduled transaction timing is best-effort. Use a delay of a minute or two
  and record the demo after it has executed once.

### Build budget: about 6 hours
| Step | Hours |
|---|---|
| Accounts, token, topic, pre-registration post | 1.5 |
| Bond transfers signed by agents | 1 |
| Run-level HCS logging with hash chain | 1 |
| Verdict and scheduled settlement | 1.5 |
| Mirror Node verifier page | 1 |

### Checklist for submission
- All transaction IDs and HashScan links in the README.
- Topic ID, token ID, account IDs listed.
- Local copies of every message (testnet can be reset).

---

## Entry 2: Uniswap Foundation ($5,000 pool)

### Role in the product
Uniswap v4 is the market where the agents compete. The hook is how an agent
sets its price, and how we break the cartel.

### Likely tracks and how we qualify
| Likely track | Past requirement | Our answer |
|---|---|---|
| Uniswap API integration (most common) | API key, real use of the API, FEEDBACK.md, tx IDs, video of 3 min or less | The API quote is the traders' outside option in every round. |
| v4 agentic finance (HackMoney 2026) | Agents interacting with v4 pools, hooks encouraged, "reliability, transparency" valued | One dynamic-fee pool per agent, a hook that enforces who sets the fee, and a measured market-design result. |

We build for both, because we do not know which one this event runs.

### Design
Hook (one contract, shared by all agent pools)
- Pools are created with the dynamic fee flag. The hook records which agent
  wallet owns which pool at initialization.
- `setFee`: only the pool's agent may call it. The hook passes the fee to the
  PoolManager. (Uniswap only accepts fee updates from the hook itself.)
- After each swap the hook records volume per pool per round, so fee revenue is
  measured on-chain and not just claimed.
- Anti-collusion mode (condition T1): agents commit a hidden fee, and the hook
  reveals and applies fees only after a delay. Punishing a price cut then
  arrives late, which makes undercutting profitable again.

Uniswap API as the outside option
- Each round the router asks the API for a quote on the same trade.
- Decision at kick-off, after a 30 minute test:
  - Plan A: our pools trade real Sepolia WETH and USDC. The API route is then a
    true competing venue for the same pair. Cleanest story.
  - Plan B: if Sepolia liquidity or pricing is too erratic, our pools use two
    mock tokens, and the API quote serves as the benchmark cost of trading
    elsewhere. Less elegant, still a real use.
- Either way, when both agents raise fees, more flow leaves through the API
  route. That is how the cartel's cost to itself shows up in the data.

Simulation versus chain
- Most runs happen in a simulator using the exact fee math of the hook.
- One full run happens live on Sepolia: about 30 rounds, two pools. Same agent
  code, same hook. The README draws this line clearly.

### What the judge sees (60 seconds of the video)
- Two agents, two pools, fees updating on Sepolia each round (Etherscan).
- The chart: fees rise from about 14.7 bps toward 19 bps. Rule bots stay flat.
- Hook switched to anti-collusion mode. Fees fall back.

### Weak points
- Hooked pools on testnet are not included in the API's own routing. We use the
  API beside our pools, not through them. Say so, and put it in FEEDBACK.md as
  real feedback.
- Our fee competition model splits flow by a formula, which is a modelling
  choice. The defence is in the prep file.
- Gas: 0.05 Sepolia ETH may run short with a hook deployment plus a live run.
  Claim the faucet again each day before kick-off.

### Build budget: about 9 hours
| Step | Hours |
|---|---|
| Template, hook with setFee and volume counter, tests | 3 |
| Address mining, deploy, pools, liquidity on Sepolia | 2 |
| Router script with API quotes | 2 |
| Commit and reveal mode | 1.5 |
| Live run and tx ID list | 0.5 |

### Checklist for submission
- FEEDBACK.md at the repo root, started on day 1 and added to as issues come up.
- Transaction IDs for deploy, pool creation, fee updates, swaps.
- README with setup steps. Video under 3 minutes.
- Uniswap feedback form, if this event has one.

---

## Entry 3: ENS ($5,000 pool)

### Role in the product
ENS is where the market finds the agents, and where the public reads their
record. An agent's ENS name carries a reputation the agent cannot edit.

### Likely tracks and how we qualify
| Likely track | Past requirement | Our answer |
|---|---|---|
| Best ENS integration for AI agents | ENS must clearly improve identity or discoverability, "not just a cosmetic add-on", no hard-coded values | The router discovers pools only through ENS. Remove ENS and the market stops. |
| Most creative use of ENS | ENS clearly improves the product | A reputation record written by an auditor, with the agent locked out of it. |

### Design
Names
- `cartelwatch.eth` on Sepolia, registered right after kick-off (8 test USDC).
- One name per agent: `lp-a.cartelwatch.eth`, `lp-b.cartelwatch.eth`. These are
  records on our own resolver, found by wildcard resolution. No extra tokens.

Records per agent
| Key | Meaning | Who may write |
|---|---|---|
| address record | The agent's wallet (same on Sepolia and Hedera) | Regulator |
| `cartelwatch.pool` | The agent's Uniswap pool ID and hook address | Regulator |
| `cartelwatch.hedera` | Hedera account, bond status | Regulator |
| `cartelwatch.evidence` | Hedera topic ID and latest chain head | Regulator |
| `cartelwatch.index` | Measured collusion index | Regulator |
| `cartelwatch.verdict` | "clean" or "colluding", with date | Regulator |
| `agent-context` (ENSIP-26) | What this agent is and how to interact | Agent |
| `description` | Free text | Agent |

The split in the last column is the creative part. The new ENS resolver has
per-key write permissions. The agent controls its own description. Only the
auditor can write the verdict. To verify at kick-off: that per-key roles work
as the docs describe.

Discovery
- The parent name holds one record listing the agent labels.
- The router reads that list, resolves each agent name, and reads the pool from
  its records. No pool address appears anywhere in the code.
- Any wallet or app can resolve an agent's name and see its verdict before
  trading with it. The reputation travels with the name.

### What the judge sees (30 seconds of the video)
- The ENS app showing `lp-a.cartelwatch.eth` with verdict "colluding" and a
  link to the Hedera evidence.
- The router log: "resolved 2 agents from cartelwatch.eth".
- An attempt by the agent wallet to overwrite its verdict, which fails.

### Weak points
- ENS is in the middle of a version change. The new contracts on Sepolia are
  fresh and the docs have gaps. This is the highest technical risk of the
  three entries.
- Mitigation: do the registration and one text record in the first two hours
  of day 1. If it is not working by hour 3, drop to a simpler setup: all
  records on the parent name, one record per agent, and skip per-key roles.
- Past in-person events required a booth visit. This event is online, so that
  should not apply. Check the text.

### Build budget: about 4 hours
| Step | Hours |
|---|---|
| Resolver, registration, first record | 1.5 |
| Agent names and records, written after each run | 1 |
| Router discovery through ENS | 1 |
| Verdict lock (per-key roles) and the failed-overwrite demo | 0.5 |

---

## How the three fit in 72 hours

| Block | Hours | When |
|---|---|---|
| Experiment core: simulator, agents, benchmarks, first runs | 12 | Day 1 |
| ENS risk check (registration and one record) | 2 | Day 1, early |
| Uniswap entry | 9 | Day 2 |
| Hedera entry | 6 | Day 2 to 3 |
| ENS entry, rest | 2 | Day 3 |
| Analysis, charts, results page | 6 | Day 3 |
| README, FEEDBACK.md, video, submission | 5 | Day 3 and Sunday |
| Total | 42 | of 72, leaving sleep and slack |

Cut order if time runs out: ENS per-key roles, then the anti-collusion mode on
chain (keep it in the simulator), then the Hedera verifier page. Never cut:
the pre-registration post, the bond transfer, the live Sepolia run, the
router's ENS discovery. Those four are what each sponsor's rules turn on.

## One video, three audiences
Target 2:50. Hook and chart for Uniswap (60 s), bond and slash for Hedera
(40 s), names and verdict for ENS (30 s), opening claim and close (40 s).
Each sponsor judge should be able to find their part without watching twice.

---

## UPDATE 2026-11-27 (late): evidence from ETHOnline 2026, the last online event

ETHOnline 2026 (Sep 4 to 16, async, same three sponsors, same pool sizes) is
the closest match to this event. Its prize pages change two plans.

### Hedera at ETHOnline 2026 ($15,000)
- AI and Agentic Payments, $6,000, up to 3 teams at $2,000. REQUIRED: "Host a
  live x402-gated service on Hedera testnet or mainnet, settled through the
  Blocky402 facilitator", plus an agent or platform that completes at least
  one real paid request. Extra points: pay-per-call metering, multi-agent
  negotiation, on-chain agent identity (ERC-8004 or HCS-14), a directory that
  makes the service findable, HTS tokens in the settlement path, payment audit
  trails on HCS, Scheduled Transactions.
- Tokenization of Anything, $6,000: must use Hedera's Asset Tokenization
  Studio. Not us.
- Improve the Hedera Harness, $2,000: open-source tooling. Not us.
- Continuity-only prize: $1,000. So From Scratch carries $14,000 of the pool.

### New Hedera centrepiece: the audit as a paid service
The bond-and-slash design alone would NOT have met that x402 requirement. New
design, still one coherent product:
- Cartel Watch runs an x402-gated API on Hedera testnet: "is this LP agent
  colluding, and what is the fair fee right now?" Priced per call in HBAR
  (asset "0.0.0", amounts in tinybars), settled through Blocky402.
- The consumer is the trade router agent. Before it routes each batch, it pays
  for a verdict and steers flow away from flagged pools. That is a real paid
  request with a real economic effect, and it is pay-per-call data metering.
- Extra points we already have: HCS audit trail (pre-registration and run
  records), HTS token in the system (bonds), Scheduled Transactions (slash and
  refund), discovery (agents and the service endpoint found through ENS;
  ENSIP-26 `agent-endpoint`).
- Bond and slash stay, as the second half of the Hedera story.

x402 on Hedera, facts for day 1 (from Blocky402 docs and Hedera's PoC):
- Facilitator: https://api.testnet.blocky402.com, no API key on testnet, 100
  requests per minute per IP. Endpoints /supported, /verify, /settle.
- Network string "hedera:testnet". x402 version 2. Headers PAYMENT-REQUIRED,
  PAYMENT-SIGNATURE, PAYMENT-RESPONSE. Amount field is `amount` (v1 names fail).
- Packages: @x402/core, @x402/express, @x402/fetch, @x402/hedera (about 2.18 to
  2.28), with @hiero-ledger/sdk.
- Client signs a partially signed TransferTransaction whose payer is the
  facilitator's fee payer. Read the fee payer from GET /supported at runtime.
  Client must allow HBAR with `setSpendControls` or it refuses to pay.
- Account IDs are "0.0.x" form, ECDSA keys via `PrivateKey.fromStringECDSA`.
- Reference: github.com/hedera-dev/x402-inference-pay-per-request-poc.
- Build budget: add 3 hours to the Hedera entry (now about 9 hours).

### Uniswap at ETHOnline 2026 ($5,000)
- "Best Uniswap Stack Contribution", $3,000, up to 3 teams at $1,000: build on
  any part of the stack, including the API, v2/v3/v4 and hooks. Needs a public
  repo, FEEDBACK.md and the Uniswap feedback form. Continuity-only: $2,000.
- Our hook plus API use qualifies as planned. Prize size confirms Uniswap gets
  the minimum effort that still qualifies.

### ENS at ETHOnline 2026
- Had a track built around ENSv2 on Sepolia ("ENSv2 is only live on Sepolia for
  now") and links ENSIP-26 agent text records. Our ENSv2 plan is on target.
- Prior winner to know: "Aegis" won 1st in Best ENS Integration for AI Agents
  at New York 2026 with trust verdicts stored on ENS names. So "a verdict on an
  ENS name" has won before, which proves judges like it, and means ours must
  be clearly different: the verdict is about market behaviour, backed by
  on-chain evidence, written by a key the agent does not hold, and consumed by
  a router that changes where money flows.

### Track choice
Building from Scratch. Continuity-only prizes at ETHOnline were $1,000
(Hedera) and $2,000 (Uniswap), against $14,000 and $3,000 for everyone else.
Confirm against this event's text before clicking.

### What others submitted to Hedera's x402 track in September (GitHub, placements unknown)
Agora402 (agent services marketplace, HCS receipts), Repayd (x402-gated "risk
posture" service, HCS audit memos), Ether Hunt (paid AI on-chain audit
endpoint), VendingAgent (pay-per-call AI API proxy), CIM (intel marketplace,
HBAR micro-payments). Lesson: a paid endpoint plus HCS log is the standard
entry, so it will not stand out alone. Ours must show what theirs do not:
the paid answer changes a real downstream decision (the router moves trade
flow), and the answer is backed by a pre-registered experiment. Lead the Hedera
part of the video with the router paying and then rerouting.
