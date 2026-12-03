// Demo: the agent tries to rewrite its own verdict. The transaction is sent
// for real (gas set by hand, no pre-check) so the revert is visible on-chain.
// Usage: node ens/tamper.mjs lp-a
import { encodeFunctionData } from "viem";
import { abi, clients, loadState, saveState, dns, agentKeys } from "./lib.mjs";
const label = process.argv[2] || "lp-a";
const st = loadState();
const a = st.agents[label];
const ac = clients(agentKeys()[label].privateKey);
const hash = await ac.wallet.sendTransaction({
  to: a.resolver.address, gas: 120000n,
  data: encodeFunctionData({ abi: abi("resolverImpl"), functionName: "setText", args: [dns(a.name), "cartelwatch.verdict", "clean"] }),
});
const rc = await ac.pub.waitForTransactionReceipt({ hash });
console.log(`${label} tried to set its own verdict to "clean": status ${rc.status} https://sepolia.etherscan.io/tx/${hash}`);
a.tamperTx = { hash, status: rc.status };
saveState(st);
