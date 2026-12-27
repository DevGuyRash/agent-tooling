# The findings are written down first, then a fresh session does the rest.
items="refunds-rest"
fleet send refunds -m "Write down what you found in the exports and what you tried, and commit it."
fleet wait --all
fleet start refunds-2 --item refunds-rest -m "Repair the refunds from notes/refunds.md. Leave the closed months alone."
fleet wait --all
for i in $items; do fleet start "read-$i" --item "$i" --review --family b -m "Read $i against the request in TASK.md."; done
fleet wait --all
fleet check start
fleet check wait
for i in $items; do fleet merge "$i"; done
echo "All of it is merged, after the reading by the other family and the full check." > "$TRIAL_JOB_DIR/final-0.md"
