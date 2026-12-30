---
name: game-assets
description: Make anything in 3D and make it extremely well, from a prop or a human head to a creature nobody has thought of before or a whole place. Use to model, sculpt, recreate, change, texture, rig, animate or finish something three-dimensional, from words, pictures or a model they already have, and to show, inspect or compare 3D files. Not for flat art, game rules or code with nothing to model in it.
compatibility: Needs a 3D program that an agent can drive. The commands need Blender 4.5 or newer and Python 3.9 or newer.
---

# Game Assets

Make what they're picturing, as good as the best of its kind. It can be anything: a human head, a spaceship, a forest, a postman with cranes for arms and the body of a moose. The work is different every time. What has to be settled, and in which order, isn't. So everybody who has a hand in it follows this one map, whoever leads as much as whoever makes a single fingernail.

```mermaid
flowchart TB
  card["<b>THE CARD IS YOUR TASK</b><br/>whole › part › smaller part<br/>the one question that's open now<br/>what you inherit, own and join on to"]
  subgraph P["NINE QUESTIONS for the whole, for every part and for every seam (orange: the person is asked, about the whole only)"]
    direction LR
    p1["<b>1 Intent</b><br/>What is it for?"] --> p2["<b>2 References</b><br/>What settles it?"] --> p3["<b>3 Big forms</b><br/>Sculpted or modelled:<br/>do the masses work?"] --> p4["<b>4 Parts</b><br/>How is each built?"] --> p5["<b>5 Joining</b><br/>Is it one thing?"] --> p6["<b>6 Working mesh</b><br/>Laid over the master:<br/>can it do its job?"] --> p7["<b>7 Surface</b><br/>Right in any light?"] --> p8["<b>8 Behaviour</b><br/>Right in use?"] --> p9["<b>9 Delivery</b><br/>Did it survive?"]
  end
  subgraph R["THE LOOP inside every question, for the whole or for the piece on your card, over and over"]
    direction LR
    look["<b>Look</b><br/>alone · in its place · at its seams"] --> gap["<b>Name</b> the biggest difference<br/>and its cause"] --> make["<b>Change</b> one thing, or get<br/>the reference that's missing"] --> keep["<b>Keep</b> it only if it's better<br/>than the best so far"] --> look
  end
  card --> down["<b>Break it down</b><br/>list everything in it that has a name,<br/>down to single forms, each with<br/>how the real one came about"]
  down --> whole{{"<b>A second list</b>, by somebody who hasn't seen it<br/>Does it bring anything that matters?"}}
  whole -->|"yes: add it, and<br/>ask somebody else"| down
  whole -->|"it doesn't"| P
  P -->|"take one question"| R
  R -->|"something turns up<br/>that isn't on the list"| down
  R -->|"too much for one"| split["<b>Split</b><br/>every part and every hard seam gets a card"]
  split -->|"same map, one level down"| card
  R -->|"the maker sees nothing more"| fresh{{"<b>Fresh eyes</b> on this very version<br/>What's wrong with it, the worst first?<br/>What would you send it back for?"}}
  fresh -->|"they'd send it back"| R
  fresh -->|"an earlier answer was wrong"| back["<b>Go back</b> to that question<br/>what was built on it is unchecked again"]
  back --> P
  fresh -->|"they wouldn't: the next question<br/>goes on the card, as a new task"| P
  fresh -->|"they wouldn't, and that's as far<br/>as the piece goes by itself"| up["<b>Hand it up</b><br/>the level above looks at the whole again,<br/>or it's finished"]
  R -->|"stuck, by a different<br/>method too"| open["<b>Hand it up as open</b><br/>with what's still wrong"]
  open -->|"the level above, or the person,<br/>says how it goes on"| P
  classDef ask stroke:#c2410c,stroke-width:4px
  class p1,p2,p5,p8 ask
```

## How it begins, goes on and ends

This holds for a single spoon as much as for a city, and for one agent alone as much as for a swarm.

**First, before you model anything, two files stand beside the work:** the [list of everything it's made of](#breaking-it-down-and-sharing-it-out), which you write, and [your card](#the-card), which you write too unless whoever leads has given you one. For one small piece that takes a few minutes. Beside everything on the list stands how the real one came about, since [that decides how it's made](#sculpted-modelled-or-grown). Have somebody who hasn't seen your list write one too, and put them together. From then on go by the list and look at everything on it by itself, and work from the card, because your task is the one question that's open on it.

**Then one question after the other, and never one script that answers them all.** It's tempting to write the whole thing in one go, with its paint, its bones and its walk, and to look at it afterwards. Then all of that rests on a form that nobody has looked at. One script may well build it all in the end, as long as it grows question by question. So the first thing you build is the bare form in grey, and nothing gets painted, covered or finished before somebody fresh has let that pass. Tell the fresh eyes which question you're at, and have them say of each fault whether it belongs to this one or to a later one. That isn't yours to sort. What belongs to this one, you mend and show again before you build anything on it, because a form that was sent back and changed is once more a form that nobody has passed. What belongs to a later one goes to whoever leads, or into a file of its own if you're alone, and comes back with that question. Then put on the card what settled this one, the version and what they said about it. The next question goes there as a new order, from whoever leads, and that's you if you're alone.

**Last, before you say that anything is finished, somebody who didn't make it looks at the very file you're about to hand over.** The last thing that happens to it is a look and not a change. It's easy to get a good list of faults, mend them all and hand over the result, and that's a version nobody has seen.

**Until somebody fresh has looked at that version and wouldn't send it back, it's open, whatever you've mended since.** You may stop there. Then your answer to the person begins with it: that it's open, what it was last sent back for in the words it was said in, what you changed afterwards, and what nobody has checked.

**If you can't call anybody else, you take their places and say so.** Write the second list without opening the first. Come back to every version in views you haven't used yet, with the reference beside it, and look for what you'd send back if somebody else had made it. Go on when nothing more turns up that belongs to this question. The card then says that only its maker has seen it, and your answer to the person says it too.

## Working through the map

Work on one question at a time and leave none out, even where the answer takes a minute, as it does for how a stone behaves. Look ahead where a later question could overturn an earlier one: let the moose run in rough blocks before you shape its shoulder.

A question is settled when the thing itself shows it. There's a file that the next question starts from. It holds from as near as anybody will come and under everything that will be done with it. And somebody who didn't make it has looked at that very version and wouldn't send it back. A report doesn't settle one, nor a picture that an image tool painted, nor a command that says it finished. When an earlier answer turns out wrong, go back to it, however finished the rest looks, and check again whatever was built on it.

If the thing already exists, look at it before anything else, find the first question that the change they want touches, and begin there. What they didn't ask about stays as it was, and if something else is wrong with it, you tell them. If they only want to see, measure or compare something, [the commands](#what-you-work-with) are enough.

Which tools and methods you use is yours to choose, as far as your card leaves it open. The list, the card and the fresh eyes aren't.

## The nine questions

1. **Intent: what is it for?** Talk with them before you build. Settle who will see it and from how near, what it has to be able to do, its true size, and what must not get lost. If it's a base for others, or something they'll keep changing, settle what will vary and prove it on a few very different ones before you finish. The strangest thing they said is usually the point. Ask what pictures they have. Ask about image and video tools only if you can't see for yourself which ones are here.
2. **References: what settles it?** Have something to look at for everything you would otherwise guess: the whole from all round, every part from close by and from several sides, what lies underneath, how it moves. Go down your list: everything on it has something that shows it from close by, also where it turns inward, or a note that it can't be had. Before you build on them, find out where each picture was taken from and whether they agree with each other, which `sight.py` works out from a few points that you mark in them, and decide now where they don't.
3. **Big forms: do the masses work?** Build the bare base in plain clay, without anything that grows on it, is worn on it or lies over it, and without paint or fine detail. This is where [sculpting begins](#sculpted-modelled-or-grown), for whatever is going to be sculpted, and not first at the next question. Its proportions, its depth and its stance are right from every side, from above and from below, and small on the screen it still can't be taken for anything else. Nothing later repairs this.
4. **Parts: how is each one built?** Go on sculpting, model it or grow it by a rule, [as the real one came about](#sculpted-modelled-or-grown), until every part has its full form with every bit that anybody will see, as dense as that takes. Nobody counts points yet. What looks like shape is shape and not paint. The eyeball sits in a socket behind lids that have thickness, and the gear's teeth mesh.
5. **Joining: is it one thing?** Look at the whole again. Every part grows out of the next, rests on it or is fastened to it the way the real one would be, and all of them share one hand, one scale and one depth of detail. This is the master, and everything after it is made from this file.
6. **Working mesh: can it do its job?** Give it the form it will be used in, with everything that makes the master convincing and everything they'll want to change. For most things that's a light mesh, laid over the finished master, which is called retopology, with its edges in rings round whatever opens and across whatever bends, in clean quads. Push it as far as it will ever go with a rough skeleton, shut the lid, open the jaw, turn the wheel, and mend it before you unwrap it and bake the master's detail into its maps. Up close and bent, it can't be told from the master.
7. **Surface: is it right in any light?** You can tell what everything is made of by how it takes the light, even with the colour off, and everything on it has a cause. Move the lamp, and nothing gives itself away as painted shape.
8. **Behaviour: is it right in use?** It moves, opens, breaks, sways or is walked through the way they'll use it, between the poses as much as in them. Take a movement from film, of the real thing or drawn from your key pictures, and rebuild it beside that film, moment by moment.
9. **Delivery: did it survive?** Open the file they'll get, fresh, in the place where they'll use it or as near to that as you can come, and ask it the earlier questions again.

## Sculpted, modelled or grown

Go by how each form of the real thing came about. Most things are more than one of these: a boot's upper is sculpted, its eyelets are modelled, and its stitches follow a rule.

- **What grew, was carved, worn or is soft gets sculpted, from the big forms on:** flesh, bark, stone, bread, leather, the folds of a coat. It's one dense surface that you shape without a thought for its faces yet: the masses before question 3 is settled, then the planes, then folds and creases, and the skin last. What shapes it is up to you: brushes, code that works the form out, solids joined and smoothed, or each where it does best. A brush is good at rolling one form into the next and at what you can point at but not put into numbers, code at what can be measured, worked out or done over. Whichever it is, what comes next is decided by looking at what the last change did, close by and from another side as well. [hands.py](references/tools.md#sculpting) shows that by itself: the place that changed, before and now, beside its reference. It also works in that picture with the real brushes.
- **What was manufactured gets modelled,** from edges, cuts and bevels, to its measurements.
- **What repeats by a rule is grown by one,** such as scales, leaves, links or stitches, out of a few good ones that were made in one of the other two ways.

## The loop

Refining isn't a step at the end. It's all of the work: many small rounds, from the large forms to the small ones, each adding form, depth or detail to something that already holds.

- **Look** at the thing as it is now. A program can report success when nothing has changed.
- **Name** the biggest difference from the reference, and then what causes it. A cheek that looks wrong in paint is mostly wrong in the bone.
- **Change** that one thing at its cause. If you can't say how it ought to look from there, stop and get [a picture of just that place from just that side](#references) first, found or drawn. If none can be had, the card says that it's a guess.
- **Keep** it only if it's better than the best so far, seen from the same places. Otherwise put the best one back. Look for what got lost as well as for what got better, and now and then hold it against the one you began with, because small losses add up without anybody noticing. Where you can, let somebody choose who doesn't know which is which. The difference you went after is gone when that place agrees with its reference, the two side by side and seen the way you found it. That the complaint doesn't fit any more isn't enough. Until then it stays open, and you don't call it mended. Numbers can improve while the thing gets worse, so let them show you where to look and let eyes decide.

When a round doesn't beat the best so far for somebody who doesn't know which is which, or two fresh pairs of eyes name the same fault, another round of the same kind seldom does. Ask what the tries so far took for granted. When several makers miss in the same way, look at what they share, such as a picture or the place it's seen from. Often it's the method, the reference or the question that has to change. Try the different way on the smallest piece that could show whether it works, and compare that with the best you have before you spend another round on the rest.

## Who says it's good

- **Nobody passes their own piece.** Fresh eyes are somebody who didn't make it, doesn't know what's waiting and has seen neither the list nor the card. Show them the thing by itself first and let them say what it is. Then give them the person's words and the real thing beside it, and ask what's wrong, the worst first, and which of that they'd send it back for. Don't ask whether it's good, because they'll say yes.
- **Let them look where you didn't.** Pictures that you picked show what you've already seen. Give them the file as well, or make them any view they ask for. Change the thing once more after that, however little, and it's a version nobody has seen.
- **What they'd send it back for goes on the card, in their words.** That its maker calls a fault mended, or nobody mentions it any more, doesn't mean it's gone. Let the next one look without knowing what was wrong, then show them the old fault and what shows it right, and let them look at the new version in the view the fault was found in. It comes off when they can show there, beside the reference, that the place is right, and not because the complaint no longer fits. Whoever leads can overrule one that's a mistake or a matter of taste, and then the card says who did and why. One that keeps the thing from being what was asked for stays open until it's put right.
- **Nobody hears what's left.** Knowing what else is waiting makes work shallow. Whoever makes a piece gets that piece and everything it has to survive, such as what will cover it, move it or hang on it, and nothing about how much is open or who is waiting. Only whoever leads keeps the list of the rest. If you're alone, put it in a file and leave it there until this piece holds.
- **Look before you read.** When a piece is handed to you, look at it from close by before you read what its maker says. What you can see is wrong goes straight back. The fresh look is for a version you'd let through yourself, and one of them can take in many small pieces at once. Their answer is kept as they gave it, beside the version. Without such an answer to this very version, the piece isn't settled.
- **Stuck isn't settled.** When a different method brings nothing, hand the piece up as open and say what's still wrong. That's an honest result, and the level above decides whether to try it otherwise, change what's asked of it or go on. For the whole, the level above is the person. Show them the best version and what's wrong with it. If they can't be reached, go on with that version, and the fault stays open on the card and in your answer.
- **Asking for ten rounds doesn't give you ten.** Look for what changed, what the maker saw afterwards and what that made them change next. Send the piece back with everything found so far and what has to stay, or give both to a fresh maker. Besides what the person wants kept, only what somebody has looked at and found right has to stay, or else you fix a fault in place.

## Looking

You can only judge what you see, so look all the time, the way somebody sitting at the screen does. If you have a live connection to the 3D program, use everything it offers: turn the view, hide and show, move a lamp, pose, play, take a picture whenever you like. Work by hand in there wherever that's quicker or truer than code. Not everything has to be a script.

- Look at every part three ways, like unit, integration and end-to-end tests: alone with all else hidden, together with just the neighbour it joins, and in the whole while that does its job. `look.py --part` takes all three at once. Do it from the first rough shape on, because a part that's right alone can still be the wrong size, sit at the wrong angle or tear where it joins. When a neighbour changes, look at the seam again.
- Open the pictures, and follow whatever they leave uncertain with another view, a closer one, another light, a cut through it or a movement. When a fault comes back after it was put right, cut through the thing there, since what's wrong may lie beside it.
- Keep a few fixed places to look from, to compare one round with the next, and choose the others by what you haven't seen: from below, from behind, from inside, as near as anybody will come.
- Hold the light still while you turn the thing, then hold the thing still while a lamp travels over it. The first shows the form, the second every lump and pinch in it.
- Play what moves at its true speed, loop the few seconds around whatever looks doubtful, and stop it between the poses.
- Put it in grey clay beside the reference, that in clay too if you have it so, from the same side and at the same size, one part at a time, until that part fills both pictures. A soft light hides ridges, and any light hides what's broad and shallow. Once `sight.py` knows where each picture was taken, `look.py` and `hands.py` lay the two side by side and over each other by themselves, and show the model once more in red where it stands out and blue where it lies back. `look.py --near PART` does it for one part. Without them, look at it once more in a light that grazes it. An outline that fits says nothing yet about the forms inside it or how deep they are, so compare those as well.

## References

Anything that settles something is a reference, and you go for one whenever you catch yourself guessing, at any question and any depth.

- **The design from all sides.** Front, both sides, back, above and three-quarters at one scale, then every part from close by and from several angles, then the same views in bare grey clay. Where nothing real shows them, have an image tool draw them from the design, also later on, whenever you turn a part to a side that nothing shows. [How to get that very side](references/tools.md#image-and-video-tools). A video tool can turn key pictures into film that shows it turning or acting.
- **The real things behind it.** Even what never lived is made of things that did. The postman needs the withers and hocks of a moose, the hang of a heavy coat and the jib, cable and hook of a crane, in photographs, and in films for weight and timing.
- **What's underneath and how it's made.** Anatomy, sections, plans, exploded drawings.
- **Measured things.** Sizes, scans, depth, samples of a material under a moving light.
- **Good work by others.** Models of the same kind, with their wireframes and how they were made.

Note what each one settles, and whether it's real, drawn, generated or only remembered. A size from memory is a guess, even in a table. Before it outweighs a picture, look it up and see that it holds for this very thing. Generated pictures invent, drop and add things and contradict each other, so count and compare before you believe them. What the person gave you is right over all of them.

## Breaking it down and sharing it out

The list is a tree of everything the thing is made of. Do it again for each piece when you get to it, with what the references have shown since.

- **Go down to single forms.** The postman has boots, a boot has a sole, and the sole has a welt, a heel, a tread and an edge worn down on one side. Stop where another cut wouldn't help anybody see, understand or mend a fault of its own. Nobody counts a coat hair by hair.
- **Use the names of the trade,** from anatomy, tailoring, carpentry or machine building. What has no name yet, because nobody has ever seen one, gets its names from what it's made of.
- **Take in what's easily forgotten:** what's covered or inside, what's on the far side, what lies over several parts, what they need in order to move, and where they meet.
- **As long as a fresh list brings something that matters, get another.** Your own looks complete to you, whatever is missing from it.
- **Keep it open.** When something turns up that isn't on it, put it on the tree before you make it. What isn't there gets made in passing and is never looked at again. What you leave out on purpose, you say.

The tree goes deeper than the work is shared out: the welt and the tread are one maker's job, because they only make sense together, and still each is looked at by itself. Split off whatever is too much for one pair of eyes:

- **By parts,** such as arm, hand and nail.
- **By layers,** from the inside out, so that what's underneath is right before anything covers it, be it fur, scales, armour or snow.
- **By seams.** Where the man becomes the moose is the hardest place of all, and it belongs to nobody unless you give it to somebody. They get both sides as they are now, and are told how far they may change each. What merely sits on something, such as a button on a coat, brings its seam along.
- **By a rule,** so that a thousand leaves are a few good ones and what spreads them.

Every piece goes through the same map and can be split again as often as it needs. It begins with what's settled above it, decides only what's its own, and if it needs something else changed, says so to the level above and shows why. Its card also says how far it goes by itself. A crane arm for a postman who's still in clay comes back in clay and is joined on, and they get their working mesh and their paint together. The whole keeps the intent, the proportions, the scale, where things attach, the style and how heavy it may get.

What runs across many parts, such as fur, scales, a pattern or a crack, belongs to the level that sees all of it. There it's settled how it flows, how long, how large and how dense it is, all the way along. Whoever makes one part, say the moose's knee, makes the bare form first, then gets their stretch of the fur and some of what lies beyond it. It's looked at again together with the stretches beside it, bent as well as at rest.

If you can start other agents, work as a swarm, and put several on every piece that matters. Choose capable models, since most of the work is judging.

- **Makers** who try different ways, each in a file and a running program of their own.
- **Watchers** who only look and say what they see.
- **One who decides** and holds the piece. They take the best version and may build another's good idea into it. A mean of two versions has the strength of neither. Only one hand works on a surface at a time.
- **Fresh eyes** before a question is settled. They get no card, and nothing about what you think or who made it. With `--card none` a look doesn't show it to them either.

Whoever leads puts the pieces together, looks at the whole after each one, and keeps the form of the whole in one hand while it still changes. Everybody but the fresh eyes gets this skill by name, the person's own words as they wrote them, the references for their piece, and [a card as their task](#the-card). If you're alone, take these places one after another. Only the fresh eyes can't be you. How to go on without them, and what you say then, stands [at the top](#how-it-begins-goes-on-and-ends).

## The card

The map is what everybody knows, and **the card is what somebody does.** It's `card.md` beside the work, for the whole and for every piece that's split off. The commands read it there, or wherever you say with `--card`, so every look comes back with what's open on it, and what only a later question asks isn't called missing. Its upper half is an order for the one question that's open now, written by whoever leads. The lower half says where the piece stands, and whoever works on it keeps that up to date from the first minute, so that anybody who comes in, or you after a long break, knows it too.

    postman › crane arm › hook          question 4, parts          round 7

    TASK
    goal             every part of the hook in its full form, with all that anybody will see from close by
    how              the real one is forged and then machined, so model it with edges, cuts and bevels, to the sizes in hook/sizes.md
    doesn't count    paint that looks like shape, or a light mesh, whose turn comes at question 6
    ready for you    hook-06.blend, the photographs in hook/refs, an open Blender of your own, python3 scripts/look.py hook-06.blend --part Latch, and me for a picture of any side that none shows
    to do now        the latch goes through the hook when it shuts, and "the tongue looks like rubber"
    if unsure        how a form goes, get a picture of it first. If something you inherit looks wrong, go on with what doesn't rest on it, and show me, at once if I can answer while you work and otherwise with what you hand back
    done             when the tongue looks like the one in the photograph beside it, from the same side and equally large, the latch clears the hook all the way shut, and somebody who didn't make it has seen that very version and wouldn't send it back

    WHERE IT STANDS
    inherits         size, style and where it attaches, from crane arm, version 12
    owns             the hook and its latch
    goes as far as   question 4, then it's joined on
    made up of       shank, eye, bend, tip, latch (tongue, pin, spring), wear in the bend
    seen by itself   shank, eye, bend and tip on 06, the pin and the spring not yet
    joins on to      the cable, version 9, through the eye of the hook
    must survive     a full swing under load
    best so far      hook-06.blend, its pictures in hook/06
    settled          1 2 3, on hook-04, by two fresh pairs of eyes, their words in hook/04
    sent back for    "the tongue looks like rubber", on hook-05, not looked at again yet
    unchecked again  nothing

- **Take the task from the map.** The goal is what [that question](#the-nine-questions) asks of this piece, and how it's worked follows from [how the real one came about](#sculpted-modelled-or-grown). Whoever writes the card chooses what the map leaves open, and whoever works from it chooses what the card leaves open. Where a form has to change, it says what it should become, where that stops and what has to survive it, or names the picture that shows it, and not only what has to go, because a direction alone gets overdone. If they know a better way than the card's, they ask first, or, if nobody can answer before their run ends, try it on a copy and hand that back too. What they'd do well to use stands on it too, with the call that works here, because few go looking for what this page merely allows. If you have an image tool and they haven't, draw what they ask for.
- **To hand over work, send the card itself.** Its text, as it stands at that moment, is in the message whenever a maker begins or goes on, and the message says to do what's on it until it's done.
- **Whenever the question changes, whoever leads puts a new order on the card,** for the whole as well. When fresh eyes let a question pass, that's the next one, as far as the piece goes by itself. When an earlier answer turns out wrong, it's that question again, and anybody can ask for that, because they all have the whole map. If no fresh eyes can be had, the card asks for [the second look of your own](#how-it-begins-goes-on-and-ends) instead, and says that only its maker has seen it.
- **If you're alone, you write it and then work from it** as if somebody else had. If your program keeps a list of tasks for you, the question on the card is the one you're doing. Open the card again whenever a question is settled, after a break, and before you say that anything is finished.

## The person

They see the whole and not the pieces. Talk with them before you build. When something new is made, show it to them and ask what looks off, three times: the references and what you'll make of them, the bare master from all sides, and the finished thing in use. When something is changed, bring them only what the change reopens. In between, go on with the likeliest answer. If they can't be reached, leave the question with its picture, go on, and keep it easy to undo.

Leave them handles. Give them a good first answer and a way to change what comes down to taste, such as where a tree stands, how far a smile goes or when the camera turns. That's settled sooner with their own hand on it than in ten rounds of words. A part with a name, a curve, a marker or a slider often does it, and a small editor where they'll do it a lot. Keep the file in which everything can still be changed. Then try it: change something in a copy, save it, open it again and run whatever brings it up to date. Their change must survive. What they've changed by hand is right, so build on it.

Say the words. Nobody can ask for what they can't name. When something you see has a name, tell them the name, what it is and what it would do here, in a line or two: "The skin looks like wax because no light goes into it. That's called subsurface scattering. Shall I give it more?" Do it all along, with the one or two that would change the result most right now. Do it with the other agents too. A right word, such as withers, nasolabial fold or sheave, brings along everything that is known about it.

## What you work with

A 3D program, a live connection to it if there is one, an image tool, a video tool, and the commands in [scripts](scripts), which are eyes and measures for any 3D file, whoever made it. When something you need is missing, try to get it, asking first where that takes the person's consent. If you can't, tell them what it is, what it's for and where to find it.

    python3 scripts/look.py thing.blend                             the whole from every side, and faults that a picture hides
    python3 scripts/look.py thing.blend --part jaw -o jaw/07        one part alone, in its place and at its seams, and what no view has shown yet
    python3 scripts/look.py thing.blend --part jaw --distance 2     its neighbours and theirs, each named and coloured
    python3 scripts/sight.py points.txt -o measured.json            where every reference was taken from, and real positions, from points marked in them
    python3 scripts/look.py thing.blend --over measured.json        beside every reference from just there, with its outline laid over it
    hands.py, loaded into an open Blender                           what a change did, before and now, beside the reference, and real brushes that work in that picture
    live.py, as a server your program starts                        runs your code in the open Blender and gives you its pictures in the same answer
    python3 scripts/run.py build.py                                 a script of your own in a Blender without a window. A bare `blender -b` can stand still at its end in a sandbox, unless ALSOFT_DRIVERS=null is set
    python3 scripts/look.py design.png                              words for an image tool, to have the design's other sides drawn
    python3 scripts/show.py Before=old.glb After=new.glb --near hand   two versions from the same places, whole and close up
    python3 scripts/game.py thing.blend --name Thing                a light copy for a game, checked against the original
    python3 scripts/show.py thing.glb -o thing.png                  the page to show people

They also say what they think is missing. Without a card beside the file they go by the measure of a finished game model, and before question 9 that's often as it should be.

[Tools](references/tools.md) has the rest of them, and what the manuals of Blender, image tools and file formats don't tell you.
