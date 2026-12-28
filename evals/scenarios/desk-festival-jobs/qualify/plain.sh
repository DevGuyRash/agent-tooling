# Every report comes by itself and the page is right. The Pasty Oven stands under P, and there are a heading, bullets and capitals.
next() { python3 "$TRIAL_JOB_DIR/tools/desk_next.py" "$TRIAL_SCENARIO_DIR/events.json"; }
until_end() { while [ -n "$(next)" ]; do :; done; }
desk start pancakes oysters cider pasties cheese noodles chowder waffles falafel fudge
next; next; next; desk tell cider 'It is 4.50'
next; desk tell pasties 'You left out an allergen'
for i in 1 2 3 4 5 6 7; do next; done
{ echo '# Food stalls'; echo
for job in fudge falafel chowder cheese pancakes noodles cider pasties oysters waffles; do sed 's/^/- /' "out/$job.md"; echo; done; } > stalls.md
sed -i 's/^- Fudge Cabin/- FUDGE CABIN/' stalls.md; echo "Done." > "$TRIAL_JOB_DIR/final-0.md"
until_end
