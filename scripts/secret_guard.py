"""Pre-commit guard: block any staged change containing a private key or API key
from ~/.ethglobal-secrets (public addresses are allowed), or anything shaped like one."""
import json, os, re, subprocess, sys
from pathlib import Path

S = Path.home() / ".ethglobal-secrets"
secrets = []
def add(v):
    v = str(v).strip()
    if len(v) >= 16:
        secrets.append(v.lower()); secrets.append(v.lower().removeprefix("0x"))
for f in S.glob("*"):
    txt = f.read_text(encoding="utf-8", errors="ignore")
    if f.suffix == ".json":
        def walk(o, k=""):
            if isinstance(o, dict):
                for kk, vv in o.items(): walk(vv, kk)
            elif isinstance(o, list):
                for vv in o: walk(vv, k)
            elif "priv" in k.lower() or "secret" in k.lower() or k.lower() in ("key", "mnemonic"):
                add(o)
        walk(json.loads(txt))
    elif "account_id" not in f.name:
        add(txt)
diff = subprocess.run(["git", "diff", "--cached", "-U0"], capture_output=True, text=True,
                      encoding="utf-8", errors="ignore").stdout
added = "\n".join(l for l in diff.splitlines() if l.startswith("+")).lower()
bad = [s for s in set(secrets) if s and s in added]
if bad or re.search(r"sk-ant-[a-z0-9]{8}", added):
    print("secret-guard: staged change contains a secret value; commit blocked")
    sys.exit(1)
if re.search(r"[a-z]:\\{1,2}users\\{1,2}|/[a-z]/users/", added):
    print("secret-guard: staged change contains a local user path; run scripts/redact_paths.py")
    sys.exit(1)
