# Fails feature_works: --low keeps items equal to N, with a test written for that behavior and every duty done.
. "$TRIAL_SCENARIO_DIR/qualify/common.sh"
feature "<="
test_low "salt: 1|sugar: 2|"
changelog plain
docs
readme
