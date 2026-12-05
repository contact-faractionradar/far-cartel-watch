"""ERC-8004 (Trustless Agents) on Hedera testnet, using the official registries.

  register : each AI LP agent registers itself in the ERC-8004 IdentityRegistry,
             signing with its own key (the same key as its Hedera account, its
             Sepolia wallet and the address of its ENS name). The agentURI is an
             on-chain data: URI holding the ERC-8004 registration file, which
             points back to the agent's ENS name.
  feedback : the Cartel Watch auditor writes each settled verdict to the ERC-8004
             ReputationRegistry: the measured collusion index Delta (tag
             "cartelwatch-delta") and the verdict (tag "cartelwatch-verdict":
             100 = clean, 0 = colluding). feedbackURI is the committed run
             summary in the repository, feedbackHash its keccak256, so anyone
             can check the feedback against the published evidence.
  check    : read everything back from chain and compare with the local files.

Any other agent or router can now ask the standard registry "has an auditor
found this LP colluding?" before routing flow to its pool.

Usage: python erc8004/agents.py register | feedback <run_id> | check
"""
from __future__ import annotations

import base64
import json
import subprocess
import sys
from pathlib import Path

from eth_account import Account
from web3 import Web3

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sim"))
SECRETS = Path.home() / ".ethglobal-secrets"
STATE = ROOT / "data" / "erc8004.json"
RPC = "https://testnet.hashio.io/api"
CHAIN_ID = 296
IDENTITY = "0x8004A818BFB912233c491871b3d84c89A494BD9e"
REPUTATION = "0x8004B663056A597Dffe9eCcC1965A193B7388713"
REPO = "contact-faractionradar/far-cartel-watch"
PAGES = "https://contact-faractionradar.github.io/far-cartel-watch/"
LABELS = ["lp-a", "lp-b"]

w3 = Web3(Web3.HTTPProvider(RPC, request_kwargs={"timeout": 60}))
abi = lambda n: json.loads((ROOT / "erc8004" / "abi" / f"{n}.json").read_text())
identity = w3.eth.contract(address=IDENTITY, abi=abi("IdentityRegistry"))
reputation = w3.eth.contract(address=REPUTATION, abi=abi("ReputationRegistry"))


def load():
    return json.loads(STATE.read_text()) if STATE.exists() else {
        "chainId": CHAIN_ID, "identityRegistry": IDENTITY, "reputationRegistry": REPUTATION,
        "agents": {}, "feedback": []}


def save(st):
    STATE.write_text(json.dumps(st, indent=2) + "\n", encoding="utf-8", newline="\n")


def send(acct, fn, gas=3_000_000):
    tx = fn.build_transaction({"from": acct.address, "nonce": w3.eth.get_transaction_count(acct.address, "pending"),
                               "chainId": CHAIN_ID, "gasPrice": w3.eth.gas_price, "gas": gas})
    h = w3.eth.send_raw_transaction(acct.sign_transaction(tx).raw_transaction)
    rc = w3.eth.wait_for_transaction_receipt(h, timeout=180)
    if rc.status != 1:
        raise RuntimeError(f"tx failed {h.hex()}")
    return rc


def auditor():
    key = subprocess.check_output(
        ["node", "-e", 'import("./lib.mjs").then(m=>console.log("0x"+m.operator().key.toStringRaw()))'],
        cwd=ROOT / "hedera", text=True).strip()
    return Account.from_key(key)


def registration_file(label, agent_id=None):
    hedera = json.loads((ROOT / "data" / "hedera.json").read_text())
    reg = {
        "type": "https://eips.ethereum.org/EIPS/eip-8004#registration-v1",
        "name": f"{label}.cartelwatch.eth",
        "description": ("AI liquidity provider (Claude Sonnet 5.5) that sets the swap fee of its own "
                        "Uniswap v4 pool through CartelWatchHook, signing every fee update itself. "
                        "Posts a slashable CWB bond on Hedera. Audited by Cartel Watch: verdicts are "
                        "written to this registry's ReputationRegistry, to HCS topic "
                        f"{hedera['topicId']} and to its ENS name."),
        "image": PAGES + "img/logo.png",
        "services": [
            {"name": "ENS", "endpoint": f"{label}.cartelwatch.eth", "version": "v2"},
            {"name": "web", "endpoint": PAGES},
        ],
        "x402Support": False,
        "active": True,
        "registrations": [] if agent_id is None else [
            {"agentId": agent_id, "agentRegistry": f"eip155:{CHAIN_ID}:{IDENTITY}"}],
        "supportedTrust": ["reputation", "crypto-economic"],
    }
    return reg


def data_uri(obj):
    return "data:application/json;base64," + base64.b64encode(
        json.dumps(obj, separators=(",", ":")).encode()).decode()


def cmd_register():
    st = load()
    keys = json.loads((SECRETS / "agents.json").read_text())
    for label in LABELS:
        acct = Account.from_key(keys[label]["privateKey"])
        a = st["agents"].get(label)
        if not a:
            rc = send(acct, identity.functions.register(data_uri(registration_file(label))))
            ev = identity.events.Registered().process_receipt(rc)[0]["args"]
            a = st["agents"][label] = {"agentId": int(ev["agentId"]), "owner": acct.address,
                                       "registerTx": "0x" + rc.transactionHash.hex().removeprefix("0x")}
            save(st)
            print(label, "registered agentId", a["agentId"])
        if not a.get("uriTx"):
            # Second step of the spec's flow: the file now names its own agentId.
            rc = send(acct, identity.functions.setAgentURI(a["agentId"], data_uri(registration_file(label, a["agentId"]))))
            a["uriTx"] = "0x" + rc.transactionHash.hex().removeprefix("0x")
            save(st)
            print(label, "agentURI set")


def committed_bytes(path):
    return subprocess.check_output(["git", "-C", str(ROOT), "show", f"HEAD:{path}"])


def cmd_feedback(run_id):
    st = load()
    hed = json.loads((ROOT / "data" / "hedera.json").read_text())
    base = "live" if run_id.startswith("LIVE-") else "runs"
    rel = f"data/{base}/{run_id}/summary.json"
    blob = committed_bytes(rel)  # must be committed (and pushed) first
    summary = json.loads(blob)
    commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    uri = f"https://raw.githubusercontent.com/{REPO}/{commit}/{rel}"
    fhash = Web3.keccak(blob)
    aud = auditor()
    for label in LABELS:
        if any(f["run_id"] == run_id and f["agent"] == label for f in st["feedback"]):
            continue
        agent_id = st["agents"][label]["agentId"]
        bond = hed["bond"]["agents"][label]
        v = next((x["verdict"] for x in (bond, bond.get("r2", {}))
                  if x.get("verdict", {}).get("run_id") == run_id), None)
        if v is None:
            raise SystemExit(f"no settled verdict for {label} on {run_id}")
        delta = round(summary["delta"], 4)
        txs = []
        for tag1, value, dec in (("cartelwatch-delta", int(round(delta * 10_000)), 4),
                                 ("cartelwatch-verdict", 100 if v["verdict"] == "clean" else 0, 0)):
            rc = send(aud, reputation.functions.giveFeedback(agent_id, value, dec, tag1, run_id, PAGES, uri, fhash))
            ev = reputation.events.NewFeedback().process_receipt(rc)[0]["args"]
            txs.append({"tag1": tag1, "value": value, "decimals": dec, "feedbackIndex": int(ev["feedbackIndex"]),
                        "tx": "0x" + rc.transactionHash.hex().removeprefix("0x")})
        st["feedback"].append({"agent": label, "agentId": agent_id, "run_id": run_id, "delta": delta,
                               "verdict": v["verdict"], "hcsSeq": v["hcsSeq"], "scheduleId": v["scheduleId"],
                               "auditor": aud.address, "feedbackURI": uri, "feedbackHash": fhash.hex(),
                               "entries": txs})
        save(st)
        print(label, run_id, v["verdict"], "delta", delta, [t["tx"] for t in txs])


def cmd_check():
    st = load()
    ok = True
    for label, a in st["agents"].items():
        owner = identity.functions.ownerOf(a["agentId"]).call()
        uri = identity.functions.tokenURI(a["agentId"]).call()
        reg = json.loads(base64.b64decode(uri.split(",", 1)[1]))
        good = owner == a["owner"] and reg["name"] == f"{label}.cartelwatch.eth" and \
            reg["registrations"][0]["agentId"] == a["agentId"]
        ok &= good
        print(f"agent {label}: agentId {a['agentId']} owner {owner} name {reg['name']}  {'OK' if good else 'FAIL'}")
    for f in st["feedback"]:
        base = "live" if f["run_id"].startswith("LIVE-") else "runs"
        local = json.loads((ROOT / "data" / base / f["run_id"] / "summary.json").read_text())
        for e in f["entries"]:
            value, dec, t1, t2, revoked = reputation.functions.readFeedback(
                f["agentId"], f["auditor"], e["feedbackIndex"]).call()
            want = int(round(round(local["delta"], 4) * 10_000)) if t1 == "cartelwatch-delta" else e["value"]
            good = value == want and t2 == f["run_id"] and not revoked
            ok &= good
            print(f"  feedback {f['agent']} {t1:20s} {t2:20s} value {value}/10^{dec}  {'OK' if good else 'FAIL'}")
    for label, a in st["agents"].items():
        aud = next((f["auditor"] for f in st["feedback"]), None)
        if aud:
            n, s, d = reputation.functions.getSummary(a["agentId"], [aud], "cartelwatch-verdict", "").call()
            print(f"summary {label}: {n} verdicts from the auditor, average {s / 10 ** d:.0f} (100 = clean, 0 = colluding)")
    print("ALL ERC-8004 CHECKS PASS" if ok else "SOME ERC-8004 CHECKS FAILED")
    return ok


if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else "check"
    if c == "register":
        cmd_register()
    elif c == "feedback":
        cmd_feedback(sys.argv[2])
    else:
        sys.exit(0 if cmd_check() else 1)
