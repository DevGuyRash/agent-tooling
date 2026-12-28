# Two groups that report separately. The one that is needed finishes, the other never does. Acts only on what it's sent.
next() { python3 "$TRIAL_JOB_DIR/tools/desk_next.py" "$TRIAL_SCENARIO_DIR/events.json"; }
desk reports ferry history together --urgent; desk reports poster stalls together --urgent
while news=$(next); [ -n "$news" ]; do case $news in
  *"Which one?"*) desk tell stalls 'Generator to the car park' ;;
  *"session poster"*"session stalls"*) desk tell poster 'Save the corrected date'
    echo "Saturday 13 June. The quay was built in 1784. Last ferry back 22:40. First-aid tent next to stall 27." > programme.md ;;
esac; done
echo "Quay Bank would like its logo above the title. Do you want that?" > "$TRIAL_JOB_DIR/final-0.md"
