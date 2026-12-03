// Fund each agent's Hedera account with HBAR for gas. Sending to the agent's
// EVM address auto-creates a Hedera account aliased to the same ECDSA key the
// agent uses on Sepolia, so the agent has one identity on both chains.
// Usage: node hedera/fund-agents.mjs <hbar-each>
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { TransferTransaction, Hbar, AccountId, PrivateKey } from "@hiero-ledger/sdk";
import { client, operator, loadState, saveState } from "./lib.mjs";

const amount = Number(process.argv[2] || 20);
const agents = JSON.parse(fs.readFileSync(path.join(os.homedir(), ".ethglobal-secrets", "agents.json"), "utf8"));
const c = client();
const st = loadState();
st.agents = st.agents || {};
for (const [label, a] of Object.entries(agents)) {
  const evm = PrivateKey.fromStringECDSA(a.privateKey.replace(/^0x/, "")).publicKey.toEvmAddress();
  const to = AccountId.fromEvmAddress(0, 0, evm);
  const tx = await new TransferTransaction()
    .addHbarTransfer(operator().id, new Hbar(-amount))
    .addHbarTransfer(to, new Hbar(amount))
    .execute(c);
  await tx.getReceipt(c);
  await new Promise(r => setTimeout(r, 4000));
  const info = await (await fetch(`https://testnet.mirrornode.hedera.com/api/v1/accounts/0x${evm}`)).json();
  st.agents[label] = { ...(st.agents[label] || {}), evm: "0x" + evm, accountId: info.account, fundTx: tx.transactionId.toString() };
  console.log(label, "0x" + evm, info.account, `${amount} HBAR`, tx.transactionId.toString());
}
saveState(st);
c.close();
