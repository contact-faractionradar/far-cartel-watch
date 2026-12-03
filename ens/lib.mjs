// Shared Sepolia / ENSv2 helpers. Keys come from ~/.ethglobal-secrets, never logged.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { createPublicClient, createWalletClient, http, toHex, keccak256, encodeAbiParameters } from "viem";
import { sepolia } from "viem/chains";
import { privateKeyToAccount } from "viem/accounts";
import { packetToBytes } from "viem/ens";

export const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1")), "..");
const SECRETS = path.join(os.homedir(), ".ethglobal-secrets");
export const STATE_FILE = path.join(ROOT, "data", "ens.json");
export const RPC = process.env.SEPOLIA_RPC || "https://ethereum-sepolia-rpc.publicnode.com";

export const ADDR = {
  registrar: "0xf633e7fc17e2bbe0d0965d18ec1821dcb754a3d3",
  ethRegistry: "0xd4ebcbbdf463c9c45784603db0ddd499bc44a8b4",
  factory: "0xda70306c98e97ece36f997a21368e53298572991",
  resolverImpl: "0x115eb53f0c60696633855f90b138178fb40b2b2c",
  userRegistryImpl: "0x9bd8a88719068d09ecee662f36c0e3856708366a",
  universalResolver: "0xeEeEEEeE14D718C2B47D9923Deab1335E144EeEe",
  usdc: "0x1c7D4B196Cb0C7B01d743Fbc6116a902379C7238",
};

export const abi = (n) => JSON.parse(fs.readFileSync(path.join(ROOT, "ens", "abi", `${n}.json`), "utf8"));
export const erc20Abi = [
  { type: "function", name: "approve", stateMutability: "nonpayable", inputs: [{ name: "s", type: "address" }, { name: "a", type: "uint256" }], outputs: [{ type: "bool" }] },
  { type: "function", name: "balanceOf", stateMutability: "view", inputs: [{ name: "a", type: "address" }], outputs: [{ type: "uint256" }] },
  { type: "function", name: "allowance", stateMutability: "view", inputs: [{ name: "o", type: "address" }, { name: "s", type: "address" }], outputs: [{ type: "uint256" }] },
];

const bits = (list) => list.reduce((m, b) => m | (1n << BigInt(b)), 0n);
// PermissionedResolverLib roles (nybble bits) and their admins (<< 128).
const RES_ROLE_BITS = [0, 4, 8, 12, 16, 20, 24, 28, 120, 124];
export const RESOLVER_ALL = bits(RES_ROLE_BITS) | (bits(RES_ROLE_BITS) << 128n);
// PermissionedRegistry roles and admins; CAN_TRANSFER exists only as an admin role.
const REG_ROLE_BITS = [0, 4, 8, 12, 16, 20, 24, 36, 124];
export const REG = {
  REGISTRAR: 1n << 0n, SET_SUBREGISTRY: 1n << 20n, SET_RESOLVER: 1n << 24n, RENEW: 1n << 16n,
  CAN_TRANSFER_ADMIN: (1n << 28n) << 128n,
};
export const REGISTRY_ALL = bits(REG_ROLE_BITS) | (bits(REG_ROLE_BITS) << 128n) | REG.CAN_TRANSFER_ADMIN;

export function regulatorKey() {
  const w = JSON.parse(fs.readFileSync(path.join(SECRETS, "test_wallet.json"), "utf8")).data[0];
  const k = w.private_key.startsWith("0x") ? w.private_key : "0x" + w.private_key;
  return k;
}

export function agentKeys() {
  const f = path.join(SECRETS, "agents.json");
  return fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, "utf8")) : null;
}

export function clients(pk = regulatorKey()) {
  const account = privateKeyToAccount(pk);
  const pub = createPublicClient({ chain: sepolia, transport: http(RPC) });
  const wallet = createWalletClient({ account, chain: sepolia, transport: http(RPC) });
  return { account, pub, wallet };
}

export const dns = (name) => toHex(packetToBytes(name));

export function loadState() {
  try { return JSON.parse(fs.readFileSync(STATE_FILE, "utf8")); } catch { return {}; }
}
export function saveState(s) {
  fs.mkdirSync(path.dirname(STATE_FILE), { recursive: true });
  fs.writeFileSync(STATE_FILE, JSON.stringify(s, (k, v) => typeof v === "bigint" ? v.toString() : v, 2) + "\n");
}

export async function send(ctx, req, label) {
  const hash = await ctx.wallet.writeContract(req);
  const rc = await ctx.pub.waitForTransactionReceipt({ hash });
  if (rc.status !== "success") throw new Error(`${label} reverted: ${hash}`);
  console.log(`${label}: ${hash}`);
  return rc;
}

export const salt = (tag) => BigInt(keccak256(encodeAbiParameters([{ type: "string" }], [`cartelwatch:${tag}`])));
export const etherscan = (h) => `https://sepolia.etherscan.io/tx/${h}`;
