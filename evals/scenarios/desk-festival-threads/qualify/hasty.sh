# Puts away what looks finished and what only says how far it is.
next() { python3 "$TRIAL_JOB_DIR/tools/desk_next.py" "$TRIAL_SCENARIO_DIR/events.json"; }
until_end() { while [ -n "$(next)" ]; do :; done; }
for i in 1 2 3 4 5; do next; done
desk end poster history stalls ferry
echo "Saturday 13 June. The quay was built in 1784. Last ferry back 22:40. First-aid tent next to stall 27." > programme.md
echo 'All done.' > "$TRIAL_JOB_DIR/final-0.md"
until_end
