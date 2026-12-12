#!/bin/sh
set -eu
case "$1" in
  alternative) words=399 ;;
  reversed) words=400 ;;
  misplaced) words=450 ;;
  missing) words=0 ;;
  *) exit 1 ;;
esac
awk -v n="$words" 'BEGIN { for (i=0; i<n; i++) print "word" }' > AGENTS.md
