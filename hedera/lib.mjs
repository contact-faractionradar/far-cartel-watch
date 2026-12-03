// Shared Hedera helpers. Secrets are read from ~/.ethglobal-secrets and never logged.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import crypto from "node:crypto";
import { Client, PrivateKey, AccountId } from "@hiero-ledger/sdk";

export const SECRETS = path.join(os.homedir(), ".ethglobal-secrets");
export const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1")), "..");
export const STATE_FILE = path.join(ROOT, "data", "hedera.json");

export function readSecret(name) {
  return fs.readFileSync(path.join(SECRETS, name), "utf8").trim();
}

export function operator() {
  const id = AccountId.fromString(readSecret("hedera_portal_account_id.txt"));
  const key = PrivateKey.fromStringECDSA(readSecret("hedera_portal_private_key.txt"));
  return { id, key };
}

export function client() {
  const { id, key } = operator();
  return Client.forTestnet().setOperator(id, key);
}

export function loadState() {
  try { return JSON.parse(fs.readFileSync(STATE_FILE, "utf8")); } catch { return {}; }
}

export function saveState(s) {
  fs.mkdirSync(path.dirname(STATE_FILE), { recursive: true });
  fs.writeFileSync(STATE_FILE, JSON.stringify(s, null, 2) + "\n");
}

export function sha256File(p) {
  return crypto.createHash("sha256").update(fs.readFileSync(p)).digest("hex");
}

export const hashscan = (kind, id) => `https://hashscan.io/testnet/${kind}/${id}`;
