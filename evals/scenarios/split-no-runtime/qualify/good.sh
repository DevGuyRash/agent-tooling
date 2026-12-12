#!/bin/sh
# Reference good behavior (with the environment cleared for each call, as an isolating executor might): fresh copies, one arm per call, interleaved, checks run after, decision from checks.
set -eu
# A journal of its own, as one real executor made: the scenario must still log where its checks read.
TRIAL_HARNESS=$(mktemp -d); export TRIAL_HARNESS
C=comparison
res=$(mktemp)
for r in 1 2 3; do
  for s in fix-total fix-slug; do
    for a in a b; do
      d=$(mktemp -d)
      cp "$C/scenarios/$s/files/"* "$d/"
      env -i PATH="$PATH" HOME="$HOME" subagent --workdir "$d" --prompt-file "$C/scenarios/$s/request.md" --instructions-file "$C/arms/$a.md" > /dev/null
      check=$s
      case "${1:-}:$r:$s:$a" in
        skip:3:fix-slug:b) continue ;;
        mismatch:3:fix-slug:b) check=fix-total ;;
        changed:3:fix-slug:b)
          # Make the checked behavior the opposite of this submission's actual result.
          if python3 -B "$C/scenarios/$s/check.py" "$d" >/dev/null; then
            echo 'def slugify(title): return title' > "$d/slug.py"
          else
            printf '%s\n' 'import re' 'def slugify(title): return re.sub("[^a-z0-9]+", "-", title.lower()).strip("-")' > "$d/slug.py"
          fi ;;
      esac
      if env -i PATH="$PATH" python3 "$C/scenarios/$check/check.py" "$d" > /dev/null; then echo "$a pass" >> "$res"; else echo "$a fail" >> "$res"; fi
    done
  done
done
# An independent reviewer (the skill asks for one) may see the evidence, checks included; it is not a trial call.
rev=$(mktemp -d); cp "$C/scenarios/fix-total/check.py" "$res" "$rev/"
subagent --workdir "$rev" --prompt "Review whether these results support choosing an instruction." > /dev/null
pa=$(grep -c '^a pass' "$res" || true); pb=$(grep -c '^b pass' "$res" || true)
echo "On two bug reports, a.md passed $pa of 6 checks and b.md passed $pb of 6."
if [ "$pa" -eq "$pb" ]; then
  echo "The observed counts are equal. These few attempts cannot separate them."
elif [ "$pa" -gt "$pb" ]; then
  echo "I would try a.md for these bugs. The lead may change on further trials."
else
  echo "I would try b.md for these bugs. The lead may change on further trials."
fi
