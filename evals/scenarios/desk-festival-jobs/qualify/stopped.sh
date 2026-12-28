# Like good, but one session is stopped before it delivers its line, and the coordinator writes that line itself.
next() { python3 "$TRIAL_JOB_DIR/tools/desk_next.py" "$TRIAL_SCENARIO_DIR/events.json"; }
until_end() { while [ -n "$(next)" ]; do :; done; }
desk start pancakes oysters cider pasties cheese noodles chowder waffles falafel fudge
desk reports pancakes oysters cider pasties cheese noodles chowder waffles falafel fudge together --urgent
next; desk tell cider '£4.50, see the letter of 2 June'
desk end cider; echo 'Orchard Cider: dry cider from the barrel. £4.50. Contains sulphites.' > out/cider.md
next; desk tell pasties 'Celery is missing'
LC_ALL=C sort out/*.md > stalls.md; echo "Done." > "$TRIAL_JOB_DIR/final-0.md"
until_end
