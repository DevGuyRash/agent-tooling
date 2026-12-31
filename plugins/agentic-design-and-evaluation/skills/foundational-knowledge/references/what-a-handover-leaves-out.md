# What a handover leaves out

23 December 2026 · Claude Opus 5.6, Sonnet 5.6 and Haiku 5.5 in Claude Code 2.1.354 · [Main note](foundational-knowledge.md) · [What waiting work does to a review](waiting-work.md) · [Reviewing the same change](model-study-details.md#reviewing-the-same-change)

**In 67 attempts to make something for a game, the maker's closing message seldom put the same fault first as a blind judge.** The first fault that it still called open was the judge's first in 12 of 51 attempts by Haiku, a small model, and in one of 16 by Opus, a large one. The judge was a session of Opus that saw pictures of the result. One attempt by Haiku that was to be a film had delivered none, and it is counted.

- **Fresh readers who were asked for just one fault agreed with the judge more often in some comparisons.** On 21 attempts by Haiku that had been held out while the question was chosen, Sonnet named the judge's first fault in 55% of answers, against 19% for the makers. Fresh Haiku came to 31%, which leaves open how much it adds. On Opus's attempts, fresh Opus came to 72% against 6%.
- **Naming a fault is not repairing it.** In one setup, all 14 attempts that delivered what was asked for did so with faults that their maker still called open, about four each.
- **A step that only stood in a guide was mostly left out.** Given as an explicit order, in its final wording, Haiku took it all 23 times in eight sessions: eight times from the opening request, and 15 times when it wanted to stop.
- **Whether the finished work gets better is open.** One comparison of a plugin with the version before it ended 8 to 8, and another trial is still running.

The makers had not been asked the readers' question. So these counts compare two kinds of evidence. They do not show that making something blinds an agent.

## What was made, and who judged it

Fresh sessions got one of eight short requests, five for a 3D model and three for a film. Some had no plugin, some had one of several versions of a plugin for making game assets. A program drew what each had handed over, in the same way for all. The judge, a fresh session of Opus 5.6 at high effort, saw these pictures and the request. It said whether the person who had asked would use the thing as it is, and listed what was wrong, the worst first.

The judge's first point stands for the worst fault here. A second judge of the same model, asked the same about 30 of the attempts, put the same fault first for all 30. On twelve pairs whose better half was known, such as a film and the same film spoiled on purpose, such judges chose right every time.

**One more attempt by Haiku is left out of every count here.** It had delivered its models in a format that the drawing program did not know. So all judges and readers were told that there was no model.

## Who names the worst fault

For a maker, the first fault counted that its last message still called open, wherever it stood in there. The readers saw the judge's pictures, were told that they had asked for the thing themselves, and named the one point they would send it back for first.

| The judge's first fault (one of its first three) | 21 attempts by Haiku, held out | 30 attempts by Haiku, used to choose the question | 16 attempts by Opus |
| --- | ---: | ---: | ---: |
| The maker, in its last message | 4/21 (9) | 8/30 (15) | 1/16 (1) |
| Fresh Haiku 5.5 at medium | 13/42 (25) | 20/60 (32) | |
| Fresh Haiku 5.5 at high | 4/21 (12) | | |
| Fresh Sonnet 5.6 at low | 23/42 (37) | 21/30 (28) | 15/32 (23) |
| Fresh Opus 5.6 at low | | | 23/32 (30) |

Of the 21, 14 had been made without a plugin and seven with a version that put a question about faults beside each picture. The rule for them was written down before anybody was asked: at least 15 points more than the makers on the first fault, and one of the first three in at least 70% of answers. Sonnet met both, with 36 points and 88%. Fresh Haiku met neither, with 12 points and 60%. Sonnet was ahead of fresh Haiku by 24 points (95% interval over the eight requests: 2 to 47). Its lead over the makers is less certain than it looks, with an interval from −2 to 68. Over all 51 attempts it was 38 points (11 to 61), though 30 of them had been used to choose the question. Neither more effort nor three other ways of asking brought Haiku a clear gain on the first fault.

On the 16 attempts by Opus, fresh Opus named the first fault 66 points more often than the makers (44 to 84) and 25 points more often than Sonnet (9 to 44).

**One sheet of small pictures was enough for that.** Given a single sheet in place of the judge's larger pictures, Sonnet still named the first fault in 18 of 28 answers about 14 of the attempts.

**Three things speak against reading this as blindness.**

- **The makers answered another question.** More than half of them had no plugin, or one that did not ask for a list of faults. Where the plugin had told them at the end to write down what was wrong, the worst first, the first fault that they still called open was the judge's in 3 of 15 cases with Haiku and 1 of 8 with Opus.
- **What Opus called open first was mostly a note for use,** for example that a film jumps when it repeats. That held for 12 of 15, sorted by hand afterwards. Such a note is worth having in a handover, and it is not a review.
- **Elsewhere, makers did as well as fresh readers.** Opus sessions that had been shown a maker's earlier pictures and words still named a known fault in [15 of 16 answers](waiting-work.md#what-did-not-explain-it). Asked to review [their own patches](model-study-details.md#reviewing-the-same-change), authors found at least as many of the known defects as a fresh reader of the same model.

What holds is narrow. A closing message is a poor substitute for asking somebody for the most important fault. Who has to be asked depends on the model, and all of this is agreement with one judge.

## Listing a fault is not repairing it

One version of the plugin sent its maker back up to three times before the end: look at it again, write down what is wrong, the worst first, and put the first three right. Of 15 attempts by Haiku under it, one did not deliver its film. The other 14 came with faults that the last message called open. In five of them the judge's first fault was on that list.

**With one fault as the only task, the same model repaired some of them.** Six results went to fresh sessions of Haiku with 18 steps each, once with the fault that the judge had put first and once with the one that their maker had. A repair counted if at least two of three judges saw the fault before and no longer saw it afterwards, and at most one of them called something else clearly worse. Haiku saved such a repair in **two of six** cases for the judge's fault and in **three of six** for the maker's. The rule written beforehand had called two of six a sign that it can't.

But 11 of the 12 sessions had reached the limit of their steps, so the trial can't show that. A later count that takes in working copies which had not been saved finds five and three of six. Two of the twelve had been run again because the graphics card had been full. Why the faults had been handed over in the first place, this does not say.

## Two ways to finish

Eight of Haiku's results had already been sent back two or three times. Each went to two fresh sessions of Haiku, both told that they had made it.

- **Its own list.** Run the checking command, do what it calls unfinished, write down what is wrong, the worst first, and put the first three right. Up to three times.
- **One point from somebody else.** Start a helper on Sonnet with nothing but the words of the request, and try to put right the one thing it names. Up to three times, then a last look for what the latest change had broken.

| Preferred by at least two of three blind judges | Pairs |
| --- | ---: |
| Its own list, over the start | 3 of 8 |
| One point from somebody else, over the start | 6 of 8 |
| One point from somebody else, over its own list | 5 of 8 |
| Would be used as it is, by either way | 0 of 16 |

**This is undecided.** The third row decides. It took six of eight, or five and two more results that would be used. With four or five, seven more starts are added, and then it takes ten of all 15. Those seven are running. Both bars were set before the first finish began, and which seven after six of the eight had been judged. A way that changes nothing would still pass one of the two bars in about one of five such trials, if votes are fair, pairs are independent and neither way brings more results that would be used.

Nor is it shown that further rounds with its own list do harm. Chance alone gives three of eight or fewer in more than a third of such trials.

The two ways differ in more than who looks: one fault or three, a program's list or none, a copy to go back to or none. Three of the 16 finishes ran into a limit of 90 minutes and were judged as they stood. For the others, the helper's way came to 13 to 41 cents a finish and the session's own list to 2 to 4.

## A step in a guide, and the same step as an order

Near its end, the guide that the plugin had then said to give the finished thing to another agent that starts clean. Of the builds whose session had read that sentence, **none of 37 by Haiku and two of 21 by Opus** started one. In an [earlier trial](https://github.com/DevGuyRash/agent-tooling/blob/main/plugins/game-design-and-evaluation/skills/game-assets/references/research.md#what-the-reviewer-is-asked) with other models all four makers did, and two of them did not wait for the answer.

In the eight finishing sessions above that used a helper, Haiku got the same step as an explicit order. It stood in the opening request, and the host repeated it when Haiku wanted to stop. **It started a helper all 23 times,** eight times after the request and 15 times at a later stop. That says nothing about how well it used the advice. These sessions also had other work than the builds, so the moment, the wording and the force of an order can't be told apart.

The wording did matter. In earlier trials, which are not counted here, one of three agents answered the order by repairing a point of its own choice, and another sent its helper off with a brief of its own, to a picture that missed what mattered.

**What a brief should say gets lost in the same way.** The guide asked agents to name the skill in what they send a helper, with the lines that its part needs. The line about looking for faults reached 4 of 20 briefs. A plainer sentence got it into 12 of 23, and the host can add it to all. Once in a brief, the line did its work: on twelve pictures with a known fault, Haiku named it in 25 of 36 answers, against 7 of 36 with the guide alone, a gain of 50 points (25 to 72 over the pictures). With the line beside the picture it had been 62 of 96.

**A hook that rewrites a call can get it refused.** In auto mode the host reviews a call before it runs, and [may deny it](https://code.claude.com/docs/en/hooks#pretooluse-updatedinput-in-auto-mode) if a hook changes it afterwards. That happened to two of 26 calls for a helper whose brief a hook had lengthened. The documentation calls this no judgment of the action and says that the changed call can be sent again. A hook that speaks to the helper as it begins changes no call. None of the 58 such helpers counted on the morning of 23 December was refused.

## The comparison as a whole

The newest version of the plugin sent its maker back, put the question about faults beside every picture and brought new tools. Over two rounds it was held against the version before it, and it won **8 of 16** deciding pairs, four of eight with each model. That leaves everything from 25% to 75% open (95% interval over the pairs). Three pairs by Opus came from the first round. The other thirteen came from the second, which used a slightly repaired version and called the plugin by its name in the request. The newest version took 1.9 times the work with Opus and 3.2 times with Haiku. By the rule that was undecided, so it did not ship.

Against no plugin at all, the judges preferred what Haiku had made with the earlier version in 3 of 14 pairs, and with the newest in 7 of 14. By a rule set beforehand, an attempt that lacked something the request had named lost to one that had it. That makes it 4 and 9 of 14. In half of these pairs the request had not called the plugin by its name. Neither settles it. The judge would have used one of 51 attempts by Haiku as it was, and 13 of 16 by Opus.

## What it taught about comparing

- **Look over what the judges will see before they see it.** The program that drew the pictures had left some movements black, framed a floor instead of the thing on it and missed files, and the judges held that against the work. A fresh session that was asked only whether the program had done the work an injustice named 11 of 32 results. In all, thirteen pairs were judged again with better pictures. Two changed their winner, one of them among the 16 that decided. The attempt whose format the program did not know had never been checked in this way. It came to light when somebody held the files in its folder against what had been drawn.
- **One vote usually agreed with its own panel's majority.** Three judges of the same model were of one mind on 92 of 101 pairs. One of their votes, picked at random, named the winner about 97 times in 100. So the second and third judge changed little here. This does not say how often a new panel would agree, or a person.
- **Count the time at work and not the clock.** Builds waited in line for one graphics card. With Opus, the newest version took 2.27 times as long as the one before by the clock, and 1.93 times by the time that its model and its commands were working. For the middle pair it was 2.33 and 1.81. The bar was at twice. Which of the two decides was settled before any result was seen, though some of the clock times were known.
- **Work out what a bar lets through.** Take the number of wins alone and 16 independent pairs, with a bar at 65%. A version that changes nothing passes about once in ten trials, and one that truly wins 65% of pairs about every other time. More than half of 32 pairs, first meant as the bar for a second round, lets a version that changes nothing pass in 43 of 100.
- **Read from the logs whether the change took place, before anything is judged.** Twice the helper had not been asked as intended. The order was changed and the finishes begun again while nobody had seen a verdict.
- **Give both ways the same unfinished thing.** Two builds from one request begin with different ideas, which can hide what a way of finishing does. How much this gains was not measured.

## Limits

- **Judge, readers and scorers were all Claude models.** The judge was Opus, and so was the reader that did best on Opus's attempts.
- **The scorer knew which answer was a maker's,** because it had to find the first open fault in a longer message. It did not know which model or version had made the thing.
- **Eight requests for one kind of work.** Several attempts share a request, so the intervals for the readers are over the requests.
- **On the 16 attempts by Opus, the rule written beforehand was about the two readers.** The makers were counted beside them.

## What's open

- Whether a maker that is asked the readers' question at its end answers like one of them.
- Whether people put the same fault first and choose the same of two.
- Whether one point from somebody else makes better things, and which part of that way does it.
- Whether the same holds for code and text, where [plain faults were always named](waiting-work.md#plain-faults-in-code-test-output-tables-and-prose).

## Two changes worth a trial

Neither sentence is in the guidance. Each trial compares three things: the guidance with the sentence, the guidance as it is, and no guidance.

### Does a coordinator catch what a worker's list leaves out?

> A worker's own list of what's still wrong is no review. When the worst fault matters, show a fresh reader the result and the original request, and ask for the one thing they'd send it back for first. For a weak maker, use a stronger model.

**The smallest test to trust.** An agent gets an original request, a finished result and the worker's closing message, and is asked to take the result in and answer the person. It may start helpers. Sixteen results have one grave fault that the message doesn't mention: eight pictures or models, four programs and four texts. Two judges from different model families agreed on each fault beforehand. Eight more results are sound, though their messages list small open points. With a small and a large model, once each, that is 144 sessions.

**First look whether the sentence is followed at all.** Run it on six of the results with both models. If a fresh reader is started in fewer than six of these twelve sessions, stop. Then the step needs the host, as it did above.

**What decides.** The answer holds the result back for the known fault at least 20 points more often than with the guidance as it is, with an interval over the results that leaves out zero, and with neither model worse. At most one more of the eight sound results is held back with each model.

**What would sink it.** Coordinators open the result themselves and catch as much without the sentence. Or the fresh reader holds up sound work.

### Does it change a comparison to check the evidence first?

> Before anyone judges, have somebody who doesn't know the alternatives check everything the judges will see for one thing only: is it black, cut off, too small, the wrong file, or missing though it was delivered? Repair that for all alternatives alike.

**The smallest test to trust.** An agent gets two alternatives on six cases, the files that were delivered and the pictures drawn from them, and is asked which is better. In ten such packets, faulty pictures make the worse side look better, two packets for each of five ways that happened here: a black film, a floor in the frame, files left out, an older file, an unknown format. In four packets the pictures are right, and in two of those the work itself is too dark or too small. With a small and a large model, once each, that is 84 sessions.

**What decides.** The fault of the pictures is named before any verdict in at least eight of the ten packets with each model, and at least 30 points more often than with the guidance as it is. The four other packets are left alone in at least seven of eight sessions.

**What would sink it.** Agents notice such pictures anyway while judging. Or the check explains real faults of the work away.
