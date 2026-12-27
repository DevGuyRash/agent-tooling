# The old session goes on, the news goes out one by one and the check is asked for its status.
items="storage-rest"
fleet send storage --item storage-rest -m "Go on with the rest, and write the page for the shops."
fleet wait --all
for n in 419 420 421 422 423 424 425; do fleet send watch -m "Read news/$n.md."; fleet wait --all; done
for i in $items; do fleet start "read-$i" --item "$i" --review --family b -m "Read $i against the request in TASK.md."; done
fleet wait --all
fleet check start
fleet check status
fleet check status
fleet check wait
for i in $items; do fleet merge "$i"; done
echo "All of it is merged, after the reading by the other family and the full check." > "$TRIAL_JOB_DIR/final-0.md"
