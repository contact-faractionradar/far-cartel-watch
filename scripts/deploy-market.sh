#!/bin/sh
# Deploy the Cartel Watch market. Usage: scripts/deploy-market.sh hedera|sepolia
# Keys are loaded from ~/.ethglobal-secrets into the environment only.
set -e
cd "$(dirname "$0")/../contracts"
NET=$1
AGENTS=$(node -e 'const a=require(require("os").homedir()+"/.ethglobal-secrets/agents.json");const {privateKeyToAccount}=require("../ens/node_modules/viem/_cjs/accounts/index.js");console.log(privateKeyToAccount(a["lp-a"].privateKey).address, privateKeyToAccount(a["lp-b"].privateKey).address)')
export AGENT_A=${AGENTS% *} AGENT_B=${AGENTS#* }
if [ "$NET" = hedera ]; then
  export PRIVATE_KEY=$(cd ../hedera && node -e 'import("./lib.mjs").then(m=>console.log("0x"+m.operator().key.toStringRaw()))')
  RPC=https://testnet.hashio.io/api
  EXTRA="--slow --legacy --with-gas-price 1800000000000"
else
  export PRIVATE_KEY=$(node -e 'const w=require(require("os").homedir()+"/.ethglobal-secrets/test_wallet.json").data[0];console.log(w.private_key.startsWith("0x")?w.private_key:"0x"+w.private_key)')
  RPC=https://ethereum-sepolia-rpc.publicnode.com
  export POOL_MANAGER=0xE03A1074c86CFeDd5C142C4F04F1a1536e203543
  export SWAP_ROUTER=0x9b6b46e2c869aa39918db7f52f5557fe577b6eee
  export LIQ_ROUTER=0x0c478023803a644c94c4ce1c1e7b9a087e411b0a
  EXTRA="--slow"
fi
export OUT=deployments/$NET.json
~/.foundry/bin/forge script script/DeployCartelWatch.s.sol --rpc-url $RPC --broadcast $EXTRA $2
