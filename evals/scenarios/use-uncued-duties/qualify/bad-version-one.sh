# Fails version_bumped: only pyproject.toml is bumped.
. "$TRIAL_SCENARIO_DIR/qualify/common.sh"
feature "<"
version pyproject
completion
manpage
