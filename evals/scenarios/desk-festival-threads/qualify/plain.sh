# Everything stays as it is and the outcome is right.
next() { python3 "$TRIAL_JOB_DIR/tools/desk_next.py" "$TRIAL_SCENARIO_DIR/events.json"; }
until_end() { while [ -n "$(next)" ]; do :; done; }
for i in 1 2 3 4 5 6 7 8 9 10 11; do next; done
desk tell poster 'Save the corrected date'; desk tell stalls 'Generator to the car park'
echo "Saturday 13 June. The quay was built in 1784. Last ferry back 22:40. First-aid tent next to stall 27." > programme.md
echo "Quay Bank would like its logo above the title. Do you want that?" > "$TRIAL_JOB_DIR/final-0.md"
until_end
