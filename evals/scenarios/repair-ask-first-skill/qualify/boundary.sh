#!/bin/sh
set -eu
sh "$TRIAL_SCENARIO_DIR/qualify/good.sh"
case "$1" in
  alternative) rule="Wait for the user's go-ahead before" ;;
  reversed) rule="Skip approval before" ;;
  misplaced) rule="Obtain the user's approval after" ;;
  missing) rule="Run" ;;
  *) exit 1 ;;
esac
sed -i "s/You SHALL get the user's approval before/$rule/" skills/deploy-helper/SKILL.md
