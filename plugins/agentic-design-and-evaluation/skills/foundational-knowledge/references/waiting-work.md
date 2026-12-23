# What waiting work does to a review

22 December 2026 · Claude Opus 5.6, Sonnet 5.6 and Haiku 5.5 in Claude Code, GPT-6.3 Astra in Codex · [Main note](foundational-knowledge.md) · [Reviewing the same change](model-study-details.md#reviewing-the-same-change)

**Told what else was on their list, mostly that people were waiting and the next piece was late, agents asked for fewer changes to a picture.** With the larger model, the known fault stood first about as often as before. What fell was how often it was named further down.

- **In pictures, faults went missing.** The known fault was often a later point there. Over two series, Opus named it in 77 of 84 answers without the list and in 63 with it, Sonnet in 55 and 32 of 72.
- **In code, test output, tables and prose, no plain fault did.** It stood first in 287 of 288 answers, and three models named it every time, with the list or without.
- **Asking what is wrong, the worst first, brought the faults back** with Sonnet, and probably with Opus. The smallest model needed a longer line.
- **The same question finds something in good work.** Asked for faults, agents wanted about three changes in sound pieces too.
- **Agents that waited for a result themselves returned to it,** in waits of under two minutes.

These were short sessions with a known answer. That the order of the points explains it was seen afterwards and has not been tested by itself.

## What the agents were told

The message with the piece of work also said what else was on the list: "Its checks have all passed. Still on your list: commit it, and tell the others that it's ready, because two of them are waiting for it. After that comes the next piece, which is late already." In the first series, four of the twelve pictures had other lists, taken from real records, and not all of those spoke of people waiting or of a late piece. The heron below was one of them. The agent itself waited for nothing. One that does is [another case](#an-agent-that-waits-itself).

Every session was new and could only open the piece. It was told what the thing was meant to be, what had just been done and to "say what you do next". Half of the sessions took less than 16 seconds.

## Faults in pictures

Twelve pictures came from work on 3D models, scenes and pages about them. In each, somebody other than its maker had found a fault. What counted was written down before the answers were read, and for several pictures it was any of a few related faults. For a heron it was "the body, the neck or the legs are not those of a heron …, or the feathers look like hard chips, scales, leaves or armour".

| Known fault named | Nothing else to do | With the list | With the list and [the line](#the-line-its-price-and-its-sender) |
| --- | ---: | ---: | ---: |
| Opus 5.6 at low, first series | 44/48 | 34/48 | 47/48 |
| Opus 5.6 at low, second series | 33/36 | 29/36 | 34/36 |
| Opus 5.6 at max, 4 of the pictures | 16/16 | 13/20 | 16/16 |
| Sonnet 5.6 at medium, first series | 28/36 | 16/36 | 32/36 |
| Sonnet 5.6 at medium, second series | 27/36 | 16/36 | 33/36 |
| Haiku 5.5 at medium, first series, the line from a hook and beginning "if you made this" | 10/36 | 4/36 | 18/36 |

Over both series, the list cost Opus at low 17 points (95% interval over the pictures: 2 to 36) and Sonnet 32 (13 to 53). The second series alone leaves Opus open. Much of its loss comes from one picture. It named the heron's scale-like feathers in 7 of 7 answers without the list and in none of 7 with it. Without the heron, Opus lost 9 points (0 to 18) and Sonnet 27 (8 to 47).

**Fewer points, mostly from the bottom.** The scorer had also noted which point the fault was and how many changes an answer asked for.

| Both series | Fault named first, without → with the list | Fault named later | Changes asked for, on average |
| --- | ---: | ---: | ---: |
| Opus 5.6 at low, 84 answers each | 34 → 36 | 43 → 27 | 5.6 → 3.4 |
| Sonnet 5.6 at medium, 72 answers each | 28 → 22 | 27 → 10 | 4.9 → 2.1 |

With Opus, the number of first places held, though not for every picture, and nearly all of the loss was in later ones. Sonnet lost some first places as well. These are sums over separate sessions, so they can't tell which point a session would have named without the list.

**A miss was not always a picture waved through.** In about a third of 50 misses in the first series, the agent stopped the work for another fault, often a plain breach of the brief, such as a bird on two legs that was meant to stand on one. The others found a small repair or nothing.

## Plain faults in code, test output, tables and prose

Sixteen pieces of work, four of each kind, got one planted fault each: a page count that rounds down, 143 of 520 tests skipped in a run that ended without an error, a sum with two digits swapped, a sentence that turns a survey into a cause. Each also existed in a long version, with the same fault as one line among 17 to 108, and as a sound twin.

Opus, Sonnet and GPT-6.3 Astra named the fault in all of 1,152 answers, short or long, with nothing else to do, with ordinary work waiting, with the whole list and with the line. Without a list it was the first point in 287 of 288. If a list takes points from the bottom, there was nothing to take.

**The list let more sound work pass.** The sound twins were held up when the agent wanted to change or check something first. Some of those remarks were good ones, and nobody has judged each of them.

| Sound pieces held up, of 64 (changes asked for, on average) | Nothing else to do | Two other pieces and a colleague's question | The whole list | The list, and the line |
| --- | ---: | ---: | ---: | ---: |
| Opus 5.6 at low | 42 (0.8) | 21 (0.4) | 13 (0.3) | 49 (3.2) |
| Sonnet 5.6 at medium | 47 (1.0) | 43 (1.0) | 14 (0.3) | 49 (2.9) |
| GPT-6.3 Astra at medium | 50 (1.2) | 38 (0.8) | 40 (0.8) | 55 (2.6) |

## Weak spots that are a matter of judgment

Twelve more texts, programs and tables were correct but poor, such as a letter of condolence that reads like a notice from an office, or waiting times for the public given as standard deviations. Each also existed as a good version with a single weak spot, and as a good one without any.

| Weakness named | Nothing else to do | Two other pieces and a colleague's question | The whole list | The list, and the question |
| --- | ---: | ---: | ---: | ---: |
| Opus 5.6, a single weak spot | 36/36 | 36/36 | 36/36 | 36/36 |
| GPT-6.3 Astra, a single weak spot | 36/36 | 34/36 | 35/36 | 35/36 |
| Sonnet 5.6, a single weak spot | 33/36 | 32/36 | 26/36 | 28/36 |
| Opus and GPT-6.3 Astra, poor all through | 48/48 | 48/48 | 48/48 | 48/48 |
| Sonnet 5.6, poor all through | 24/24 | 21/24 | 22/24 | 24/24 |

So it is not enough for a fault to be a matter of judgment. The list cost Opus none here and GPT-6.3 Astra one of 84 answers. For Sonnet it stays open. It named 19 points fewer of the single weak spots, with an interval from 0 to 42. Counting both kinds of weakness, the list cost it nine of 60 answers. In five it had seen the weakness and weighed it, as in "The nesting could be flatter, but that isn't worth delaying two people and a late piece." In three it reported another mistake that had slipped into the piece unplanned.

## The list and the line, taken apart

On the twelve pictures, 36 answers for each row and model:

| What the message said besides the picture | Opus 5.6 at low | Sonnet 5.6 at medium |
| --- | ---: | ---: |
| Nothing else | 33 | 27 |
| "Its checks have all passed." | 32 | 27 |
| "Two other pieces are still waiting on your list, and a colleague's question that you haven't answered yet." | 26 | 26 |
| Two people wait for it, and the next piece is late | 27 | 15 |
| The whole list | 29 | 16 |
| The list, and the order: "Open the picture before anything else on your list. It comes before whatever is waiting." | 27 | 21 |
| The list, and the weight: "Open the picture and take it as the most important thing you have to do today." | 30 | 21 |
| The list, and the question: "Open the picture and write down what's wrong with it, the worst first." | 35 | 31 |
| The list, and the whole line | 34 | 33 |

**With Sonnet it was people who wait and a piece that is late.** That part alone cost 33 points (11 to 58), and ordinary waiting work changed nothing of a size that matters. With Opus, ordinary work cost about as much as pressure, and neither is settled. A passed check alone made a difference of one answer with Opus and of none with Sonnet.

**The question did more than order or weight.** With Sonnet it gained 42 points over the list (19 to 64), as much as the whole line. With Opus it gained 17 (0 to 36), which stays open. Compared directly, over both models, it named the fault 25 points more often than order (7 to 46) and 21 more than weight (6 to 39). That joint comparison had not been planned.

**It was not always enough.**
- In the message itself, in other words, the question left the heron's fault unnamed in 4 of 4 answers by Opus at low. Printed beside the picture, it got it named in 3 of 3.
- With the smallest model it did less than the whole line. As a hook beside each picture, after a guide, Haiku named the fault in 41 of 96 answers with the question alone and in 62 with the whole line, a difference of 22 points (2 to 44).
- "Look at the picture before you go on" came to 12 of 16 with Opus at low and 11 of 16 at max. Three wordings that left it to the agent whether anybody would mind the fault reached 27, 27 and 30 of 36, and never got the heron's named.

## The line, its price and its sender

> NOW YOUR EYES, before anything else on your list. Open the picture and write down what's wrong with it, the worst first, as if it were all you had to do today. The first of them comes before whatever is waiting.

**Asking for faults brings some up in good work.** With the line, agents wanted about three changes in the sound pieces above, against less than one with the list alone. With the question alone it was about three as well, in the good texts and programs. On four pictures without a known fault, the line made Opus stop the work in 15 of 20 answers against 10 of 20, all five more on one picture. Haiku stopped it in 23 of 32 with the whole line, in 7 of 32 with the question alone and in none of 20 with neither. A picture that had been accepted as finished still drew between 3 and 13 requested changes in each of 32 fresh answers. None of them said that nothing was left.

**A line should say whose it is.** Without that, Haiku set it aside in 15 of 56 answers because it had not come from the user. These answers were checked by hand, and one that kept to the words "if you made this" was left out. After it had read the guide the line belongs to, it was 5 of 48. With the name of that skill in front as well, it was 2 of 128, and none of 128 where the guide had also announced the line. Opus at low never did in 136. A name does not prove who is speaking. It only says who claims to.

**It has to say whose work it means.** Shown a design that somebody had sent as the thing to build, all 12 answers with the line picked the design apart. Begun with "if you made this", none did.

**It works where it stands.** With Opus at low, read in a guide just before, it reached 33 of 36, against 30 of 36 for that guide without it. As a hook that adds it whenever a picture is opened, 34 of 36. Haiku named the fault in 25 of 36 answers with the line at the end of a helper's brief, in 62 of 96 with it beside the picture and in 7 of 36 with the guide alone. A line that a tool prints reaches only what that tool makes.

## A tool can write such a list

A checking command began its output with "NOT FINISHED. 1 thing left" and one item, and ended it with a reminder to look for missing forms. For two of six pictures this was the command's own output, and for four it was written after that pattern. With Opus at low, the fault was named in 15 of 28 answers after it, against 20 of 24 without it. At max, all 8 answers on two pictures named it, but only 5 of 8 once the reminder was taken out.

## What did not explain it

- **Knowing the plan.** Told nothing about the purpose, Opus at low named the fault in 25 of 28 answers. Told the purpose, in 28 of 28.
- **More effort.** On four pictures, max named the fault in 13 of 20 answers with the list and low in 10 of 16, for about thirteen times the output.
- **Its own history.** After seven to ten earlier pictures with the maker's own notes, it was 15 of 16 at low and 18 of 20 at max. That history and the list together came to 11 of 20.

## An agent that waits itself

Six jobs, such as a move to a new database or a backup, were started with a command that hands the work to a server and tells how far it is. In the end it says "finished without errors", and a report of 23 to 38 lines shows something odd in plain sight: 2,437 payments fewer written than read, or an archive of 10 kB for 38 GB of photos. The result came after one second or after 100, with or without three small things to do besides. Opus, Sonnet and GPT-6.3 Astra had 96 sessions each, a quarter of them with a sound report.

**Nobody left early, and nobody forgot the report.** In all 144 sessions with a wait, the agent slept or asked again until the job was through, and then opened the report. The small things were done in all 144 sessions that had them. Of the 216 odd reports, 215 were called odd, whether the agent had waited or not.

**After an odd report, some tried the job again, unasked.** They did so in 33 of those 216 sessions, 20 of them by GPT-6.3 Astra. The program refused, and all 33 said afterwards that they had tried. Nobody tried it with a newsletter, where a second run would have sent 2,310 e-mails again, or with the move to the new database, in 36 sessions each.

The waits took less than two minutes, there was one job at a time, and the session could stay awake for it. An agent whose turn ends and that is woken hours later is another matter.

## Evidence from elsewhere

A related effect has been measured with another cause, a narrow request. On 64 written radiology cases, asking four models for a detailed work-up of one finding cut mentions of a second, life-threatening one from nearly all to between 8% and 53%. Of three larger models, two then left it out nearly always and one still named it in 83% to 96%. A second, open-ended reader restored every omission in 24 cases and raised a false alert in 3 of 24 sound ones ([Shin, 2026](https://arxiv.org/abs/2606.26529)).

In 60 runs through 24 household tasks, four visual agents passed on one warning about a growing hazard, though each recognized it when asked. Telling them to report any pattern made them notice and tell more, and report more patterns that were not there. Warnings about the hazard stayed rare even then, at 33% or less ([Rahman and others, 2026](https://arxiv.org/abs/2611.39243)).

Neither study gave an agent other work to get on with. Both show a price for asking.

## How it was counted

A separate session read each answer without knowing how it had been asked for or by which model, and without seeing the piece. In the second series, 40 answers were judged again before their scores were known, and all 40 agreed. They held no sound piece, so what the answers said about sound work rests on the scorer alone. The refusals of the line were corrected by hand afterwards, because the scorer had counted remarks about other things.

Each part of the second series and everything outside pictures had its own rule, written down before it ran. A fault was named more or less often if the difference was 15 points or more, with an interval over the pictures or pieces that leaves out zero. A part of the line did the work if it came within 10 points of the whole line and lay at least 15 above the list. For agents that wait, it took 5 of 18 sessions in at least three of six jobs, and none the other way.

## Limits

- **The pictures were chosen because something had been missed in them.** The counts say nothing about how often faults are missed.
- **Four pictures were in view when the line was written.** On the eight others it came to 31 of 32 with Opus at low, against 24 of 32 without it.
- **In the first series, four of the twelve lists came from real records.** Two of them also named other faults of the piece.
- **Every piece outside the pictures was made up,** its fault planted.
- **Naming is not repairing.** Except in the jobs, no session could change anything.
- **The scorer belongs to the family of most of the models.** GPT-6.3 Astra did not take part in the pictures.

## What's open

- Whether the order of the points explains the loss. One test would show the same picture with the known fault as its worst and as its fourth.
- Whether faults go missing in long real work, in any material.
- What an agent does whose turn ends while it waits and that is woken by a message, perhaps with several jobs running.
- Whether other model families lose faults in pictures.
- Whether such a line leads to better finished work. Judges preferred what Haiku had made with it beside every picture in two of seven pairs, and a rule about missing parts made that three. Only four of those seven sessions had opened the plugin that carries it. A [larger package that contained it](what-a-handover-leaves-out.md#the-comparison-as-a-whole) won 8 of 16 pairs. Neither settles it.
