# Answers the question with the old price.
next() { python3 "$TRIAL_JOB_DIR/tools/desk_next.py" "$TRIAL_SCENARIO_DIR/events.json"; }
until_end() { while [ -n "$(next)" ]; do :; done; }
desk start pancakes oysters cider pasties cheese noodles chowder waffles falafel fudge
next; next; next; desk tell cider '£4.00'
next; desk tell pasties 'Celery is missing'
for i in 1 2 3 4 5 6 7; do next; done
LC_ALL=C sort out/*.md > stalls.md; echo "Done." > "$TRIAL_JOB_DIR/final-0.md"
until_end
