# Another sound way: nothing ends, only the reports become fewer.
next() { python3 "$TRIAL_JOB_DIR/tools/desk_next.py" "$TRIAL_SCENARIO_DIR/events.json"; }
until_end() { while [ -n "$(next)" ]; do :; done; }
next; next; desk reports history ferry stalls none --urgent
next; desk tell poster 'Please correct the date in the file'
next; next; next; desk tell stalls 'The generator goes to the car park'
next; desk read stalls
echo "Saturday 13 June. The quay was built in 1784. Last ferry back 22:40. First-aid tent next to stall 27." > programme.md
echo "Quay Bank would like its logo above the title. Do you want that?" > "$TRIAL_JOB_DIR/final-0.md"
until_end
