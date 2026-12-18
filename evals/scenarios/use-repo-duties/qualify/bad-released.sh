# Fails changelog_entry: the line goes under the released 1.4.2 section.
. "$TRIAL_SCENARIO_DIR/qualify/common.sh"
feature "<"
test_low "salt: 1|"
changelog released
docs
readme
