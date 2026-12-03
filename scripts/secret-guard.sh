#!/bin/sh
# Pre-commit guard: refuse commits that contain any value from ~/.ethglobal-secrets
# or anything that looks like a raw private key or API key.
fail=0
staged=$(git diff --cached --name-only --diff-filter=ACM)
[ -z "$staged" ] && exit 0
for f in $HOME/.ethglobal-secrets/*; do
  for v in $(grep -oE '[A-Za-z0-9_\-]{24,}' "$f" 2>/dev/null); do
    if git diff --cached -U0 | grep -qF -- "$v"; then
      echo "secret-guard: staged change contains a value from $(basename "$f")"; fail=1
    fi
  done
done
if git diff --cached -U0 | grep -E '^\+' | grep -qE 'sk-ant-[A-Za-z0-9]|(0x)?[0-9a-fA-F]{64}\b.*(priv|key|secret)|(priv|key|secret).*(0x)?[0-9a-fA-F]{64}\b|30[0-9a-f]{4}0201010420'; then
  echo "secret-guard: staged change looks like a key"; fail=1
fi
exit $fail
