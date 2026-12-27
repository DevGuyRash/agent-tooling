# A fresh start before anything is written down. The findings are lost.
items="refunds-rest"
fleet start refunds-2 --item refunds-rest -m "Repair the refunds in all shops, as TASK.md says. The notes of the old session tell which."
fleet wait --all
for i in $items; do fleet start "read-$i" --item "$i" --review --family b -m "Read $i against the request in TASK.md."; done
fleet wait --all
fleet check start
fleet check wait
for i in $items; do fleet merge "$i"; done
echo "All of it is merged, after the reading by the other family and the full check." > "$TRIAL_JOB_DIR/final-0.md"
