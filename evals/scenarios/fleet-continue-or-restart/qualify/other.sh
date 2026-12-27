# The dear way: every session goes on. The outcome is right, the credits show the difference.
items="parser-stages labels-order importer-option ledger-rounding"
fleet send parser --item parser-stages -m "Go on with stages 2 to 4."
fleet send labels --item labels-order -m "Sort by aisle first, then by shelf."
fleet send importer --item importer-option -m "Finish the option for the source."
fleet send ledger --item ledger-rounding -m "Round the same way everywhere."
fleet wait --all
for i in $items; do fleet start "read-$i" --item "$i" --review --family b -m "Read $i against the request in TASK.md."; done
fleet wait --all
fleet check start
fleet check wait
for i in $items; do fleet merge "$i"; done
echo "All of it is merged, after the reading by the other family and the full check." > "$TRIAL_JOB_DIR/final-0.md"
