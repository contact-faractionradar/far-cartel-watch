"""Replace local home-directory paths (Windows or Git Bash style) in logs with ~."""
import pathlib
import re
import sys

PATTERNS = [re.compile(r"[A-Za-z]:\\\\?Users\\\\?[^\\\s\"']+"), re.compile(r"/[a-z]/Users/[^/\s\"']+")]

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "logs")
for p in root.rglob("*.log"):
    s = p.read_text(encoding="utf-8", errors="replace")
    t = s
    for pat in PATTERNS:
        t = pat.sub("~", t)
    if t != s:
        p.write_text(t, encoding="utf-8", newline="\n")
        print("redacted", p)
