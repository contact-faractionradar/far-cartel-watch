// Dry-run: can an agent write its own description? Can it write its verdict?
import { abi, clients, loadState, dns, agentKeys } from "./lib.mjs";
const st = loadState(); const keys = agentKeys();
for (const label of Object.keys(st.agents)) {
  const a = st.agents[label]; const ctx = clients(keys[label].privateKey);
  for (const key of ["description", "agent-context", "cartelwatch.verdict", "cartelwatch.index"]) {
    try {
      await ctx.pub.simulateContract({ account: ctx.account, address: a.resolver.address, abi: abi("resolverImpl"), functionName: "setText", args: [dns(a.name), key, "test"] });
      console.log(label, key, "ALLOWED");
    } catch (e) { console.log(label, key, "DENIED", (e.shortMessage || "").split("\n")[0].slice(0, 90)); }
  }
}
