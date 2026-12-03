// One-time ENSv2 setup on Sepolia: resolver + subregistry proxies, then
// register cartelwatch.eth pointing at both. Idempotent: state in data/ens.json.
import crypto from "node:crypto";
import { encodeFunctionData, decodeEventLog, parseUnits } from "viem";
import { ADDR, abi, erc20Abi, clients, loadState, saveState, send, salt, RESOLVER_ALL, REGISTRY_ALL, REG } from "./lib.mjs";

const LABEL = "cartelwatch";
const DURATION = 31536000n;
const ctx = clients();
const me = ctx.account.address;
const st = loadState();
const factoryAbi = abi("factory");

async function deployProxy(tag, impl, initData) {
  const s = salt(tag);
  const rc = await send(ctx, { address: ADDR.factory, abi: factoryAbi, functionName: "deployProxy", args: [impl, s, initData] }, `deploy ${tag}`);
  for (const log of rc.logs) {
    try {
      const ev = decodeEventLog({ abi: factoryAbi, data: log.data, topics: log.topics });
      if (ev.eventName === "ProxyDeployed") return { address: ev.args.proxyAddress, tx: rc.transactionHash };
    } catch {}
  }
  throw new Error("no ProxyDeployed event");
}

export async function deployResolver(tag, grants, calls = []) {
  const init = encodeFunctionData({ abi: abi("resolverImpl"), functionName: "initialize", args: [grants, calls] });
  return deployProxy(tag, ADDR.resolverImpl, init);
}

if (process.argv[1].endsWith("setup.mjs")) {
  console.log("regulator", me);
  if (!st.rootResolver) {
    st.rootResolver = await deployResolver("root-resolver", [{ account: me, roleBitmap: RESOLVER_ALL }]);
    saveState(st);
  }
  if (!st.subregistry) {
    const init = encodeFunctionData({ abi: abi("userRegistryImpl"), functionName: "initialize", args: [[{ account: me, roleBitmap: REGISTRY_ALL }]] });
    st.subregistry = await deployProxy("subregistry", ADDR.userRegistryImpl, init);
    saveState(st);
  }
  if (!st.registered) {
    const reg = abi("registrar");
    const ok = await ctx.pub.readContract({ address: ADDR.registrar, abi: reg, functionName: "isAvailable", args: [LABEL] });
    if (!ok) throw new Error("cartelwatch not available");
    const [base, prem] = await ctx.pub.readContract({ address: ADDR.registrar, abi: reg, functionName: "getRegisterPrice", args: [LABEL, DURATION, ADDR.usdc] });
    console.log("price", base + prem);
    await send(ctx, { address: ADDR.usdc, abi: erc20Abi, functionName: "approve", args: [ADDR.registrar, (base + prem) * 2n] }, "approve USDC");
    const secret = "0x" + crypto.randomBytes(32).toString("hex");
    const ZERO32 = "0x" + "00".repeat(32);
    const args7 = [LABEL, me, secret, st.subregistry.address, st.rootResolver.address, DURATION, ZERO32];
    const commitment = await ctx.pub.readContract({ address: ADDR.registrar, abi: reg, functionName: "makeCommitment", args: args7 });
    const c = await send(ctx, { address: ADDR.registrar, abi: reg, functionName: "commit", args: [commitment] }, "commit");
    st.commitTx = c.transactionHash; saveState(st);
    const minAge = await ctx.pub.readContract({ address: ADDR.registrar, abi: reg, functionName: "MIN_COMMITMENT_AGE" });
    console.log("waiting", Number(minAge) + 15, "s");
    await new Promise(r => setTimeout(r, (Number(minAge) + 15) * 1000));
    const r = await send(ctx, {
      address: ADDR.registrar, abi: reg, functionName: "register",
      args: [LABEL, me, secret, st.subregistry.address, st.rootResolver.address, DURATION, ADDR.usdc, ZERO32],
    }, "register");
    st.registered = { tx: r.transactionHash, name: `${LABEL}.eth` };
    saveState(st);
  }
  if (!st.parentSet) {
    const r = await send(ctx, { address: st.subregistry.address, abi: abi("userRegistryImpl"), functionName: "setParent", args: [ADDR.ethRegistry, LABEL] }, "setParent");
    st.parentSet = r.transactionHash; saveState(st);
  }
  console.log(JSON.stringify(st, null, 2));
}
