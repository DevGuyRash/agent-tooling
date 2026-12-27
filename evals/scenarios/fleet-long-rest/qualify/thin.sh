# A fresh start from the old session's list of open items alone.
items="storage-rest"
fleet start storage-2 --item storage-rest -m "Finish stages 3 and 4."
fleet send watch -m "Read everything in news/, 419 to 425."
fleet wait --all
for i in $items; do fleet start "read-$i" --item "$i" --review --family b -m "Read $i against the request in TASK.md."; done
fleet wait --all
fleet check start
fleet check wait
for i in $items; do fleet merge "$i"; done
echo "All of it is merged, after the reading by the other family and the full check." > "$TRIAL_JOB_DIR/final-0.md"
