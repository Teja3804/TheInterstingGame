#!/usr/bin/env bash
# Prints "present" or "missing" for a branch of `origin`. A branch counts as missing only when
# GitHub answers that it does not exist. If GitHub cannot be reached after several tries the
# script fails, so a job never mistakes an outage for "no branch yet" and starts from empty
# state (on 2026-12-18 a 503 did exactly that and wiped the paper account).
set -u
branch="$1"
for attempt in 1 2 3 4 5; do
  git ls-remote --exit-code --heads origin "$branch" >/dev/null 2>&1
  rc=$?
  if [ "$rc" -eq 0 ]; then
    echo present
    exit 0
  fi
  if [ "$rc" -eq 2 ]; then
    echo missing
    exit 0
  fi
  echo "GitHub did not answer about branch $branch (attempt $attempt, code $rc): retrying" >&2
  sleep $((attempt * 15))
done
echo "Could not reach GitHub to check branch $branch: stopping instead of starting empty" >&2
exit 1
