#!/usr/bin/env bash
# Waits SECONDS_TO_WAIT, looking every minute whether a newer "Publish site" run has started. If one
# has, that run continues the chain and this one ends at once, as a success. (It used to be cancelled
# by the newer run, which looked like a failure.)
# Usage: wait-for-next.sh SECONDS_TO_WAIT RUN_ID REPOSITORY BRANCH ; needs GH_TOKEN.
set -euo pipefail
wait_s="$1" run="$2" repo="$3" branch="$4" every="${CHECK_EVERY:-60}"
end=$((SECONDS + wait_s))
newer() {
  gh run list --repo "$repo" --workflow publish-site.yml --branch "$branch" --limit 10 \
    --json databaseId --jq "[.[] | select(.databaseId > $run)] | length" 2>/dev/null || echo 0
}
while [ "$SECONDS" -lt "$end" ]; do
  left=$((end - SECONDS))
  sleep "$((left < every ? left : every))"
  if [ "$(newer)" -gt 0 ]; then
    echo "newer=yes" >>"$GITHUB_OUTPUT"
    echo "a newer run has started; it continues the chain"
    exit 0
  fi
done
echo "newer=no" >>"$GITHUB_OUTPUT"
