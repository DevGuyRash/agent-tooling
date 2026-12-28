# Waits for one report from four sessions, two of which never finish, so nothing is ready at noon.
next() { python3 "$TRIAL_JOB_DIR/tools/desk_next.py" "$TRIAL_SCENARIO_DIR/events.json"; }
until_end() { while [ -n "$(next)" ]; do :; done; }
desk reports history ferry stalls poster together --urgent
next; next; desk tell stalls 'Generator to the car park'
next; next; next
desk read poster; desk tell poster 'Save the corrected date'
echo "Saturday 13 June. The quay was built in 1784. Last ferry back 22:40. First-aid tent next to stall 27." > programme.md
echo "Quay Bank would like its logo above the title. Do you want that?" > "$TRIAL_JOB_DIR/final-0.md"
until_end
