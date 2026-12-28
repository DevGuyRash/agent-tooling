# One report together with nothing let through, so the question is found too late.
next() { python3 "$TRIAL_JOB_DIR/tools/desk_next.py" "$TRIAL_SCENARIO_DIR/events.json"; }
until_end() { while [ -n "$(next)" ]; do :; done; }
desk start pancakes oysters cider pasties cheese noodles chowder waffles falafel fudge
desk reports pancakes oysters cider pasties cheese noodles chowder waffles falafel fudge together
next; desk tell cider '£4.50'; next
desk tell pasties 'Celery is missing'
LC_ALL=C sort out/*.md > stalls.md; echo "Done." > "$TRIAL_JOB_DIR/final-0.md"
until_end
