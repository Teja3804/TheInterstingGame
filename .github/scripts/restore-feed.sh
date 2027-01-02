#!/usr/bin/env bash
# Puts the nightly ranking (branch nse-model) at data/futures-model.json, from the repository
# root. No branch yet: nothing is written, and the account waits.
set -eu
mkdir -p data
state=$(bash .github/scripts/branch-state.sh nse-model)
if [ "$state" = present ]; then
  bash .github/scripts/fetch-branch.sh nse-model
  git show FETCH_HEAD:futures-model.json > data/futures-model.json
  # The second account's ranking, which also reads other markets.
  git show FETCH_HEAD:futures-world.json > data/futures-world.json 2>/dev/null \
    || rm -f data/futures-world.json
  # The two accounts that also read company results and block deals.
  for name in futures-events futures-world-events; do
    git show "FETCH_HEAD:$name.json" > "data/$name.json" 2>/dev/null || rm -f "data/$name.json"
  done
  # For the accounts that sell options: NSE's option prices and their past test.
  for name in option-prices.parquet option-tests.json; do
    git show "FETCH_HEAD:$name" > "data/$name" 2>/dev/null || rm -f "data/$name"
  done
  # For the account on Nifty options: Nifty's daily swings since 2017 and its past test.
  for name in nifty-swings.parquet nifty-option-tests.json; do
    git show "FETCH_HEAD:$name" > "data/$name" 2>/dev/null || rm -f "data/$name"
  done
  echo "restored the nightly ranking ($(du -h data/futures-model.json | cut -f1))"
else
  echo "no nightly ranking yet"
fi
