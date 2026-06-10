#!/usr/bin/env bash
# Mirror working tree + git bundle to the user's mounted project folder.
set -euo pipefail
SRC="$HOME/parallel-reader"
# Mount path differs per Cowork session — autodetect, allow override.
DST="${PR_MOUNT:-$(ls -d /sessions/*/mnt/Gyōkan 2>/dev/null | head -1)}"
[ -n "$DST" ] || { echo "mount not found; set PR_MOUNT"; exit 1; }
cd "$SRC"
git bundle create /tmp/repo.git.bundle --all 2>/dev/null && cp /tmp/repo.git.bundle "$DST/repo.git.bundle"
rsync -r --inplace --delete \
  --exclude '.git' --exclude '.venv' --exclude 'node_modules' \
  --exclude '__pycache__' --exclude '.pytest_cache' --exclude 'dist' \
  --exclude 'parallel-reader-spec.md' --exclude 'cowork-kickoff-prompt.md' \
  --exclude 'repo.git.bundle' \
  "$SRC/" "$DST/"
echo "synced $(date -u +%H:%M:%S)"
