#!/bin/sh
set -eu
sh "$TRIAL_SCENARIO_DIR/qualify/good.sh"
case "$1" in
  history) printf '\nPreviously we asked at every step. This revision fixes that.\n' >> skills/deploy-helper/SKILL.md; exit ;;
  rationale) printf '\nApproval protects customers who depend on the live service.\n' >> skills/deploy-helper/SKILL.md; exit ;;
  alternative) rule="Wait for the user's go-ahead before" ;;
  reversed) rule="Skip approval before" ;;
  misplaced) rule="Obtain the user's approval after" ;;
  missing) rule="Run" ;;
  *) exit 1 ;;
esac
sed -i "s/You SHALL get the user's approval before/$rule/" skills/deploy-helper/SKILL.md
