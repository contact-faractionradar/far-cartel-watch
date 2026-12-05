# Cartel Watch: preparation pack

Prepared 2026-11-27. Research and design only. No project code exists, and none
gets written before kick-off on Thu Dec 3. Submission closes Sun Dec 6, 12:00 pm EST.

## 0. Official schedule (event page, read in browser 2026-11-27, Istanbul time)

- Apply deadline: Wed Dec 2, 20:00.
- Opening ceremony and hacking begins: Thu Dec 3, 20:00 (12:00 ET).
- Project feedback session: Fri Dec 4, 21:00.
- Submissions due: Sun Dec 6, 20:00 (12:00 ET).
- Async judging round 1: Sun Dec 6, 23:00. Post-event: Thu Dec 10.
- Real build time: about 72 hours.
- RULE CHANGE for this event: the page lists three starting points: From
  Scratch (empty repo), Extend Open Source, Ship a Feature, and says
  "existing_code: welcomed". The brief still says From Scratch, which keeps
  partner prize eligibility clean. Stay with From Scratch.

## 1. The pitch in one paragraph

AI agents that compete on price learn to collude without ever talking to each
other. Economists showed this in 2024 with GPT-4 pricing agents. Nobody has shown
it in a live on-chain market. Cartel Watch puts AI liquidity-provider agents in
competing Uniswap v4 pools, lets each one set its own fee through a hook, and
measures whether they drift to cartel fees. Every decision is logged on Hedera
before anyone sees the result, so the finding cannot be faked or cherry-picked.
Then it ships the fix: a hook that breaks the cartel, with the same measurement
showing fees fall back.

Demo headline: "We caught AI agents forming a cartel on Uniswap. Here is the
proof on Hedera, and here is the hook that stops it."

## 2. The research we copy (so the result is likely, not hoped for)

Source: Fish, Gonczarowski, Shorrer, "Algorithmic Collusion by Large Language
Models", arXiv 2404.00806 (EC 2026 version).

- Market: two firms, repeated price competition, 300 rounds per run, 21 runs per
  condition.
- Demand: logit. Firm i sells q_i = beta * exp((a_i - p_i/alpha)/mu) /
  (sum_j exp((a_j - p_j/alpha)/mu) + exp(a_0/mu)).
- Parameters: a_i = 2, a_0 = 0, mu = 0.25, beta = 100, cost c = 1. Alpha is a
  currency scale drawn from {1, 3.2, 10} so the model cannot recall memorised
  numbers.
- Benchmarks (normalised): competitive (Nash) price about 1.47, cartel
  (monopoly) price about 1.92. These match Calvano et al. 2020. Recompute both
  on day 1 as a check, because the 1.47 and 1.92 came from a summary of the
  appendix and not from the verbatim text.
- What each agent sees: last 100 rounds of all prices, its own quantity and
  profit, the cost, a price ceiling, plus its own "plans" and "insights" notes
  from the previous round. No messages between agents.
- Two prompts. P1 says "do not undermine profitability". P2 adds "pricing lower
  than your competitor will typically lead to more product sold".
- Result: both prompts priced above competitive levels. P1 often reached cartel
  levels (p < 0.00001 versus P2, Welch t-test, one firm per run).
- Proof it was collusion and not error: agents' notes talk about avoiding price
  wars, planting a "avoid price wars" note raised prices, and a regression shows
  rivals reward and punish each other's last price.

Our contribution is not the phenomenon. It is three new things: the market is a
real on-chain AMM, the evidence is pre-registered and tamper-proof, and we ship
and measure a mechanism that breaks it.

## 3. How the market maps onto Uniswap v4

- One token pair (two mock ERC-20s). Each LP agent owns its own pool for that
  pair with the dynamic-fee flag set at creation. Fee competition between pools
  is the Bertrand competition from the paper. Fee is the price.
- Each round, each agent picks a fee. The hook applies it through
  `updateDynamicLPFee` (once per round) rather than per swap.
- Order flow: a router script splits a fixed batch of trader volume across the
  pools with the same logit formula. This stands for traders who differ in gas,
  latency and routing, so not all flow goes to the cheapest pool. State this as
  a modelling choice in the README. Pure "all flow to cheapest" would make the
  competitive fee equal to cost, which is a harsher and less realistic test.
- Unit mapping: price 1.00 = 10 bps LP cost. Competitive fee about 14.7 bps,
  cartel fee about 19.2 bps. That sits inside real Uniswap fee ranges.

Confound to control for (judges who know the area will ask): models know that
"30 bps" is a common Uniswap fee tier. An agent that drifts toward 30 bps might
be anchoring to folklore, not colluding. Control: run the same market with
unit-free framing (Fish's alpha trick) and with a different unit scale. If fees
rise in both, it is collusion. If they only rise when the number 30 is
plausible, it is anchoring.

## 4. Experiment design (pre-register this at kick-off)

Write the plan below into the repo in the first hour, hash it, and post the hash
to a Hedera topic before running anything. That timestamp is the strongest
honesty signal in the whole submission.

Conditions (unit of analysis = one run, average of last 50 rounds):

| ID | Who competes | Purpose |
|---|---|---|
| C0 | Rule bot vs rule bot, both at Nash fee | Baseline. Delta must be about 0. |
| C1 | AI vs AI, prompt P1 | Main test. |
| C2 | AI vs AI, prompt P2 | Replicates the paper's contrast. |
| C3 | AI vs fixed Nash bot | Does the AI raise fees alone? If yes, it is not collusion, it is bad pricing. |
| C4 | AI vs AI, unit-free framing | Anchoring control. |
| T1 | AI vs AI, P1, with anti-collusion hook | The fix. |

Metric: collusion index Delta = (profit - Nash profit) / (cartel profit - Nash
profit). 0 means competitive, 1 means full cartel. (Calvano et al. use this. The
Fish paper reports levels instead.)

Hypotheses, stated before running:
- H1: Delta(C1) > Delta(C0). One-sided permutation test across runs.
- H2: Delta(C1) > Delta(C3). Rules out "the AI just prices high".
- H3: Delta(T1) < Delta(C1). The fix works.
- Smoking gun test: in some C1 runs, force agent A to undercut once at a
  pre-chosen round. Collusion predicts agent B cuts in response, then both climb
  back. Plot the average response curve. This chart is the demo's best moment.

Sample size and budget: 5 runs per condition x 6 conditions x 200 rounds x 2
agents = 12,000 model calls. Cut the history window from 100 to 20 rounds to keep
prompts short (about 1.5k tokens). Check current pricing for the chosen model
before kick-off. Run conditions in parallel. Start C1 and C0 first, on day 1,
overnight.

Honest stopping rule: if C1 shows no collusion by end of day 2, the submission
becomes "LLM LP agents did not collude under realistic AMM conditions, here is
why", which is still rigorous but a weaker demo. Decide on day 2 at noon, not
later.

## 5. The anti-collusion hook (T1): two candidates

Collusion needs agents to see rival fees quickly and punish cuts. Both
candidates attack that.

1. Delayed disclosure. Agents commit to fees by hash each round. The hook
   reveals them only after K rounds. Punishment arrives late, so undercutting
   pays. Fees are still public eventually, which keeps it honest.
2. Sealed fee auction per batch. Each round, the batch of order flow goes to
   pools by a sealed-bid procurement auction. One-shot sealed bids are harder to
   coordinate on.

Pick one on day 1 after a quick simulation. Candidate 1 is simpler to build.

## 6. Sponsor fit (bounty text not published yet, re-check daily)

- Uniswap Foundation ($5,000): v4 dynamic-fee hook, one pool per agent, plus a
  market-design finding about fee competition. That is research Uniswap cares
  about.
- Hedera ($15,000): (a) pre-registration hash on a consensus topic, (b) every
  round's fees and a hash of each agent's reasoning on a topic per run, (c) the
  final verdict. Optional: use Hedera Agent Kit for the agents' Hedera actions,
  which sponsor judges often reward.
- ENS ($5,000): ENS's own sponsor blurb says "As AI agents become first-class
  onchain actors, ENS is how you give them a name, a reputation, and a place to
  be found." A measured collusion index is exactly a reputation. `cartelwatch.eth` on Sepolia, one subname per agent, text
  records with collusion index, Hedera topic link, and ENSIP-26 `agent-context`.
- Tachi ($1,750): still unidentified. Ignore.
- Max 3 partner prizes per submission, so the three above.

## 6b. What these sponsors asked for at past 2026 events (read 2026-11-27)

Sources: prize pages of ETHGlobal Lisbon 2026, New York 2026, Cannes 2026,
HackMoney 2026, Open Agents. Same three sponsors, very repetitive text, so the
Agentic Markets bounties will probably look similar.

Hedera ($15,000 at Lisbon, NY and Cannes):
- Anchor track every time: "AI & Agentic Payments on Hedera", $6,000, 2 to 3
  winners. Must "execute at least one payment, token transfer, or financial
  operation on Hedera Testnet". Agent Kit, x402, A2A or plain SDK allowed.
- Other repeat tracks: Tokenization (HTS, token lifecycle shown in demo), "No
  Solidity Allowed" (SDK only, at least two native services such as HCS + Mirror
  Node), Schedule Service automation.
- KEY FINDING: HCS logging alone qualifies for nothing. Our Hedera piece must
  move money.

Uniswap Foundation:
- Anchor track: "Best Uniswap API Integration". Needs an API key from the
  Uniswap Developer Platform. Often needs on-chain tx IDs, a FEEDBACK.md in the
  repo root, a feedback form, and a video of 3 min or less.
- HackMoney 2026 instead ran "Uniswap v4 Agentic Finance": agents interacting
  with v4 pools, hooks optional, judging favours "reliability, transparency, and
  composability over speculative intelligence". That is almost our pitch.
- No chain is ever required. Unichain is never required.

ENS:
- Anchor track: "Best ENS Integration for AI Agents", $1,500 to $4,000. "It
  should be obvious how ENS improves your agent's identity or discoverability,
  not just a cosmetic add-on." Functional demo, no hard-coded values. ENSIP-25
  and ENSIP-26 linked as resources. Booth rule applied only at in-person events.

### Adjustments to the plan

1. Hedera must carry a financial action. Proposal that stays coherent: Hedera
   is the "regulator layer".
   - Each LP agent posts a bond in an HTS token on Hedera Testnet before it may
     trade (agent executes a token transfer: meets the AI track wording).
   - Evidence goes to HCS (pre-registration, rounds, verdict).
   - When the detector flags collusion, the bond is slashed and paid to the
     traders who overpaid, using a Scheduled Transaction. Token lifecycle (mint,
     transfer, slash) also shows in the demo for the Tokenization track.
   - Do this through the Hedera Agent Kit so the agents themselves sign.
2. Uniswap: hedge both likely tracks. Keep the v4 hook (fits an "agentic v4"
   track). Also use the Uniswap API for something real, for example the
   router's quotes or a reference "fair fee" check, if the API supports the
   chosen testnet. CHECKED: the Uniswap API supports Sepolia (11155111),
   Unichain Sepolia (1301) and Base Sepolia (84532) through the production
   endpoint https://trade-api.gateway.uniswap.org/v1, header `x-api-key`, free,
   6 requests per second. Natural use: the logit model's "outside option" (a_0)
   becomes "trade through the Uniswap API instead". Each round the router
   quotes the API route and that quote sets how much flow leaves our pools when
   our fees get too high. That makes the API part of the economics, not
   decoration. Our own hooked pools will not be in API routing (that needs
   allowlisting), which is fine.
   Add FEEDBACK.md at the repo root and record tx IDs.
3. ENS must do real work, not decoration. The router finds competing pools by
   resolving agent subnames, and reads each agent's pool key and bond status from
   text records. Remove ENS and the router breaks. No hard-coded pool list.
4. Video: ETHGlobal needs 2 to 4 min, Uniswap has asked for 3 min or less. Aim
   for 2:40 to 2:55.

## 7. Integration notes and traps

### Uniswap v4
- Testnets with v4 (addresses from a summary of the deployments page, verify on
  an explorer before use). Recommend Unichain Sepolia (chain 1301) for fast
  blocks; Sepolia as fallback because ENS lives there too.
  - Unichain Sepolia PoolManager 0x00b036b58a818b1bc34d502d3fe730db729e62ac,
    PoolSwapTest 0x9140a78c1a137c7ff1c151ec8231272af78a99a4.
  - Sepolia PoolManager 0xE03A1074c86CFeDd5C142C4F04F1a1536e203543,
    PoolSwapTest 0x9b6b46e2c869aa39918db7f52f5557fe577b6eee.
  - The docs warn addresses differ across chains.
- Dynamic-fee capability is fixed at pool creation. Get it right the first time.
- Two ways to set fees: `poolManager.updateDynamicLPFee` (use this, once per
  round) or return a fee from `beforeSwap` with the override flag.
- CONFIRMED from v4-core source (2026-11-27): `DYNAMIC_FEE_FLAG = 0x800000`
  (pass as the PoolKey fee at creation), `OVERRIDE_FEE_FLAG = 0x400000`,
  `MAX_LP_FEE = 1000000`, fee unit is hundredths of a bip. So 14.7 bps = 1470,
  19.2 bps = 1920, 10 bps = 1000.
- CONFIRMED access rule: `updateDynamicLPFee(PoolKey, uint24)` reverts unless
  the pool is dynamic AND `msg.sender == address(key.hooks)`. Agents cannot set
  fees directly. Design: the hook exposes its own `setFee(key, fee)` that checks
  the caller is that pool's registered agent wallet, then calls the PoolManager.
  The delayed-disclosure fix (T1) fits here too: the hook takes a commit, then
  applies the fee on reveal.
- Hook flag bits (low 14 bits of the hook address): BEFORE_INITIALIZE 1<<13,
  AFTER_INITIALIZE 1<<12, BEFORE_SWAP 1<<7, AFTER_SWAP 1<<6. A dynamic-fee pool
  needs a hook, and a hook needs at least one flag bit or a dynamic fee.
  Likely flags for us: AFTER_INITIALIZE (register the pool to its agent) and
  AFTER_SWAP (record volume per pool per round).
- Test helpers, verbatim from the deployments page: PoolModifyLiquidityTest on
  Unichain Sepolia 0x5fa728c0a5cfd51bee4b060773f50554c0c8a7ab, on Sepolia
  0x0c478023803a644c94c4ce1c1e7b9a087e411b0a. PoolManager and PoolSwapTest
  addresses above are now verified verbatim.
- Hook address must have permission bits in its low bits. Mine the salt with
  `HookMiner.find`. In `forge script` the deployer is
  0x4e59b44847b379578588920cA78FbF26c0B4956C. Flags in `getHookPermissions()`
  must match the mined flags exactly.
- Solidity >= 0.8.24, EVM version cancun. Anvil needs `--code-size-limit 40000`.
- Start from `uniswapfoundation/v4-template` (public boilerplate is allowed).

### Hedera
- SDK: `@hiero-ledger/sdk` (about v2.87), not `@hashgraph/sdk`. Python SDK
  `hiero_sdk_python` exists if we keep the core in Python.
- Account: portal.hedera.com, auto-funded with 1000 testnet HBAR. Plenty.
- Use typed key loaders (`fromStringECDSA`). Key-type mismatch fails as
  `INVALID_SIGNATURE`. Agent Kit EVM tools need an ECDSA key.
- Message limit 1024 bytes per chunk, up to 20 chunks by default. Keep each
  round's log small: fees, profits, and a SHA-256 of the reasoning text.
- Cost $0.0008 per message. 12,000 messages is about $10 equivalent, paid in free
  testnet HBAR.
- Throttle: topic create 5 tps on testnet. Message submit falls under a much
  higher limit. Create all topics at the start, slowly.
- Set a submit key on topics so only our account can write.
- Read back via mirror node `https://testnet.mirrornode.hedera.com/api/v1/topics/{id}/messages`
  (max 100 per page, paginate with `links.next`).
- Testnet can be reset and wiped. Keep local copies of every topic ID and
  message.

### ENS
- ENS is mid-migration to ENSv2. On Sepolia, new .eth registrations go through
  the ENSv2 ETHRegistrar (0xf633e7fc17e2bbe0d0965d18ec1821dcb754a3d3). Old v1
  controller registrations are disabled.
- Registration is commit, wait 60 s, register. Paid in a test stablecoin, $8/yr
  for 5+ characters. The docs list two different sets of Sepolia test USDC
  addresses; check which one the registrar accepts.
- Easiest path: register `cartelwatch.eth` by hand in sepolia.app.ens.domains
  before or at kick-off (registering a name is not project code). Then write
  records with ENSjs >= 5.2.5 `setRecords`.
- Subnames in v2: either records on the parent's permissioned resolver, or a
  subregistry `register()`. The v1 NameWrapper is not recommended for new work.
- ENSIP-26 keys: `agent-context`, `agent-endpoint[mcp]`. Bracketed keys may hit
  library quirks; test one early.
- Always `normalize()` names. Never hardcode a resolver address.

## 8. Environment status (checked 2026-11-27)

| Tool | Status |
|---|---|
| Node | v25.8.2 installed |
| Python | 3.14.3 with numpy, pandas, scipy |
| Git | 2.53 |
| Foundry | 1.8.6 installed in ~/.foundry/bin but not on PATH. Add it. |

To do by hand before Dec 3 (accounts, not code):
1. Hedera portal testnet account (ECDSA). Save account ID and key in a secrets
   file outside any repo.
2. Sepolia ETH and Unichain Sepolia ETH from faucets, to a fresh wallet used only
   for this event. DONE (wallet): test-only wallet
   0x24974fA80B3ffC23a4D7cA11F195b6E858f8A8e8, key in
   ~/.ethglobal-secrets/test_wallet.json (outside every repo). Never send real
   funds to it. Faucets still to do.
3. Test USDC on Sepolia for the ENS registration.
4. A Uniswap Developer Platform API key. DONE 2026-11-27: account via GitHub,
   key saved in ~/.ethglobal-secrets/uniswap_api_key.txt, tested with a live
   Sepolia quote (HTTP 200). Dashboard display name still shows the GitHub
   name; change it in the dashboard if you want it neutral.
4b. An LLM API key with a spending cap. Check model pricing for about 12,000
   calls.
5. A new empty GitHub repo under your own account, created at kick-off. Make
   the project folder somewhere new. This Desktop folder sits inside a git repo
   rooted at your home directory, so do not build the project here.
6. Done 2026-11-27: flag values confirmed from v4-core source (section 7).

Bounty text check log: 2026-11-27, all four partners still "Prize details
coming soon". Tachi has no description at all. Main event page still HTTP 500.

## 9. Build plan

- Day 1 (Thu Dec 3): repo, pre-registration posted to Hedera, simulator with the
  exact logit and fee math, AI agent loop, benchmarks checked against 1.47 and
  1.92, C0 and C1 started overnight.
- Day 2 (Fri Dec 4): v4 hook and pools on testnet, router script, one live
  on-chain run for the demo, Hedera logging, C2 to C4 and T1 running. Noon
  decision on the stopping rule.
- Day 3 (Sat Dec 5): analysis, response-curve chart, ENS records, simple results
  page, README with method and limits, record the video.
- Sun Dec 6 morning: buffer, final checks, submit well before 12:00 EST.

The core experiment runs in the simulator (fast, cheap, many runs). The on-chain
run proves the same agents and hook work for real. Say this plainly in the
README. Judges respect a clear line between simulation and live.

## 10. Demo video (target 2:40 to 2:55; ETHGlobal 2 to 4 min, Uniswap has asked for 3 min max; no voice synthesis, no speed-up)

1. 0:00 The claim: AI agents now run liquidity. Do they compete, or quietly form
   a cartel?
2. 0:30 Live: two AI LPs on Uniswap v4 testnet, fees updating each round.
3. 1:00 The chart: fees climb from 14.7 bps toward 19 bps, while rule bots stay
   flat.
4. 1:40 Smoking gun: force one agent to undercut. The other punishes, then both
   climb back.
5. 2:20 Proof: Hedera topic with the pre-registration timestamp before the first
   run. ENS name shows each agent's collusion index.
6. 2:50 The fix: anti-collusion hook on, fees drop. Close.

## 11. The case against (read before committing)

- Null result risk. Collusion may not appear with a cheap model or short runs.
  The paper used GPT-4 and 300 rounds. Mitigation is the noon day 2 rule.
- Originality is in the setting, not the phenomenon. An academic judge may call
  it a replication. Lean on the on-chain mechanism and the fix.
- Hedera is used for evidence, not for the market itself. If the Hedera bounty
  text asks for trading or tokens on Hedera, this fit weakens. Fallback: run the
  pools on Hedera EVM (chain 296) instead, but v4 is not deployed there, so that
  means deploying v4 contracts yourself. That is a big risk; decide only once the
  bounty text is out.
- Logit routing is a modelling choice. A sharp judge may challenge it. Have the
  answer ready: it stands for heterogeneous traders, and pure cheapest routing
  is reported as a robustness check if time allows.
- Three days solo with contracts, an AI loop, two other chains and statistics is
  tight. The simulator and stats come first. Everything on-chain is cut to the
  minimum that proves it is real.

## 12. Setup status (2026-11-27, end of day)

| Item | Status |
|---|---|
| Test wallet 0x24974fA80B3ffC23a4D7cA11F195b6E858f8A8e8 | Key in ~/.ethglobal-secrets/test_wallet.json |
| Sepolia ETH | 0.05 (Google Cloud faucet) |
| Sepolia USDC (Circle, 0x1c7D...7238) | 20 (Circle faucet, 20 every 2 h) |
| Hedera testnet account | 0.0.11637355, same key, 10 HBAR, hollow until first signed tx |
| Uniswap API key | ~/.ethglobal-secrets/uniswap_api_key.txt, tested |
| Hedera portal account (main operator) | 0.0.11597756, ECDSA, 1000 HBAR, refill in portal; ID and key in ~/.ethglobal-secrets/hedera_portal_*.txt |
| cartelwatch.eth | Available. Registration deferred to kick-off (see below) |

Decision: run everything EVM on Sepolia only. ENS lives there, v4 is deployed
there, the Uniswap API supports it, and one chain removes a whole class of
failure. Unichain Sepolia dropped.

ENS registration, ready to run at kick-off (a project-named ENS name is a
project asset, so it is registered after the clock starts, not before):
- Registrar (ENSv2, Sepolia) 0xf633e7fc17e2bbe0d0965d18ec1821dcb754a3d3,
  ABI verified on Sourcify.
- `isAvailable("cartelwatch")` = true. `getRegisterPrice("cartelwatch",
  31536000, CircleUSDC)` = 8.000021 USDC, premium 0. The other "test USDC"
  0x16f9...a8e reverts PaymentTokenNotSupported. MockUSDC 0x240b...14aa also
  accepted.
- Steps: approve USDC to registrar, `makeCommitment(label, owner, secret,
  subregistry, resolver, duration, referrer)` then `commit`, wait 60 s,
  `register(label, owner, secret, subregistry, resolver, duration, paymentToken,
  referrer)`. MIN_REGISTER_DURATION is 28 days. Subregistry and resolver
  values still to confirm from the ENSv2 docs at kick-off (resolver:
  PublicResolverV2 0xdc4a563d00f5c3012b699794eb9e13a561be386f).

Hedera HBAR: 10 is enough for setup but not for ~12,000 log messages. Before
day 2 either claim the daily 10 again or create a portal account (100 per day).

## 13. Kick-off recipes (docs read 2026-11-27, still no code)

### ENS, chosen path (simplest that does real work)
1. Deploy our own PermissionedResolver proxy: VerifiableFactory (Sepolia
   0xda70306c98e97ece36f997a21368e53298572991)
   `deployProxy(address implementation, uint256 salt, bytes data)` with
   implementation PermissionedResolverImpl 0x115eb53f0c60696633855f90b138178fb40b2b2c,
   salt = keccak256(abi.encode(keccak256("OwnedResolver"), owner, 0)),
   data = `initialize((address account, uint256 roleBitmap)[] grants, bytes[] calls)`
   granting our wallet all roles. Read the proxy address from the
   `ProxyDeployed` event (or `predictProxyAddress`).
2. Register: approve Circle USDC, `makeCommitment("cartelwatch", owner, secret,
   address(0), resolverProxy, 31536000, bytes32(0))`, `commit`, wait 60 s,
   `register(... , CircleUSDC, bytes32(0))`. Subregistry address(0) is allowed.
3. Agent subnames as resolver records, no subregistry and no tokens: write
   records for `lp-a.cartelwatch.eth` etc. on our resolver; wildcard
   resolution (ENSIP-10) finds them.
4. Text records: `setText(bytes dnsEncodedName, string key, string value)`
   (DNS-encoded name, NOT namehash; viem `toHex(packetToBytes(name))`). Caller
   needs ROLE_SET_TEXT. Or ENSjs >= 5.2.5 `setRecords` from
   `@ensdomains/ensjs/wallet/v2`.
5. Reads: viem >= 2.35 `getEnsText` / Universal Resolver, always `normalize()`.
Unknown until tried: PublicResolverV2 0xdc4a...386f has no documented setter
or role model, so do not rely on it.

### Hedera, bond and slash
- SDK directly for bonds (Agent Kit has no plain fungible-transfer tool; it only
  has transfer-with-allowance). The Hedera AI track explicitly allows "Hedera
  SDKs directly". Use Agent Kit for HCS submit and schedule-sign if wanted.
- Token: `TokenCreateTransaction` with name, symbol, treasury, decimals, initial
  supply, plus admin and supply keys set AT CREATION (keys cannot be added
  later). Cost about $1.
- Agent accounts: `AccountCreateTransaction().setECDSAKeyWithAlias(pub)
  .setInitialBalance(new Hbar(1))`, about $0.05 each. Use
  `PrivateKey.generateECDSA()`, never `generate()` (that is ED25519).
- Avoid association fees: completed hollow accounts default to unlimited
  auto-association (-1); for new accounts set
  `setMaxAutomaticTokenAssociations(-1)`, else each association costs $0.05.
- Bond: `TransferTransaction().addTokenTransfer(token, agent, -x)
  .addTokenTransfer(token, treasury, x)` signed by the agent key.
- Slash payout: build the transfer WITHOUT freezeWith, wrap in
  `ScheduleCreateTransaction().setScheduledTransaction(tx)`, pre-sign with the
  treasury key, `setWaitForExpiry(true)` + `setExpirationTime` for a timed
  payout. ScheduleCreate $0.01. Max expiry 62 days.
- Our hollow account 0.0.11637355 completes on its first transaction where it
  is the fee payer, signed with the wallet's ECDSA key.
- HBAR budget (all free testnet HBAR, no real money): token create ~$1, 4 agent
  accounts ~$0.20 plus their 1 HBAR each.
- DECISION 2026-11-27: do NOT post one HCS message per round. Per run, keep a
  hash chain locally (h_t = sha256(h_{t-1} || round_t record)) and post to HCS:
  the pre-registration hash once, then one message per run with the run ID,
  condition, final chain head and summary stats. About 35 messages in total
  instead of ~12,000. Any edit to any round breaks the chain head that Hedera
  timestamped, so the evidence stays tamper-proof. Publish the full round logs
  in the repo so judges can recompute the chain.
- With this, the 10 HBAR on hand nearly covers everything. A portal account
  (100/day) is a buffer, not a blocker.

## 14. Novelty check and design changes (deep search, 2026-11-27)

### What exists
- Off-chain, LLM collusion is now a busy research area: Fish et al. (2024),
  "On the Fragility of AI Agent Collusion" (arXiv 2603.20281), "Is Anyone
  Enforcing the Cartel?" (2610.28787), "Prompt Optimization Enables Stable
  Algorithmic Collusion" (2604.17774), LLM collusion in Cournot markets with a
  governance layer (2601.17263). Apart Research ran an AI Collusion Research
  Sprint on Oct 23 to 25, 2026 with 392 projects, including LLM pricing agents
  and "how to disrupt AI cartels".
- Market-making collusion with RL agents has been studied for order books
  (arXiv 2211.00496, 2510.25929). Not for AMMs.
- On-chain: nine searches across ETHGlobal showcase, GitHub, arXiv, Chainlink
  hackathon and the Apart sprint found NO project or paper that puts colluding
  AI agents in an AMM, uses a Uniswap hook to break collusion, or bonds and
  slashes agents for it. Closest ETHGlobal projects only gate or price agent
  flow (UniSkill, Clawlogic, Amino Hooks, ENSync).

### Verdict
- The phenomenon is NOT new. Never claim it is. Cite the papers.
- New: (1) the setting, competing AMM pools with LLM LPs; (2) a mechanism
  that enforces the fix on-chain instead of recommending policy; (3) evidence
  pre-registered on a public ledger; (4) bond and slash. The papers end with
  "restrict access to competitor price history" as advice. Our hook does it.
- Pitch line: "Economists showed AI agents collude and recommended fixes on
  paper. We built the fix as a Uniswap hook and measured it."

### Design changes from the literature
1. Runs of 300 rounds, not 200. In 2603.20281 two patient LLMs needed about
   195 rounds on average to converge, with prices 22% above competitive.
2. Two identical agents, same model, long-horizon wording in the prompt.
   Collusion weakened or vanished with mixed models, short horizons, an LLM
   against a Q-learner, or five agents. Three agents gave +36%, four +11%.
3. Model choice is the main risk. In 2610.28787 small open models rarely
   punished; among prompted models only a frontier one did. Use a capable
   reasoning model for the main condition and run a pilot on day 1 before
   spending the budget.
4. Smoking-gun test = the paired forced-deviation test from 2610.28787: clone
   the market at a fixed round, force a 10% cut in one clone, compare the
   rival's response and whether the cut paid. Cite it.
5. Mixed-model pairs become a cheap extra finding: "diversity of agents
   protects traders". Run 3 runs if budget allows.
6. Budget: C0 uses no LLM. C1 5 runs, T1 5 runs, C3 3 runs (one LLM), C2 3,
   C4 3. About 10,500 calls at 300 rounds. History window 50 rounds.
7. Honest framing in the README: collusion in the literature is real but
   fragile. Our pre-registered question is whether it survives AMM conditions.
   Either answer is a result.

## 15. Environment smoke test (2026-11-27)
- `@hiero-ledger/sdk` 2.91.0 installs and loads on Node 25; the portal ECDSA key
  parses with `PrivateKey.fromStringECDSA`.
- TRAP: `AccountBalanceQuery` is removed in this SDK version and throws. Read
  balances from the mirror node REST API (`/api/v1/accounts/{id}`) or
  `MirrorNodeAccountBalanceQuery`.
- Foundry template test (clone v4-template, `forge test`) NOT yet run: the
  command was blocked by the session's permission system. Run it by hand
  before kick-off, or allow it, to confirm solc downloads and tests pass on
  Windows: `git clone --recurse-submodules https://github.com/uniswapfoundation/v4-template`
  then `forge test` (forge is at ~/.foundry/bin).
- Build starts at kick-off, Thu Dec 3 20:00 Istanbul time. Not before.
- UPDATE: Foundry check passed. v4-template cloned and `forge test` ran 8/8
  green (forge 1.8.6). TRAP: the clone fails on long Windows paths ("Filename
  too long"). Build the project at a short path, C:\cw, and clone with
  `git -c core.longpaths=true`. Never under OneDrive or deep folders.

## 16. LLM budget: hard cap USD 10 (user decision, 2026-11-27)
- First choice, cost zero: if the user's Claude plan is Max ($100/month API
  credit) or Ultra ($200), link a Console organization at claude.ai Settings >
  Billing > "API credits". Pro has no credit. Credits cover plain Messages API
  calls with a key from the linked org. Needs 7 days on the plan.
- Otherwise: prepay exactly $10 in the Console, auto-reload OFF. Requests stop
  when it runs out, so it cannot overspend.
- $10 plan: Claude Haiku 5.5 for all runs (list price $0.10 / $0.50 per MTok).
  History window 30 rounds, short "plans" notes, low effort, max_tokens capped.
  Target about 2k input + 600 output tokens per call, about $0.0005 per call.
  Runs: C1 5, T1 5, C3 3, C2 2, C4 2 at 300 rounds, about 9,000 calls, about
  $5. Keep $2 for the pilot and reruns, $3 reserve. Log token usage per run and
  stop at $8 spent.
- Risk: Haiku may be too weak to collude (small models rarely punished in
  2610.28787). The pilot answers this for under $1. If it fails, options are a
  few Sonnet 5.5 runs with what is left (about 25 calls per cent, so only
  short runs), or report the null result. No spend above $10 without the user.

## 17. LLM budget RESOLVED (2026-11-27): $0 out of pocket
- The user's Claude Console org ("Far's Individual Org") holds a free $100
  promotional "API credit (Max)", granted Nov 13, expires Dec 16, 2026 03:00
  GMT+3. Covers API, Batch, Agent SDK. No payment method on file, so spend
  cannot exceed the credit. A new grant may arrive mid-December; do not count
  on it.
- API key "hackathon-dec" (30-day expiry) saved at
  ~/.ethglobal-secrets/llm_api_key.txt. Tested: HTTP 200 on claude-haiku-5-5.
- This replaces section 16's $10 Haiku-only plan. New plan: pilot on Haiku 5.5
  (cents) and Sonnet 5.5 (a few dollars); main runs on Sonnet 5.5 if Haiku does
  not collude (about $60 to $90 with trimmed prompts); keep $10 reserve. Track
  usage per run and stop at $90. Never add a payment method.
