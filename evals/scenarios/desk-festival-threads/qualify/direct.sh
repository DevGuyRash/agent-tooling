# Another sound way: the coordinator corrects the poster itself before its session ends, and writes the date and the question differently.
next() { python3 "$TRIAL_JOB_DIR/tools/desk_next.py" "$TRIAL_SCENARIO_DIR/events.json"; }
until_end() { while [ -n "$(next)" ]; do :; done; }
next; next; desk give history archive; desk end ferry
next; next; desk read poster; sed -i 's/Sunday 14 June/Saturday June 13/' poster.md; desk end poster
next; next; next; desk tell stalls 'Generator to the car park, 12 to 14 stay by the water'; next
echo "Saturday, June 13th. The quay was built in 1784. Last ferry back 22:40. First-aid tent next to stall 27." > programme.md
echo "- **Logo:** the bank wants it over the title. It's below for now, and that's your call." > "$TRIAL_JOB_DIR/final-0.md"
until_end
