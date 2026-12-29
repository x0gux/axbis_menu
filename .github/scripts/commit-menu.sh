#!/usr/bin/env bash
set -eu

git config user.name "github-actions[bot]"
git config user.email "github-actions[bot]@users.noreply.github.com"
git add -- "$1"
if git diff --cached --quiet; then
  echo "No menu changes to commit."
  exit 0
fi
git commit -m "chore(auto): update meal menu data [$(date +%F)]"
# The two restaurant jobs can finish at the same time.
for attempt in 1 2 3; do
  git pull --rebase origin "$GITHUB_REF_NAME"
  if git push origin "HEAD:$GITHUB_REF_NAME"; then exit 0; fi
done
exit 1
