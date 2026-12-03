// Resolve names and text records through the ENS Universal Resolver (no
// hard-coded resolver addresses). Usage: node ens/read.mjs <name> [key ...]
import { createPublicClient, http } from "viem";
import { sepolia } from "viem/chains";
import { normalize } from "viem/ens";
import { RPC, ADDR } from "./lib.mjs";
const ur = { universalResolverAddress: ADDR.universalResolver };

const pub = createPublicClient({ chain: sepolia, transport: http(RPC) });
const [name, ...keys] = process.argv.slice(2);
const n = normalize(name);
console.log("resolver", await pub.getEnsResolver({ name: n, ...ur }).catch(e => "ERR " + e.shortMessage));
console.log("addr", await pub.getEnsAddress({ name: n, ...ur }).catch(e => "ERR " + e.shortMessage));
for (const k of keys) console.log(k, "=", await pub.getEnsText({ name: n, key: k, ...ur }).catch(e => "ERR " + e.shortMessage));
