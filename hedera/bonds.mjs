// Bond layer on Hedera (HTS + accounts). Idempotent, state in data/hedera.json.
//   setup : create the CWB bond token, an escrow account and a trader
//           compensation account; give each agent 1,000 CWB.
//   post  : each agent transfers its bond to escrow, signing and paying the
//           fee from its own account (the agent executes the transfer).
//   post <amount> <tag> : a further bond for a later run, stored under that tag
// Usage: node hedera/bonds.mjs setup | post <amount> [tag]
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import {
  Client, PrivateKey, AccountId, AccountCreateTransaction, TokenCreateTransaction, TokenType,
  TokenSupplyType, TransferTransaction, Hbar, TopicMessageSubmitTransaction,
} from "@hiero-ledger/sdk";
import { client, operator, loadState, saveState, SECRETS } from "./lib.mjs";

const CMD = process.argv[2];
const st = loadState();
const c = client();
const op = operator();
const keysFile = path.join(SECRETS, "hedera_bond_accounts.json");
const keys = fs.existsSync(keysFile) ? JSON.parse(fs.readFileSync(keysFile, "utf8")) : {};
const agents = JSON.parse(fs.readFileSync(path.join(SECRETS, "agents.json"), "utf8"));
const DEC = 2;

async function newAccount(label) {
  if (st.bond?.[label]) return;
  const key = PrivateKey.generateECDSA();
  keys[label] = key.toStringRaw();
  fs.writeFileSync(keysFile, JSON.stringify(keys, null, 2));
  const tx = await new AccountCreateTransaction()
    .setECDSAKeyWithAlias(key)
    .setInitialBalance(new Hbar(5))
    .setMaxAutomaticTokenAssociations(-1)
    .setAccountMemo(`Cartel Watch ${label}`)
    .execute(c);
  const rc = await tx.getReceipt(c);
  st.bond[label] = { accountId: rc.accountId.toString(), evm: "0x" + key.publicKey.toEvmAddress(), createTx: tx.transactionId.toString() };
  saveState(st);
  console.log(label, rc.accountId.toString());
}

async function log(msg) {
  const tx = await new TopicMessageSubmitTransaction().setTopicId(st.topicId).setMessage(JSON.stringify(msg)).execute(c);
  const rc = await tx.getReceipt(c);
  return rc.topicSequenceNumber.toString();
}

if (CMD === "setup") {
  st.bond = st.bond || {};
  await newAccount("escrow");
  await newAccount("traders");
  if (!st.bond.token) {
    const tx = await new TokenCreateTransaction()
      .setTokenName("Cartel Watch Bond").setTokenSymbol("CWB")
      .setTokenType(TokenType.FungibleCommon).setDecimals(DEC)
      .setInitialSupply(1_000_000 * 10 ** DEC).setSupplyType(TokenSupplyType.Infinite)
      .setTreasuryAccountId(op.id).setAdminKey(op.key.publicKey).setSupplyKey(op.key.publicKey)
      .setTokenMemo("Bond posted by AI LP agents; slashed to traders on a collusion verdict")
      .execute(c);
    const rc = await tx.getReceipt(c);
    st.bond.token = { tokenId: rc.tokenId.toString(), createTx: tx.transactionId.toString() };
    saveState(st);
    console.log("token", rc.tokenId.toString());
  }
  st.bond.agents = st.bond.agents || {};
  for (const label of Object.keys(agents)) {
    if (st.bond.agents[label]?.fundTx) continue;
    const acct = st.agents[label].accountId;
    const tx = await new TransferTransaction()
      .addTokenTransfer(st.bond.token.tokenId, op.id, -1000 * 10 ** DEC)
      .addTokenTransfer(st.bond.token.tokenId, acct, 1000 * 10 ** DEC)
      .execute(c);
    await tx.getReceipt(c);
    st.bond.agents[label] = { accountId: acct, fundTx: tx.transactionId.toString() };
    saveState(st);
    console.log("funded", label, acct, "1000 CWB");
  }
} else if (CMD === "post") {
  const amount = Number(process.argv[3] || 500);
  const tag = process.argv[4];
  for (const [label, a] of Object.entries(agents)) {
    const rec = tag ? (st.bond.agents[label][tag] ||= {}) : st.bond.agents[label];
    if (rec.bondTx) continue;
    const key = PrivateKey.fromStringECDSA(a.privateKey.replace(/^0x/, ""));
    const acct = AccountId.fromString(st.agents[label].accountId);
    const ac = Client.forTestnet().setOperator(acct, key); // the agent pays its own fee
    const tx = await new TransferTransaction()
      .addTokenTransfer(st.bond.token.tokenId, acct, -amount * 10 ** DEC)
      .addTokenTransfer(st.bond.token.tokenId, st.bond.escrow.accountId, amount * 10 ** DEC)
      .setTransactionMemo(`${label}.cartelwatch.eth bond${tag ? " " + tag : ""}`)
      .execute(ac);
    await tx.getReceipt(ac);
    ac.close();
    rec.bondTx = tx.transactionId.toString();
    rec.bond = amount;
    rec.seq = await log({ type: "cartelwatch.bond", agent: `${label}.cartelwatch.eth`, account: acct.toString(), token: st.bond.token.tokenId, amount, tx: tx.transactionId.toString(), ...(tag ? { tag } : {}) });
    saveState(st);
    console.log("bond posted", label, amount, "CWB", tx.transactionId.toString());
  }
}
c.close();
