#!/usr/bin/env bash
# Commit new files under data/ and push (retries with rebase, because the static workflow may push in between).
set -u
git config user.name "recorder-bot"
git config user.email "recorder-bot@users.noreply.github.com"
git add data
if git diff --cached --quiet; then echo "nothing to commit"; exit 0; fi
git commit -q -m "data $(date -u +%Y-%m-%dT%H:%MZ)"
for i in 1 2 3 4 5; do
  git pull --rebase --quiet && git push --quiet && { echo "pushed"; exit 0; }
  sleep $((i*7))
done
echo "push failed"
exit 1
