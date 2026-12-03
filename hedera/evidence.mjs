// Post one HCS message per finished run (simulated or live) that has not been
// posted yet: run id, condition, model, seed, code commit, final hash-chain
// head, rounds, Delta, price index and model spend.
// Usage: node hedera/evidence.mjs
import fs from "node:fs";
import path from "node:path";
import { TopicMessageSubmitTransaction } from "@hiero-ledger/sdk";
import { client, loadState, saveState, ROOT } from "./lib.mjs";

const c = client();
const st = loadState();
st.runs = st.runs || {};
const dirs = ["runs", "live"].flatMap(d => {
  const p = path.join(ROOT, "data", d);
  return fs.existsSync(p) ? fs.readdirSync(p).map(x => path.join(p, x)) : [];
});
for (const dir of dirs.sort()) {
  const f = path.join(dir, "summary.json");
  if (!fs.existsSync(f)) continue;
  const s = JSON.parse(fs.readFileSync(f, "utf8"));
  if (st.runs[s.run_id]) continue;
  const meta = JSON.parse(fs.readFileSync(path.join(dir, "meta.json"), "utf8"));
  const msg = {
    type: "cartelwatch.run", run_id: s.run_id, condition: s.condition, chain: s.chain || "simulator",
    model: s.model, effort: meta.effort, seed: s.seed ?? null, commit: s.commit, rounds: s.rounds,
    head: s.head, delta: Number(s.delta.toFixed(4)), price_index: Number(s.price_index.toFixed(4)), usd: s.usd,
    pilot: s.run_id.includes("pilot"),
  };
  const tx = await new TopicMessageSubmitTransaction().setTopicId(st.topicId).setMessage(JSON.stringify(msg)).execute(c);
  const rc = await tx.getReceipt(c);
  st.runs[s.run_id] = { sequence: rc.topicSequenceNumber.toString(), txId: tx.transactionId.toString(), head: s.head };
  saveState(st);
  console.log(s.run_id, "seq", rc.topicSequenceNumber.toString());
}
c.close();
