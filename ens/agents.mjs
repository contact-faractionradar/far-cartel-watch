// Spawn agent identities under cartelwatch.eth.
// Each agent: one ECDSA key (same key on Sepolia and Hedera), its own
// PermissionedResolver (regulator holds root roles; the agent may only write
// `description` and `agent-context`), and a subname in our UserRegistry owned by
// the agent but without the right to change its resolver.
// Usage: node ens/agents.mjs lp-a lp-b
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { encodeFunctionData, keccak256, toHex } from "viem";
import { generatePrivateKey, privateKeyToAccount } from "viem/accounts";
import { ADDR, abi, clients, loadState, saveState, send, dns, RESOLVER_ALL, REG } from "./lib.mjs";
import { deployResolver } from "./setup.mjs";

const AGENT_WRITABLE = ["description", "agent-context"];
const secretsFile = path.join(os.homedir(), ".ethglobal-secrets", "agents.json");
const keys = fs.existsSync(secretsFile) ? JSON.parse(fs.readFileSync(secretsFile, "utf8")) : {};
const ctx = clients();
const me = ctx.account.address;
const st = loadState();
st.agents = st.agents || {};
const resAbi = abi("resolverImpl");
const regAbi = abi("userRegistryImpl");

for (const label of process.argv.slice(2)) {
  if (!keys[label]) {
    keys[label] = { privateKey: generatePrivateKey() };
    fs.writeFileSync(secretsFile, JSON.stringify(keys, null, 2));
  }
  const agentAddr = privateKeyToAccount(keys[label].privateKey).address;
  const a = st.agents[label] || { address: agentAddr, name: `${label}.cartelwatch.eth` };
  st.agents[label] = a;
  console.log(label, agentAddr);

  if (!a.resolver) {
    a.resolver = await deployResolver(`resolver:${label}`, [{ account: me, roleBitmap: RESOLVER_ALL }]);
    saveState(st);
  }
  if (!a.delegated) {
    a.delegated = {};
    for (const key of AGENT_WRITABLE) {
      // The setter call is used only to name the permission (setText on this key).
      const setter = encodeFunctionData({ abi: resAbi, functionName: "setText", args: [dns(a.name), key, ""] });
      const r = await send(ctx, { address: a.resolver.address, abi: resAbi, functionName: "grantSetterRoles", args: [setter, agentAddr] }, `delegate ${key} to ${label}`);
      a.delegated[key] = r.transactionHash;
    }
    saveState(st);
  }
  if (!a.registered) {
    const expiry = BigInt(Math.floor(Date.now() / 1000) + 300 * 24 * 3600);
    // Agent owns the name (identity) and may renew it, but cannot move it to another resolver.
    const r = await send(ctx, {
      address: st.subregistry.address, abi: regAbi, functionName: "register",
      args: [label, agentAddr, "0x0000000000000000000000000000000000000000", a.resolver.address, REG.RENEW, expiry],
    }, `register ${a.name}`);
    a.registered = r.transactionHash;
    saveState(st);
  }
  if (!a.addrSet) {
    const r = await send(ctx, { address: a.resolver.address, abi: resAbi, functionName: "setAddress", args: [dns(a.name), 60n, agentAddr] }, `addr ${a.name}`);
    a.addrSet = r.transactionHash;
    saveState(st);
  }
}
console.log(JSON.stringify(st.agents, null, 2));
