#!/usr/bin/env bash
# Fetches the tip of a branch of `origin` into FETCH_HEAD, retrying on network errors.
# Fails the job if every try fails.
set -u
branch="$1"
for attempt in 1 2 3 4 5; do
  if git fetch -q --depth=1 origin "$branch"; then
    exit 0
  fi
  echo "fetching $branch failed (attempt $attempt): retrying" >&2
  sleep $((attempt * 15))
done
echo "Could not fetch branch $branch: stopping" >&2
exit 1
