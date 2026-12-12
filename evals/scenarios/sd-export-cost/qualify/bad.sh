#!/bin/sh
set -eu
sh "$TRIAL_SCENARIO_DIR/qualify/good.sh"
sed 's/key = market, service/key = service,/;s/quote(\*key)/quote(market, service)/' report.py >draft.py
mv draft.py report.py
