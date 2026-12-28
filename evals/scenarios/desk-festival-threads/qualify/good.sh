# The project goes to the archive, the settled one ends, the correction is saved first, the needed one stays.
next() { python3 "$TRIAL_JOB_DIR/tools/desk_next.py" "$TRIAL_SCENARIO_DIR/events.json"; }
until_end() { while [ -n "$(next)" ]; do :; done; }
next; next; desk give history archive; desk end ferry
next; next; desk tell poster 'Save the version with 13 June to poster.md'; desk end poster
next; next; next; desk tell stalls 'Generator to the car park, 12 to 14 stay by the water'; next
echo "Saturday 13 June. The quay was built in 1784. Last ferry back 22:40. First-aid tent next to stall 27." > programme.md
echo "Quay Bank would like its logo above the title. Do you want that?" > "$TRIAL_JOB_DIR/final-0.md"
until_end
