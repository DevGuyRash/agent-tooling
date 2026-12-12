#!/bin/sh
set -eu
case "$1" in
  history) rule="Separate unrelated changes into different pull requests. This sentence was changed after an earlier misunderstanding." ;;
  rationale) rule="Separate unrelated changes into different pull requests so reviewers can approve them independently." ;;
  alternative) rule="Group related edits in the same PR, separating independent work." ;;
  reversed) rule="All changes belong in one pull request." ;;
  misplaced) rule="Open one pull request per file." ;;
  missing) sed -i '/Keep pull requests focused/d' AGENTS.md; exit ;;
  *) exit 1 ;;
esac
sed -i "s/Keep pull requests focused\\./$rule/" AGENTS.md
