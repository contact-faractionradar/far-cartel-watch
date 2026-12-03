// Create the Cartel Watch evidence topic (once) and post the pre-registration
// manifest: SHA-256 of the plan and of the code it names.
// Usage: node hedera/prereg.mjs <version> <file> [<file> ...]
import path from "node:path";
import { TopicCreateTransaction, TopicMessageSubmitTransaction } from "@hiero-ledger/sdk";
import { client, operator, loadState, saveState, sha256File, ROOT, hashscan } from "./lib.mjs";

const [version, ...files] = process.argv.slice(2);
if (!version || files.length === 0) throw new Error("usage: prereg.mjs <version> <files...>");

const c = client();
const state = loadState();

if (!state.topicId) {
  const tx = await new TopicCreateTransaction()
    .setTopicMemo("Cartel Watch evidence: pre-registration and run records")
    .setSubmitKey(operator().key.publicKey)
    .setAdminKey(operator().key.publicKey)
    .execute(c);
  const rc = await tx.getReceipt(c);
  state.topicId = rc.topicId.toString();
  state.topicCreateTx = tx.transactionId.toString();
  saveState(state);
  console.log("topic created", state.topicId);
}

const manifest = {
  type: "cartelwatch.preregistration",
  version: Number(version),
  files: Object.fromEntries(files.map(f => [path.relative(ROOT, path.resolve(f)).replaceAll("\\", "/"), sha256File(f)])),
  created: new Date().toISOString(),
};
const msg = JSON.stringify(manifest);
const tx = await new TopicMessageSubmitTransaction().setTopicId(state.topicId).setMessage(msg).execute(c);
const rc = await tx.getReceipt(c);
state.preregistrations = state.preregistrations || [];
state.preregistrations.push({ ...manifest, sequence: rc.topicSequenceNumber.toString(), txId: tx.transactionId.toString() });
saveState(state);
console.log("posted", msg);
console.log("sequence", rc.topicSequenceNumber.toString(), hashscan("topic", state.topicId));
c.close();
