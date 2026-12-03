# Feedback for the Uniswap Foundation

What we built on: Uniswap v4 core (PoolManager, dynamic LP fees, hooks), the
v4-template, HookMiner, the test routers (PoolSwapTest, PoolModifyLiquidityTest)
on Sepolia, and our own deployment of v4 core on Hedera testnet (chain 296).
Our hook is `contracts/src/CartelWatchHook.sol`.

## What worked well

- **Dynamic fees through `beforeSwap`.** Returning `fee | OVERRIDE_FEE_FLAG`
  from `beforeSwap` let us keep all fee logic (owner checks, timelock,
  commit-reveal) in hook storage and apply it lazily on the next swap. We did
  not need `updateDynamicLPFee` at all. This is the cleanest design we found
  for "someone other than the hook decides the fee".
- **One hook, many pools.** Two pools for the same pair, told apart only by
  tick spacing (60 and 59), shared one hook and one set of tokens. That gave us
  "one pool per agent" without deploying a hook per agent.
- **v4 core ran unchanged on Hedera's EVM.** PoolManager (transient storage,
  Cancun), both test routers, the CREATE2 deployer at
  `0x4e59b448…956C` and HookMiner all worked on Hedera testnet. It was 4
  forge commands once the compiler settings were right (below).
- The v4-template tests and `deployCodeTo` made hook tests quick to write.

## Friction we hit

1. **Compiler pins collide when you deploy core yourself.** The template pins
   `solc_version = "0.8.30"`, but `PoolManager.sol` pins `=0.8.26`, so a script
   that does `new PoolManager()` fails to compile. Removing the pin works, but
   then PoolManager without `via_ir` and the core's optimizer runs (44444444)
   is over the 24 KB limit or hits "stack too deep". A note in the template
   ("to deploy core on a new chain, use these settings") would have saved us an
   hour. Final settings: auto-detect solc, `via_ir = true`, `optimizer_runs =
   44444444`. PoolManager is then 24,009 bytes, very close to the limit.
2. **Testnet routing for hooked pools.** The Trading API does not route
   through custom hooked pools on testnets (understandably, it needs
   allowlisting). For a hackathon, that means the API cannot be part of a demo
   that is about your own hook. A documented "route through this pool key"
   option on testnets, or a test-only allowlist, would let hook builders show
   the API and their hook together.
3. **No official multi-swap test router guidance.** `PoolSwapTest` is fine
   for scripts, but it is a test contract. We were unsure what a production
   router path for a dynamic-fee hooked pool should look like (Universal Router
   with v4 actions?) and whether hooked pools are reachable there on Sepolia.
   A short "swap through your hooked pool with the Universal Router" example
   would help.
4. **Dynamic-fee units.** The fee unit (hundredths of a bip, so 1500 = 15
   bps) and the meaning of the `DYNAMIC_FEE_FLAG` (0x800000) as the PoolKey fee
   are clear in code but easy to get wrong when coming from v3's fee tiers. A
   table in the dynamic fee docs would help.
5. **Sepolia gas estimates (not Uniswap, but it bit our deploy).** On Sepolia
   in late 2026, Foundry's local simulation underestimated contract-creation
   gas, and our first deploy ran out of gas. `--skip-simulation` (node
   estimates) fixed it. Worth a line in the template README if others hit it.

## Ideas

- A hook permission template for "agent-owned pools": registerPool(key,
  agent), onlyAgent fee setting and per-round metering are generic. We think
  many agent projects will need the same pattern.
- Our measured finding may matter for v4 design: LLM agents that set dynamic
  fees for competing pools reach cartel fees, and a public fee timelock made
  this worse, not better (see README). Hooks that publish future fees in
  advance may help agents coordinate.
