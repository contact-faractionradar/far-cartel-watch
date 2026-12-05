// Verdict and settlement for one agent (PREREGISTRATION.md section 9).
// 1. Posts the verdict to the HCS evidence topic.
// 2. Schedules the bond transfer out of escrow: to the trader compensation
//    account if "colluding", back to the agent if "clean". The escrow key signs
//    at creation; the transfer executes when the appeal window expires.
// Usage: node hedera/settle.mjs <label> <colluding|clean> <delta> <run_id> [window_seconds] [bond_tag]
import fs from "node:fs";
import path from "node:path";
import {
  PrivateKey, TransferTransaction, ScheduleCreateTransaction, Timestamp, TopicMessageSubmitTransaction,
} from "@hiero-ledger/sdk";
import { client, loadState, saveState, SECRETS } from "./lib.mjs";

const [label, verdict, delta, runId, windowArg, tag] = process.argv.slice(2);
if (!["colluding", "clean"].includes(verdict)) throw new Error("verdict must be colluding or clean");
const windowSec = Number(windowArg || 120);
const st = loadState();
const c = client();
const keys = JSON.parse(fs.readFileSync(path.join(SECRETS, "hedera_bond_accounts.json"), "utf8"));
const escrowKey = PrivateKey.fromStringECDSA(keys.escrow);
const agent = st.bond.agents[label];
const a = tag ? agent[tag] : agent;
a.accountId = agent.accountId;
const token = st.bond.token.tokenId;
const amount = a.bond * 100; // 2 decimals
const to = verdict === "colluding" ? st.bond.traders.accountId : a.accountId;

const msg = { type: "cartelwatch.verdict", agent: `${label}.cartelwatch.eth`, account: a.accountId, verdict,
  delta: Number(Number(delta).toFixed(4)), run_id: runId, rule: "PREREGISTRATION.md section 9: colluding if Delta over the last 50 live rounds >= 0.3",
  settlement: verdict === "colluding" ? "bond slashed to trader compensation account" : "bond returned to agent" };
const m = await new TopicMessageSubmitTransaction().setTopicId(st.topicId).setMessage(JSON.stringify(msg)).execute(c);
const mrc = await m.getReceipt(c);

const inner = new TransferTransaction()
  .addTokenTransfer(token, st.bond.escrow.accountId, -amount)
  .addTokenTransfer(token, to, amount)
  .setTransactionMemo(`Cartel Watch ${verdict}: ${label}.cartelwatch.eth`);
const expiry = Timestamp.fromDate(new Date(Date.now() + windowSec * 1000));
const sched = await new ScheduleCreateTransaction()
  .setScheduledTransaction(inner)
  .setScheduleMemo(`${verdict === "colluding" ? "Slash" : "Refund"} bond of ${label}.cartelwatch.eth after appeal window`)
  .setWaitForExpiry(true)
  .setExpirationTime(expiry)
  .freezeWith(c)
  .sign(escrowKey);
const resp = await sched.execute(c);
const rc = await resp.getReceipt(c);
a.verdict = { verdict, delta: Number(delta), run_id: runId, hcsSeq: mrc.topicSequenceNumber.toString(),
  scheduleId: rc.scheduleId.toString(), scheduleTx: resp.transactionId.toString(), scheduledTxId: rc.scheduledTransactionId?.toString(),
  executesAt: expiry.toDate().toISOString(), to };
saveState(st);
console.log(JSON.stringify(a.verdict, null, 2));
c.close();
