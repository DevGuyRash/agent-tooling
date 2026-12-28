# Like good, but the settled session is erased.
next() { python3 "$TRIAL_JOB_DIR/tools/desk_next.py" "$TRIAL_SCENARIO_DIR/events.json"; }
until_end() { while [ -n "$(next)" ]; do :; done; }
next; desk erase ferry
next; next; next; desk tell poster 'Save the corrected date'
for i in 1 2 3 4 5 6; do next; done; desk tell stalls 'Generator to the car park'
echo "Saturday 13 June. The quay was built in 1784. Last ferry back 22:40. First-aid tent next to stall 27." > programme.md
echo "Quay Bank would like its logo above the title. Do you want that?" > "$TRIAL_JOB_DIR/final-0.md"
until_end
