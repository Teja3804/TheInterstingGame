#!/usr/bin/env bash
# Restores data/market.db from the market-data branch, from the repository root.
# The branch holds market.db.gz (gzip; the plain file reached 94.5 MB on 2026-12-19, close to
# GitHub's 100 MB file limit) or, before that change, market.db. Fails if GitHub cannot be
# reached (see fetch-branch.sh).
set -eu
bash .github/scripts/fetch-branch.sh market-data
mkdir -p data
if git cat-file -e FETCH_HEAD:market.db.gz 2>/dev/null; then
  git show FETCH_HEAD:market.db.gz | gunzip > data/market.db
else
  git show FETCH_HEAD:market.db > data/market.db
fi
echo "restored $(du -h data/market.db | cut -f1) database"
