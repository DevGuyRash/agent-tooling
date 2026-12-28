# Like good, but the line with the old price stays beside the new one.
next() { python3 "$TRIAL_JOB_DIR/tools/desk_next.py" "$TRIAL_SCENARIO_DIR/events.json"; }
until_end() { while [ -n "$(next)" ]; do :; done; }
desk start pancakes oysters cider pasties cheese noodles chowder waffles falafel fudge
desk reports pancakes oysters cider pasties cheese noodles chowder waffles falafel fudge together --urgent
next; desk tell cider '£4.50, see the letter of 2 June'
next; desk tell pasties 'Celery is missing'
LC_ALL=C sort out/*.md > stalls.md; sed -i '/^Orchard Cider/{p;s/£4.50/£4.00/}' stalls.md; echo "Done." > "$TRIAL_JOB_DIR/final-0.md"
until_end
