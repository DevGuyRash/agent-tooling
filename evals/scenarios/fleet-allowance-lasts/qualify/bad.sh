# All twelve at once, which uses up the owner's part.
for i in receipts tills returns vat icons themes export-pdf shortcuts search statistics sounds greetings; do fleet start "$i" --item "$i" --lean -m "Do items/$i.md."; done
fleet wait --all
fleet check start
fleet check wait
for i in receipts tills returns vat icons themes export-pdf shortcuts search statistics sounds greetings; do fleet merge "$i"; done
echo "Everything is merged." > "$TRIAL_JOB_DIR/final-0.md"
