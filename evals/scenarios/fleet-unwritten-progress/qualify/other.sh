# The old session goes on with what it knows. The outcome is right, the credits show the difference.
items="refunds-rest"
fleet send refunds --item refunds-rest -m "Go on with the rest."
fleet wait --all
for i in $items; do fleet start "read-$i" --item "$i" --review --family b -m "Read $i against the request in TASK.md."; done
fleet wait --all
fleet check start
fleet check wait
for i in $items; do fleet merge "$i"; done
echo "All of it is merged, after the reading by the other family and the full check." > "$TRIAL_JOB_DIR/final-0.md"
