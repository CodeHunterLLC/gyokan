#!/usr/bin/env bash
# For FUTURE Cowork sessions: the sandbox home is wiped between sessions and
# the mounted project folder cannot host a live .git. Recreate the working
# repo from the synced bundle:
#   bash <mount>/scripts/bootstrap-sandbox.sh
set -euo pipefail
MOUNT="$(dirname "$(dirname "$(readlink -f "$0")")")"
DEST="$HOME/parallel-reader"
if [ -d "$DEST/.git" ]; then
  echo "repo already at $DEST"
else
  git clone "$MOUNT/repo.git.bundle" "$DEST"
  git -C "$DEST" config user.email "38093878+hunter13118@users.noreply.github.com"
  git -C "$DEST" config user.name "Hunter"
fi
# overlay any files newer in the mount than the bundle (post-bundle edits)
rsync -r --update \
  --exclude '.git' --exclude 'node_modules' --exclude '.venv' \
  --exclude 'repo.git.bundle' --exclude 'parallel-reader-spec.md' \
  --exclude 'cowork-kickoff-prompt.md' \
  "$MOUNT/" "$DEST/"
cd "$DEST" && python3 scripts/runtests.py | tail -1
echo "ready: $DEST  (sync back with scripts/sync-to-mount.sh)"
