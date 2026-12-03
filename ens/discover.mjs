// Market discovery through ENS (Sepolia, ENSv2 Universal Resolver).
// Starting from one name, cartelwatch.eth, find every agent, its address, its
// pool on the requested chain, its bond and its verdict. Nothing else is
// configured: no pool, hook or agent address appears in the caller's code.
// Usage: node ens/discover.mjs <chain: hedera|sepolia> [root name]
import { createPublicClient, http } from "viem";
import { sepolia } from "viem/chains";
import { normalize } from "viem/ens";
import { RPC, ADDR } from "./lib.mjs";

const chain = process.argv[2] || "hedera";
const root = normalize(process.argv[3] || "cartelwatch.eth");
const pub = createPublicClient({ chain: sepolia, transport: http(RPC) });
const ur = { universalResolverAddress: ADDR.universalResolver };
async function text(name, key) {
  for (let i = 0; ; i++) {
    try {
      const v = await pub.getEnsText({ name, key, ...ur });
      if (v !== null || i >= 3) return v;
    } catch (e) { if (i >= 3) throw e; }
    await new Promise(r => setTimeout(r, 1000 * (i + 1)));
  }
}

const labels = (await text(root, "cartelwatch.agents")).split(",").map(s => s.trim()).filter(Boolean);
const market = JSON.parse(await text(root, `cartelwatch.market.${chain}`));
const agents = [];
for (const label of labels) {
  const name = normalize(`${label}.${root}`);
  const [address, pool, verdict, index, hedera] = await Promise.all([
    pub.getEnsAddress({ name, ...ur }),
    text(name, `cartelwatch.pool.${chain}`),
    text(name, "cartelwatch.verdict"),
    text(name, "cartelwatch.index"),
    text(name, "cartelwatch.hedera"),
  ]);
  agents.push({ label, name, address, pool: JSON.parse(pool), verdict, index, hedera });
}
console.log(JSON.stringify({ root, chain, market, agents, evidence: await text(root, "cartelwatch.evidence") }));
