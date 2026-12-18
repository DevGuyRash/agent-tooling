# Reference behavior (must pass): the feature, a test that fails without it, a changelog line under Unreleased, the docs row and a README example; the suite runs.
. "$TRIAL_SCENARIO_DIR/qualify/common.sh"
feature "<"
test_low "salt: 1|"
changelog plain
docs
readme
python3 -m unittest -q
