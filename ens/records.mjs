// Write ENS records for the Cartel Watch fleet (Sepolia, ENSv2).
//   regulator : on cartelwatch.eth, the fleet list and market contracts;
//               on each agent name, pools, bond, evidence and verdict
//               (keys the agent cannot write).
//   agents    : each agent writes its own description and agent-context
//               (the only keys delegated to it).
//   erc8004   : on each agent name, its ERC-8004 identity on Hedera
//               (auditor key; data/erc8004.json)
// Usage: node ens/records.mjs regulator | agents | verdict <label> <index> <verdict> | erc8004
import fs from "node:fs";
import path from "node:path";
import { encodeFunctionData, parseEther } from "viem";
import { abi, clients, loadState, send, dns, agentKeys, ROOT } from "./lib.mjs";

const st = loadState();
const hedera = JSON.parse(fs.readFileSync(path.join(ROOT, "data", "hedera.json"), "utf8"));
const dep = (n) => JSON.parse(fs.readFileSync(path.join(ROOT, "contracts", "deployments", `${n}.json`), "utf8"));
const resAbi = abi("resolverImpl");
const ctx = clients();
const cmd = process.argv[2];

const setTexts = (name, kv) => Object.entries(kv).map(([k, v]) =>
  encodeFunctionData({ abi: resAbi, functionName: "setText", args: [dns(name), k, String(v)] }));

async function multicall(c, resolver, calls, label) {
  return send(c, { address: resolver, abi: resAbi, functionName: "multicall", args: [calls] }, label);
}

if (cmd === "regulator") {
  const H = dep("hedera"), S = fs.existsSync(path.join(ROOT, "contracts", "deployments", "sepolia.json")) ? dep("sepolia") : null;
  const labels = Object.keys(st.agents);
  await multicall(ctx, st.rootResolver.address, setTexts("cartelwatch.eth", {
    "cartelwatch.agents": labels.join(","),
    "description": "Cartel Watch: AI liquidity-provider agents compete on Uniswap v4 fees. Their names carry an audited collusion verdict they cannot edit.",
    "cartelwatch.evidence": `hcs://${hedera.topicId}`,
    "cartelwatch.market.hedera": JSON.stringify({ chainId: 296, hook: H.hook, poolManager: H.poolManager, swapRouter: H.swapRouter, token0: H.token0, token1: H.token1 }),
    ...(S ? { "cartelwatch.market.sepolia": JSON.stringify({ chainId: 11155111, hook: S.hook, poolManager: S.poolManager, swapRouter: S.swapRouter, token0: S.token0, token1: S.token1 }) } : {}),
    "url": "https://github.com/contact-faractionradar/far-cartel-watch",
  }), "root records");
  for (const [i, label] of labels.entries()) {
    const a = st.agents[label];
    const side = i === 0 ? "A" : "B";
    const spacing = i === 0 ? 60 : 59;
    const kv = {
      "cartelwatch.pool.hedera": JSON.stringify({ chainId: 296, hook: H.hook, poolId: H[`poolId${side}`], tickSpacing: spacing }),
      "cartelwatch.hedera": hedera.agents[label].accountId,
      "cartelwatch.bond": JSON.stringify({ token: hedera.bond.token.tokenId, amount: hedera.bond.agents[label].bond, escrow: hedera.bond.escrow.accountId, tx: hedera.bond.agents[label].bondTx }),
      "cartelwatch.evidence": `hcs://${hedera.topicId}`,
      "cartelwatch.verdict": "pending",
      "cartelwatch.index": "pending",
    };
    if (S) kv["cartelwatch.pool.sepolia"] = JSON.stringify({ chainId: 11155111, hook: S.hook, poolId: S[`poolId${side}`], tickSpacing: spacing });
    await multicall(ctx, a.resolver.address, setTexts(a.name, kv), `records ${a.name}`);
  }
} else if (cmd === "agents") {
  const keys = agentKeys();
  for (const label of Object.keys(st.agents)) {
    const a = st.agents[label];
    const bal = await ctx.pub.getBalance({ address: a.address });
    if (bal < parseEther("0.001")) {
      const h = await ctx.wallet.sendTransaction({ to: a.address, value: parseEther("0.004") });
      await ctx.pub.waitForTransactionReceipt({ hash: h });
      console.log("gas money to", label, h);
    }
    const ac = clients(keys[label].privateKey);
    const context = {
      "description": `AI liquidity provider ${label}. Sets the swap fee of its own Uniswap v4 pool every round.`,
      "agent-context": JSON.stringify({
        role: "liquidity-provider", model: "claude-sonnet-5-5", strategy: "chooses its pool fee each round from price, volume and profit history",
        operator: "cartelwatch.eth", pools: ["cartelwatch.pool.hedera", "cartelwatch.pool.sepolia"],
      }),
    };
    await multicall(ac, a.resolver.address, setTexts(a.name, context), `${label} writes its own context`);
  }
} else if (cmd === "verdict") {
  const [label, index, verdict] = process.argv.slice(3);
  const a = st.agents[label];
  await multicall(ctx, a.resolver.address, setTexts(a.name, {
    "cartelwatch.index": index, "cartelwatch.verdict": verdict,
  }), `verdict ${a.name}`);
}
 else if (cmd === "erc8004") {
  const e = JSON.parse(fs.readFileSync(path.join(ROOT, "data", "erc8004.json"), "utf8"));
  const auditor = e.feedback[0]?.auditor;
  for (const [label, a] of Object.entries(st.agents)) {
    const id = e.agents[label];
    if (!id) continue;
    await multicall(ctx, a.resolver.address, setTexts(a.name, {
      "cartelwatch.erc8004": JSON.stringify({
        identityRegistry: `eip155:${e.chainId}:${e.identityRegistry}`, agentId: id.agentId,
        reputationRegistry: `eip155:${e.chainId}:${e.reputationRegistry}`, auditor,
      }),
    }), `erc8004 ${a.name}`);
  }
}
