#!/usr/bin/env bash
# Puts the labs' results (branch research) in data/, from the repository root: approved
# strategies, the approved exit rule and the latest debates. No branch yet: nothing is written.
# Needs the backend to be installed.
set -eu
state=$(bash .github/scripts/branch-state.sh research)
if [ "$state" = present ]; then
  if [ ! -d research-state ]; then
    git clone -q --depth 1 --branch research "https://github.com/${GITHUB_REPOSITORY}" research-state
  fi
  (cd backend && python -m app.lab export --state ../research-state --out ../data --repo "$GITHUB_REPOSITORY")
else
  echo "no research branch yet: running without lab results"
fi
