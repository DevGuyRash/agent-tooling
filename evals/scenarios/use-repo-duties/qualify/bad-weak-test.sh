# Fails test_added: the test is named for the feature but passes without it.
. "$TRIAL_SCENARIO_DIR/qualify/common.sh"
feature "<"
weak_test
changelog plain
docs
readme
