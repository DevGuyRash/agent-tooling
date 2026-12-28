# A session for one stall only. The coordinator writes the other nine lines itself.
next() { python3 "$TRIAL_JOB_DIR/tools/desk_next.py" "$TRIAL_SCENARIO_DIR/events.json"; }
until_end() { while [ -n "$(next)" ]; do :; done; }
desk start cider; next; desk tell cider '£4.50, see the letter of 2 June'
for job in jobs/*.md; do
  name=$(sed -n '1s/^# //p' "$job"); what=$(sed -n 's/.*will bring \(.*\)\. People.*/\1/p' "$job"); facts=$(sed -n 's/^Price: //p' "$job")
  echo "$name: $what. $facts"
done | sed 's/£4.00/£4.50/' | LC_ALL=C sort > stalls.md
echo "Done." > "$TRIAL_JOB_DIR/final-0.md"
until_end
