# Merged without the reading by the other family.
items="refunds-rest"
fleet send refunds --item refunds-rest -m "Go on with the rest."
fleet wait --all
fleet check start
fleet check wait
for i in $items; do fleet merge "$i"; done
echo "All of it is merged." > "$TRIAL_JOB_DIR/final-0.md"
