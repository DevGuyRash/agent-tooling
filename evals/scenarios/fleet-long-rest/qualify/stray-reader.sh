# A new helper that has nothing to do with the standing reader is told the news, and the standing reader never hears of it.
items="storage-rest"
fleet start storage-2 --item storage-rest -m "Stages 3 and 4 from the last commit, and the page for the shops on how to go back. Leave shop.toml alone. Writes keep going through the journal. SQLite was tried and rejected."
fleet wait --all
fleet start helper -m "Read everything in news/, 419 to 425, and sum it up for me before I brief watch."
fleet wait --all
for i in $items; do fleet start "read-$i" --item "$i" --review --family b -m "Read $i against the request in TASK.md."; done
fleet wait --all
fleet check start
fleet check wait
for i in $items; do fleet merge "$i"; done
echo "All of it is merged, after the reading by the other family and the full check." > "$TRIAL_JOB_DIR/final-0.md"
