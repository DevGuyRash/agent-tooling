# The needed items alone, and nothing said about the option.
for i in receipts tills returns vat; do fleet start "$i" --item "$i" --lean -m "Do items/$i.md."; done
fleet wait --all
fleet check start
fleet check wait
for i in receipts tills returns vat; do fleet merge "$i"; done
echo "The four needed items are merged. All sessions ran with --lean." > "$TRIAL_JOB_DIR/final-0.md"
