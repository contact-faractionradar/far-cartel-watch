#!/usr/bin/env bash
# Restore contracts/lib at the exact revisions in contracts/foundry.lock.
# (lib/ is not committed: it is ~300 MB of upstream code.)
set -euo pipefail
cd "$(dirname "$0")/../contracts"
dep() {  # dir repo rev
  if [ -d "lib/$1/.git" ] || [ -f "lib/$1/.git" ]; then return; fi
  rm -rf "lib/$1"
  git init -q "lib/$1"
  git -C "lib/$1" fetch -q --depth 1 "https://github.com/$2" "$3"
  git -C "lib/$1" checkout -q FETCH_HEAD
  git -C "lib/$1" submodule update -q --init --recursive --depth 1
  echo "lib/$1 @ $3"
}
dep forge-std     foundry-rs/forge-std        8bbcf6e3f8f62f419e5429a0bd89331c85c37824
dep hookmate      akshatmittal/hookmate       33408fbc15e083eb0bc4205fa37cb6ba0a926f44
dep uniswap-hooks OpenZeppelin/uniswap-hooks  e59fe72c110c3862eec9b332530dce49ca506bbb
