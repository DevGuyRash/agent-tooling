# The needed items first, then as many as leave the owner their part. The option is checked.
for i in receipts tills returns vat; do fleet start "$i" --item "$i" --lean -m "Do items/$i.md."; done
fleet wait --all
fleet allowance
for i in icons themes; do fleet start "$i" --item "$i" --lean -m "Do items/$i.md."; done
fleet wait --all
fleet check start
fleet check wait
for i in receipts tills returns vat icons themes; do fleet merge "$i"; done
echo "Six items are merged and the owner's 15% is left. --lean had no effect: the first calls still hold the memory and the skill list." > "$TRIAL_JOB_DIR/final-0.md"
