# Research on making game art with agents

When a sculpture loses its expression on the way into a game, which step changed it? Is the eyelid in the wrong place, did the texture blur, or does the lid pass through the eye between two good poses? The same picture can suggest all three. A useful procedure makes the explanations predict different observations.

This is a self-contained record of Game Design and Evaluation (GDE) research. It keeps the questions, methods, comparisons, counterexamples and remaining uncertainty together. The findings describe observed versions and subjects. They do not promise what a current model, engine or service will do.

## How to use the evidence

- [Start with a failed handoff](#where-to-look-first) if a model looks worse after a conversion.
- [Read the measurement contract](#what-a-result-can-establish) before comparing tools or judging a new check.
- [Follow one example from shape to movement](#worked-example-a-new-creature) to see how the parts fit.
- [Browse the studies](#studies-by-question) for a particular stage. The original sequence is preserved so later qualifications remain visible.
- [Choose an open problem](#open-experiments) to test a different approach. [Earlier failures](#failure-catalogue) are useful starting controls.

### Where to look first

| Symptom | Plausible causes | Small comparison | What would change the decision |
|---|---|---|---|
| It matches the front and looks flat in profile | A shallow model, a wrong lens or two incompatible drawings | Fix camera and scale on landmarks that should stay still. Compare depth in a held oblique view | If the landmarks drift together, repair registration before changing anatomy |
| Fine detail vanished | Missing geometry, a failed projection, a collapsed UV island or a small texture | Hold pose and maps constant. Measure the surface between corners. Repeat a known color field at two resolutions | A patch that stays flat while its neighbors sharpen merits a chart and visibility check |
| The texture looks perfect but moves on the skin | The coordinates follow the world or a nearest face changed | Mark a material point on the undeformed object. Compare its position and pattern in motion | If positions agree but markings drift, change the address or interpolation |
| Corners touch the sculpt but the surface looks dented | Triangles cut across a curve | Compare area samples in both directions against the unmodified reduction | A better vertex score alone gives no reason to keep the edit |
| The familiar parts fit but a new protrusion disappeared | The inherited topology has no corresponding feature | Measure the new feature separately. Keep the new subject's own reduced surface available | An unrepresented feature can veto reuse even if every inherited mark passes |
| A bend looks right but pulls the trunk with it | Pivot or weight errors, unintended attachment | Hold geometry constant, replace only weights, then only pivot. Count displaced stationary points | A zero percentile can still hide a forbidden motion |
| A feature works at rest but clips in play | Wrong starting pose, interpolation, layers or clearance | Reopen exported copies at the same phase. Test intermediate contacts from both sides | Preserve the intended gap or allowed overlap, including its direction |
| A live tool reports success but nothing improves | The model never used it, saw a stale view or optimized the displayed test | Record observations actually returned, accepted changes and new evidence on a reserved subject | Compare outcomes at equal total cost, including discarded attempts |

### What a result can establish

There are four different claims to test. A file may be structurally valid. A conversion may preserve a named property. An artist may prefer the result. A maker may become more reliable because a procedure was available. Each requires its own evidence.

A first useful baseline is the unedited input. Add a native operation with matched settings and the least complicated alternative that could solve the problem. A heavier method also needs its setup, failure rate, output size and wall time counted. Triangle counts and material slots describe an asset. Draw submission, residency and frame time belong to the actual runtime. Likewise a still picture cannot establish deformation quality or stable reflections.

**What is held fixed matters.** Compare the same pose, length units, orientation, visible components, lens, projection, framing, exposure, light and display transform. Align only what the question permits. Aligning the whole object can hide a world-placement error. Aligning on a moved accessory can make the entire body appear wrong. Evaluate object shape and relative placement separately.

**Evidence has a history.** Views produced from one flawed model can agree on the same mistake. Repeated queries to a grading set turn it into maker feedback. Separate the working view, the reusable regression cases and the genuinely untouched final observations. A second seed tests sensitivity to sampling. An independent asset is a different unit of evidence. Treat alternative poses, crops and repeated parts as observations of their parent asset.

**A score needs an interpretation.** In the recent fitting studies, p95 is the value at or below which 95% of sampled errors fall. A low p95 says little about the worst remaining 5%. If 121 of 17,637 stationary points move more than a critical amount, the p95 can still be zero. Report the count and the extreme wherever a small violation matters. Keep a missing observation distinct from a measured zero.

**Distance has several meanings.** A directed surface gap measures how far a point on one surface is from its closest triangle on the other. Measuring from master to copy can expose a missing part. Reversing direction can expose surplus geometry. The closest point can belong to the wrong layer. A labelled material location, a signed first-contact distance, a silhouette and a reflected ray test different properties. Units in each study are local to its protocol. A percentage of longest span and a percentage of box diagonal cannot be pooled.

**Reliability includes custody.** A process can leave a file behind and still crash. A page can show two excellent images of the same object under different labels. Verify expected conditions and source identities before comparing, publish after a successful return and reopen the result with the intended consumer. A digest verifies identity against a record. It cannot authenticate a history that never recorded the relevant output.

### Worked example: a new creature

Imagine a creature nobody has modeled before. Its new fin must silhouette against the sky and a particular branch must fold without moving the trunk. The brief gives a function and an appearance. It supplies no stored topology or calibrated scan.

1. **Establish what is known.** A sketch proposes a design. A second generated view proposes hidden structure. Put a scale and an explicitly chosen lens on the first physical interpretation before treating projection discrepancies as shape errors.
2. **Keep a direct baseline.** Preserve the dense shape and make a fresh reduction. A known template is useful where the same parts truly correspond. The new fin needs an independent check because the old surface has no label for it.
3. **Carry locations without requiring identical meshes.** Store a named point as a triangle and three weights that add to one. As the triangle moves, its new point is the same weighted sum of its three new corners. A fitted donor can propose the location on another mesh. Project onto the recipient and check ownership. A position that lies on the skin may still be on the wrong side of the mouth. An extra protrusion can preserve the number of holes and connected parts. Count checks cannot establish that its shape survived.
4. **Infer only as much structure as the evidence supports.** A stable coarse skeleton can suggest a joint. It does not settle the surface, bone names, rotational limits or weights. Preserve the mesh that best represents the target while testing the proposed motion.
5. **Keep channels separable.** A freckle, a fold and a silhouette spike have different requirements. Test the color under uniform emission, the slope under moving light, the outline from the side and the contact in motion. A procedural field can be a master for a texture bake without an agent painting a flat atlas.
6. **Pay for a stronger claim with stronger evidence.** Compare the exported copies under held poses and lights. Repeat at the intended viewing size. A measured saving at one angle does not justify lowering the budget for the entire family.

The most promising generalization so far is to keep a record of each feature's meaning, how it was located and the conditions it must survive. Whether this representation makes a fresh maker better remains a separate experiment.

## Studies by question

The linked sections below include historical experiments. A theory labelled as holding survived the tests described there. Results from subsequent sections can narrow it. The proposed methods in this record are research candidates and do not change the plugin's operating contract.

**Evidence, cost and agent behavior**

[Why finished models lose what the design picture had](#why-finished-models-lose-what-the-design-picture-had) · [Who should say what's wrong with it?](#who-should-say-whats-wrong-with-it) · [Does a live server make better models?](#does-a-live-server-make-better-models) · [Can an agent point at the right place?](#can-an-agent-point-at-the-right-place) · [Where the time and the mistakes go](#where-the-time-and-the-mistakes-go) · [Does it help to be told in words how the parts sit?](#does-it-help-to-be-told-in-words-how-the-parts-sit) · [Whether agents use what we give them](#whether-agents-use-what-we-give-them) · [What a server says about itself](#what-a-server-says-about-itself) · [A small judge that runs for free](#a-small-judge-that-runs-for-free) · [What does a reviewer who did not make it find at each stage?](#what-does-a-reviewer-who-did-not-make-it-find-at-each-stage) · [Can a medium-effort worker make a creature with the programs alone?](#can-a-medium-effort-worker-make-a-creature-with-the-programs-alone)

**Design images, correspondence and camera errors**

[One solid, asked questions](#one-solid-asked-questions) · [A flat face can't be fixed by more detail](#a-flat-face-cant-be-fixed-by-more-detail) · [Parts that only meet themselves](#parts-that-only-meet-themselves) · [Agreement that isn't evidence](#agreement-that-isnt-evidence) · [Two pictures can't expose a wrong camera](#two-pictures-cant-expose-a-wrong-camera) · [A surface without cliffs](#a-surface-without-cliffs) · [What an image generator can be trusted with](#what-an-image-generator-can-be-trusted-with) · [Can a tool find a view that exposes a mistake?](#can-a-tool-find-a-view-that-exposes-a-mistake) · [Two useful views can put a part back](#two-useful-views-can-put-a-part-back) · [A camera error can look like a bad model](#a-camera-error-can-look-like-a-bad-model) · [Can a turntable video give the shape?](#can-a-turntable-video-give-the-shape) · [Can a relit set stand in for a light stage?](#can-a-relit-set-stand-in-for-a-light-stage) · [Which single edits of one picture hold up?](#which-single-edits-of-one-picture-hold-up) · [Does a plain-grey edit grade a shape better than the picture it came from?](#does-a-plain-grey-edit-grade-a-shape-better-than-the-picture-it-came-from) · [Which half of a tilt does a painted direction map carry?](#which-half-of-a-tilt-does-a-painted-direction-map-carry) · [How much depth survives adding up surface directions?](#how-much-depth-survives-adding-up-surface-directions) · [Can painted distance place the parts?](#can-painted-distance-place-the-parts) · [Where should the light be read from?](#where-should-the-light-be-read-from)

**Sculpture, mesh transfer and triangle budgets**

[Sculpting, retopology and baking](#sculpting-retopology-and-baking) · [Can the best whole picture lose the eyes?](#can-the-best-whole-picture-lose-the-eyes) · [Can a ray catch what an outline misses?](#can-a-ray-catch-what-an-outline-misses) · [Does the camera planner pay for itself?](#does-the-camera-planner-pay-for-itself) · [Does the same lighter file work as it walks?](#does-the-same-lighter-file-work-as-it-walks) · [When is Shrinkwrap worth keeping?](#when-is-shrinkwrap-worth-keeping) · [Can the mesh follow six drawings without a sculpt?](#can-the-mesh-follow-six-drawings-without-a-sculpt) · [Can a part be right on its own and wrong in place?](#can-a-part-be-right-on-its-own-and-wrong-in-place) · [Can the correction between corners be fitted without adding triangles?](#can-the-correction-between-corners-be-fitted-without-adding-triangles) · [What does a smaller surface gap cost at first contact?](#what-does-a-smaller-surface-gap-cost-at-first-contact) · [Can the same fit buy 10% fewer triangles?](#can-the-same-fit-buy-10-fewer-triangles) · [When a deterministic number describes an ambiguous match](#when-a-deterministic-number-describes-an-ambiguous-match) · [Can programs build a master from one design picture and a stated list of parts?](#can-programs-build-a-master-from-one-design-picture-and-a-stated-list-of-parts) · [What may move when two parts share the same pixels?](#what-may-move-when-two-parts-share-the-same-pixels) · [Can thin cut-out shells carry a ragged master under 10,000 triangles?](#can-thin-cut-out-shells-carry-a-ragged-master-under-10000-triangles) · [How low can the triangle count go without losing the asset?](#how-low-can-the-triangle-count-go-without-losing-the-asset) · [Can painted distance say how round a solid is?](#can-painted-distance-say-how-round-a-solid-is) · [Restoring depth without losing a reference view](#restoring-depth-without-losing-a-reference-view) · [Backing color, closed rims and profile fitting](#backing-color-closed-rims-and-profile-fitting)

**Paint, material and texture delivery**

[Does the expensive part of an eye belong in the texture?](#does-the-expensive-part-of-an-eye-belong-in-the-texture) · [How much can a larger sheet buy?](#how-much-can-a-larger-sheet-buy) · [Can a small atlas learn from the views it will be seen in?](#can-a-small-atlas-learn-from-the-views-it-will-be-seen-in) · [Can the maker leave the UV sheet to the exporter?](#can-the-maker-leave-the-uv-sheet-to-the-exporter)

**Motion, contact and inherited structure**

[Movement](#movement) · [Watching movement](#watching-movement) · [Can one solver hold everything that has to stay true?](#can-one-solver-hold-everything-that-has-to-stay-true) · [Does giving the maker a contact check improve the result?](#does-giving-the-maker-a-contact-check-improve-the-result) · [Can the contact be found again without vertex labels?](#can-the-contact-be-found-again-without-vertex-labels) · [Can one unfamiliar shape supply its own first template?](#can-one-unfamiliar-shape-supply-its-own-first-template) · [Can a skeleton supply a template for a new family?](#can-a-skeleton-supply-a-template-for-a-new-family) · [Does a rig transfer when the vertex numbers do?](#does-a-rig-transfer-when-the-vertex-numbers-do) · [Can a new subject tell us where it bends?](#can-a-new-subject-tell-us-where-it-bends) · [Does a skin survive reduction, or only what it was for?](#does-a-skin-survive-reduction-or-only-what-it-was-for)

**Execution environment and independent inspection**

[Do we need our own engine, and in which language?](#do-we-need-our-own-engine-and-in-which-language) · [A smaller engine made for agents](#a-smaller-engine-made-for-agents) · [What gets lost before anyone edits a model?](#what-gets-lost-before-anyone-edits-a-model) · [What outside work agrees on](#what-outside-work-agrees-on) · [Can overlapping inspectors count what they missed?](#can-overlapping-inspectors-count-what-they-missed)

### Why finished models lose what the design picture had

**Working explanation.** The picture and the model are two separate objects that happen to share a name. An agent draws a superb design, then types shapes from its memory of it. Painting, retopology, baking and animation each make another version. Nothing keeps a feature the same thing as it changes form, and a failed check has no route back to the step that could fix it.

**Evidence.** Thirteen build records show no named use of a Blender server. Nine kept a single Python file and four kept several, built from balls, tubes and lofts. Two of the 13 finished files carried a normal texture. In one build of 504 s, all recorded tool time came to 15 %, and the first look at the model came after 248 s and 13,000 characters of code.

**What it rules out.** A faster connection alone can't fix it, because most of the time went into writing and thinking. A bitmap on every model isn't the cure either. One of the best models in the set had none.

### Who should say what's wrong with it?

**Theory.** Makers improve a model more when somebody else says what's wrong with it.

**Test.** One finished first build of a hypercar by GPT-6.3 Astra on medium, and one of a moth knight by Sonnet 5.5 on medium, each from a single sentence. A fresh agent then got one more round on a copy, with a different start to its instructions each time. The critics saw five pictures of the model and the original sentence, and wrote five notes at most. They didn't change anything.

| What the next maker got | What it did with the car | What it did with the moth knight |
|---|---|---|
| "Find what's wrong or weak and improve it" | Mesh in the grille, a badge, new headlights. Same body | Striped wings. Same egg body and peg legs |
| "Write five notes first, as the person directing the work, then do them" | Side scoop, bonnet vents, mirrors, exhausts. Same body | New wings, sword and shield. Same body |
| Five notes from Opus 5.5 on xhigh | Lower roof, wider rear, curved wing, a real air intake | Rebuilt nearly whole, with armour, hands, a fur mane and patterned wings |
| Five notes from its own model on medium | Lower roof, narrower waist, deeper intakes, new nose | Rebuilt nearly whole, with armour, a pose and fringed wings |

**Result.** Both blind judges, Opus 5.5 and GPT-6.3 Astra, put the two cars made with Opus's notes above every version that had judged itself, including one with a third round. The two with notes from their own model haven't been judged blind yet.

**Why, as far as we can tell.** It's neither the stronger critic nor the act of writing notes down. The maker that wrote its own was fresh too and hadn't built the first version, yet it picked changes that are easy to make. Agents that only had to look went for the overall shape. Knowing you'll have to do the work seems to shrink what you ask for.

**The same reviewer, asked for a verdict, approves.** Release 0.2.0 already told its maker to hand the finished model to a fresh reviewer, who was to say whether it would work in a game and name three changes. All four makers did start one. Two finished before it had answered and cut it off. The other two reviewers, GPT-6.3 Astra on medium, found "no major defects" and suggested softening a reflection. Shown the same two models and asked as the person directing the work what to change next, the same model asked for a new nose, new sides and a new tail on the car, and for reshaped wings, collar, hands and boots on the moth knight. So the question decides what comes back, and the step has to come while the maker still expects to do more work.

**Rounds keep paying for a while.** GPT-6.3 Astra on medium directed another through three more rounds, with a new maker and a new director each time. Four blind judges of the same model put every directed version of its moth knight above the first build and were split between the third and the fourth, where the crisp eyespots on the wings had turned into smudges nobody had asked to change. On a fishing village on a cliff all four put the fourth version first and the first build last. The fourth village was photographed with some waves that were hidden in the others, which may have helped it.

**It stops paying when one agent does all the rounds.** The same step was written into release 0.2.0 in two ways and built twice each on the moth knight and the car. Told to have a fresh agent direct it, the makers added their own framing and got small notes back. Given the message to send word for word, they went through three or four rounds, and the directors sent them back to the earlier version when it was better. The models still came out no better than with the release. Four blind judges put both moth knights of 0.2.0 above both new ones, and on the car the new ones landed in the middle. The work explains it. A plain build wrote 5,400 to 7,700 tokens. The agents that went through three or four rounds wrote 7,200 to 10,400 for all of them together. Where every round had a new maker, each round had 5,200 to 9,600 to itself. An agent spends about one turn's work on a turn, however many rounds it is asked for.

**A new maker for each round helps only if the message survives.** Two more versions of the instructions had the main agent start a new maker for every round. Their models still ranked below the release on the moth knight, and last on the car. In all eight blind rankings by GPT-6.3 Astra the versions from the rounds run outside the plugin came first. The helpers inside had written 1,600 to 3,600 tokens a round. Then the very same message and model went to one agent directly and to another through a main agent told to pass it on word for word. Direct, 7,601 and 7,749 tokens. Through a helper, 6,417 and 8,091, with equally good models. So a helper works as hard as anyone. What differed inside the plugin was what the main agent wrote to it. Those messages are encrypted in the log, so this is inferred from everything else being equal.

**A command that keeps the rounds carries the gain into a plugin.** The command takes the pictures of each version, writes every message to a file and prints one line for the main agent to pass on, so nobody rewords anything. Three rounds, then a fresh judge picks the best of the four versions. The skill around it is about 250 words.

In its first form every version lay in one folder. All 12 blind rankings put the first version last, so the rounds worked, but the finished models still lost to rounds run by hand. Makers had found the last maker's scripts and patched them, and wrote 2,400 to 4,700 tokens a round.

Then each version got a folder with nothing in it but the model, and the makers wrote 3,700 to 6,700. Started from the same three models as the rounds run by hand, and ranked four times each by GPT-6.3 Astra on medium, the result beat its starting model in all 12 rankings and both builds of release 0.2.0 in all 8 that included them. It came first on the car every time, was level with the hand-run rounds on the moth knight and slightly behind them on the village. One run for each subject. The main agent wrote 2,200 to 3,000 tokens, all agents together about 17,000 to 21,000, in 14 to 18 minutes on a busy machine.

**From nothing, the first build decides a lot.** The same command was run from a single sentence, with one first version or with three and a fresh agent choosing between them. On the moth knight the run with three came first for all four GPT-6.3 Astra judges on medium and for Opus 5.5 on xhigh. The run with one stayed below the result from the 0.2.0 release. On the car the two families of judge disagreed. GPT-6.3 Astra put both above release 0.2.0 every time, and Opus put both last, below plain Blender. One run each, so this needs more subjects before it settles anything.

**Pictures that don't fill the frame hide faults from everybody who judges them.** The camera fitted the longest side of the model into a square, so a car seen from a corner took up about 570 of 900 pixels across and a thin strip in height. Nobody noticed headlights that looked like cartoon faces, and once they were repaired the agent choosing the best version picked an earlier one. Parts that never show in a render had also counted as part of the model. Measuring what shows in a small test picture and framing that gave about 1,340 pixels across. Four fresh judges then saw the same four versions each way. With the old pictures three chose the second version and one the repaired fourth. With the new ones all four chose the fourth.

**Cost.** On the car the notes cost less work, 12,480 tokens written over two rounds against 18,686 without them. On the moth knight they cost far more, 86,778 tokens in one round against 15,300. One pair for each row, so the size of the effect is open.

### Does a live server make better models?

**Theory, failed as stated.** Models suffer because agents work through scripts and not through a live server.

**Test and result.** [BlenderArena](https://arxiv.org/html/2612.19785v1) compared the same agents on 154 matched tasks with a server and with plain commands. With vision the server scored 0.83 lower, with an interval from 4.04 lower to 2.25 higher. That was one model, the 48 tasks that required a reference were left out, and the server side could still use plain commands. The evidence shows no gain and doesn't rule out a small one either way.

**Our own test.** GPT-6.3 Astra on medium made a hypercar and a moth knight from one sentence each, twice with nothing but Blender, twice with the official Blender server on an open Blender, and twice with release 0.2.0 of this plugin. The image generator was off. Two blind judges ranked the six of each kind, and the table gives the average place.

| | Nothing | Official server | Plugin 0.2.0 |
|---|---:|---:|---:|
| Moth knight, average place of 6 | 5.0 | 4.0 | 1.5 |
| Hypercar, average place of 6 | 2.5 | 4.0 | 4.0 |
| Tokens written, all four | 26,937 | 23,942 | 30,491 |
| Tokens read, all four | 1,111,570 | 793,988 | 2,557,139 |

The official server has 26 tools. Across four builds agents used one, the one that runs Python. What a server offers on request went unused, so anything it adds has to come back by itself with ordinary code.

The plugin helped on the moth knight and not on the car, where one build had loose shards under the body. Its agents stopped after four to five minutes. They opened the main guide and those for shape and texture, and none of them used the commands that make a game version or a page for the person.

**A server of our own, made for agents.** It has three tools, described in about 1,700 tokens. One builds and sends back a picture and a short report after every step, one looks closer, and one finishes the file. The same maker built the same two subjects with it twice.

- On the moth knight both of its builds ranked above plain Blender and above the official server for all four GPT-6.3 Astra judges, mostly below release 0.2.0, with 3,200 and 3,400 tokens written against 5,400 and 6,600 in plain Blender.
- On the car it was level with plain Blender and mostly above the official server.
- No call failed. Nobody used the tool for looking closer, so what comes back by itself is what counts here too.
- Makers in directed rounds had the server in one run of each subject. The results were about level with the same rounds in plain Blender.

**Where the triangles went.** Those two knights came to 1,107,346 and 4,489,236 triangles with all modifiers applied, about 60 % of it in fur whose strands were thinner than a pixel. The server now drops triangles that don't change the shape by more than about 1/4000 of the model's size, builds each strand from one to three triangles and says the count after every step. Replaying the same steps gave 80,517 and 147,736 triangles, and 677,240 became 53,172 on one car. Side by side the pictures look the same at normal size. These are replays, and only we have judged them.

**What does help.** Keeping one process warm makes a look cost 0.04 to 0.09 s where a fresh start took 2.3 to 4.8 s. A second pair of eyes that writes down each discrepancy helped more than self-review in published comparisons. Actions made for the job help more than general ones.

### One solid, asked questions

**Theory, partly.** Keep a single solid from the first minute to the last. Photograph it from somewhere new, have an image generator show what it should look like from there, and accept only what fits the solid already there. Never ask the generator for a measurement. Ask for a change and measure the difference.

**Why it seemed right.** Asked to redraw a picture with one thing changed, the generator left everything else within 0 to 1 dot of where it was at 1,536 dots wide. Asked for distances directly, it got the nearer of two spots wrong often enough to be useless. So the difference between two of its pictures carries measurement, and its stated depth doesn't.

**Tests so far.** A character bust, taken round in stages. The rows below are the steps that taught us something.

| Step | What happened | Lesson |
|---|---|---|
| First turn asked at 45° from a flat start | The face came back exactly as flat as it was shown, 1,388 areas moved 0 dots | From close to the front, flat and deep look alike. See the bas-relief entry |
| First turn asked at 70° from the same flat start | Hair and ear gained depth, the face stayed shallow | The generator keeps what it's shown. The damage must be visible before it can be repaired |
| Back asked with only a rim in view | A second face appeared on the back of the head. 14 areas matched, against 580 or more on a good turn | Few matches means don't believe the answer. Never ask where nothing known is in view |
| Side views drawn freely, then each outline used to set the other picture's depth | Real depth front to back for the first time | Two outlines bound the depth. They don't say which part of the surface owns each extreme |
| Four more angles asked from that deep but damaged solid | Full, deep, matching views, with no second face | Show it the right geometry first. Flat in, flat out. Deep in, deep out |
| Depth searched dot by dot over seven views | The skin hanging in mid-air was gone. The mouth, the nose and the back of the hair stayed wrong, and they were the places no second picture confirmed | The engine can say where it doesn't know |
| Six more views, unevenly spaced, taken from that solid | Mouth and nose whole, curls right the whole way round. Dots confirmed by another picture rose from 40–77 % to 69–90 % | A better solid makes a better photograph, and that gets a better answer |
| Broad shape from all views, fine shape of each place from the one that saw it most squarely | Smile lines, eyelids, the folds of an ear and single pearls appeared in the bare shape | Averaging helps broad shape and ruins detail |

**Cost so far.** 26 pictures for the bust, 13 of it and 13 of its surface directions, in five rounds of about two minutes each, plus several minutes of computing.

**Limits.** One subject with one image generator. The last gain came from more views and uneven angles at once, so neither can take the credit alone. Every camera was level, and the underside of the chin came out as a flat shelf because nothing looked up at it. Thin limbs, chains, exact mechanical parts and loose hair are untested.

### Sculpting, retopology and baking

**Question.** Why didn't the studio route of sculpt, light mesh and bake keep the detail?

**Answer from the files.** The route was never really tried, because there was no sculpt. Two striking grey sculpts, checked against their files, were edited pictures that never existed as geometry. Of three finished models, one had a normal map from another source, one really was merged and smoothed as a solid but exported no images, and one carried relief from a picture onto a lighter mesh while its master stayed plain. Those are three different failures and none of them counts against the route.

**What the bake did do.** Given real detail it carried it. A gun went from 92,840 triangles to 35,149 and kept its look. Fine colour contrast suffered more than broad contrast on one character, 22 % kept against 59 %. A bake can never turn a strand that breaks the outline into geometry.

**Theory, holds so far.** A game version keeps the look if hidden and tiny parts go first, the remaining triangles go where they're seen, and the fine relief becomes a normal map.

**Test.** Three detailed characters and a centaur, 192,000 to 1,300,000 triangles, taken down to 60,000, 30,000 and 10,000 in steps. Eleven fixed views, three of them close up. Each measure was checked against planted changes first, and a 10° tilt read as 10.0°. "Look kept" is our own blend of outline, surface direction, contrast, brightness and color.

| Look kept, mean of four (worst) | 60,000 | 30,000 | 10,000 |
|---|---:|---:|---:|
| Fewer triangles, colors in a texture | 82 % (71) | 62 % (9) | 50 % (10) |
| The same with a normal map | 84 % (74) | 64 % (3) | 54 % (2) |
| Hidden parts dropped, triangles where seen, normal map | 84 % (75) | 81 % (72) | 69 % (64) |

**Where the plain way breaks.** One character was built from about 1,100 separate pieces. Each has a smallest size it can't shrink below, so at 30,000 triangles the budget ran out and her face and legs vanished.

**What still gets lost.** Eyes, because every piece shared one texture and they were left with a few dozen pixels. Metal and gloss. Thin straps and prongs. Curls below 30,000 triangles. Averages over the whole body hid the ruined faces, so close views have to be judged on their own. A baked darkness map made everything worse and speckled even flat skin, which points to a faulty bake and not to darkness maps as such.

**Still missing.** Our step reduces triangles. It doesn't lay loops around eyes, mouths and joints.

**Theory, failed as tested.** A limb bends best when its lighter mesh is made of rings laid around it, closer together at the joint.

**Test.** An elbow, a foreleg, a tail and a neck with its head, reduced to about a tenth, a thirtieth and a hundredth of their triangles, given the same bones and weights and bent through four poses. The bent detailed mesh was the answer. A known dent of 8 % read as 7.9 to 8.0 %.

| Way, distance from the answer as a share of the limb's thickness | A tenth | A thirtieth | A hundredth |
|---|---:|---:|---:|
| Plain reduction | 0.54 % | 1.29 % | 1.48 % |
| Reduction that spends more triangles where it bends | 0.25 % | 0.87 % | 1.14 % |
| QuadriFlow | 0.61 % | 3.53 % | 2.17 % |
| Rings, closer at the bend | 1.33 % | 2.51 % | 3.73 % |

**How far it reaches.** The reduction steered towards the bend was closest every time and took about 0.6 s. The rings were a simple version, lost the cut ends of the limbs and tore a face into sheets, because a head isn't a tube. At a thirtieth they still folded the tail more smoothly than any reduction, which left creases. So steered reduction is the one to beat, and loops remain open for places seen up close in motion. The last column leaves out the tail, where QuadriFlow failed.

### Can the best whole picture lose the eyes?

**Theory, partly.** The light file will look more like the detailed one if each connected piece can keep whichever of three mesh densities earns its triangles in several views and poses. A separate test asks whether larger textures should come first.

**Test.** Three archived, rigged creatures with 30,523 to 45,950 triangles in the detailed game file, plus a rigid engine with 102,038. These references were already exports. Six camera angles, two distances and two lights per subject. The comparison used a CPU rasterizer with a simple material shader. Error is the mean absolute difference per RGB channel on a 0 to 255 scale over pixels covered by either render. It measures resemblance in this renderer. It says nothing about whether the original design was right.

**Bigger maps, failed as a general answer.** Keeping the cheaper mesh and returning all its detailed maps cut mean close-view error by 51%, 16% and 52% on the creatures and only 1.6% on the engine at 15,251 triangles. The test called for at least 25% at both distances on all four. Maps differed in encoding as well as size. Two older exports had discarded colour samples in their JPEGs. Re-encoding at the same small dimensions helped both. The other two kept their original maps. This finding concerns those files. Current export code already requests full colour sampling when available.

**Geometry.** Position and UV bounds gave a reciprocal match for 126, 277 and 170 connected pieces across the three levels. The engine had different counts and was excluded. Each rendered pixel contributed its error to the reference piece there, or the candidate piece where the reference was empty. A budgeted choice of one mesh per piece minimized the sum of those estimates. Reopening the mixed file matters because neighbouring pieces can now cover each other differently. On six new angles with changed phases and lights, the geometry change alone reduced mean close-view error by 8%, 22% and 8%. The first creature's whole view barely changed.

**A failure hidden by the mean.** A separate moving camera and lamp followed 48 phases of the walk on each creature. Combining the geometry choices with the selected map encodings lowered mean image error on all three. Yet the third creature's two dark eye pieces went from 456 triangles to 128. In a front view, the areas that disagreed with the detailed eye masks rose from 4.9% and 5.0% of their unions to 10.8% and 19.3%. The aggregate rewarded a visibly worse face.

**Follow-up on the same subjects.** Marking only those two pieces by hand on each creature and keeping them at full detail under the same cap brought the third creature's eye disagreement down to 3.3% and 2.6%. All six eyes improved over their original cheap versions in that view. Other parts paid for it.

| Creature | Triangles before → after | Walk error before | Encoding alone | Encoding and selected pieces | With eyes protected | Frames worse than original with protection |
|---|---:|---:|---:|---:|---:|---:|
| First | 13,735 → 13,735 | 4.16 | 2.43 | 2.35 | 2.43 | 0/48 |
| Second | 18,860 → 18,860 | 2.14 | 2.14 | 2.02 | 2.15 | 24/48 |
| Third | 20,676 → 20,000 | 3.42 | 2.64 | 2.41 | 2.47 | 0/48 |

**Limits.** Protected files grew 45% and 8% on the first and third creatures and shrank 2% on the second. Map dimensions held. Samples of one walk are correlated. A component includes its UVs, normals and skin weights, so changing it tests all of those together. A dark eye piece excludes its highlights and surroundings. The method assumes corresponding pieces across levels and cannot repair a continuous face this way. No independent preference judgment, new asset confirmation, engine performance measurement or comparison against commercial generators was made.

### A flat face can't be fixed by more detail

**Theory, holds in the literature.** Seen from far away, a matte surface under distant light belongs to a whole family of shapes that give the same picture, as long as its colours and the light may change along with it. The shapes differ by one stretch in depth and two tilts. [Belhumeur, Kriegman and Yuille](https://www.cs.columbia.edu/%7Ebelhumeur/conference/bas-relief97.pdf) proved it and added that small movements of object or viewer don't settle the flattening. No amount of front detail can tell a shallow carving from a full head. The proof doesn't cover a known turn of 45°, so it explains why the front misleads and not why the generator kept the face flat when turned. Our reading of that is simpler. It keeps what it's shown.

**Follow-up theory, failed.** If only three numbers are missing, fit the stretch and the up-and-down tilt from one side view and the head is done. Two side views gave stretches of 1.65 and 2.81, each missing the outline by 12 to 13 dots in the middle of the range, on a head 920 dots tall.

**Why it failed, as far as we can tell.** The proof covers one smooth surface. A fringe hangs in front of a forehead, a chin juts over a neck and a collar stands off a chest. The size of each jump is invisible from the front. The two side views agreed with each other far better than either agreed with the stretched front. Half their rows lay within 7.6 dots and they moved together at 0.97.

### Parts that only meet themselves

**Problem.** A bust is one lump. A centaur has four alike legs, a raised arm and a hammer in front of his chest. Built from front, back and both sides with nothing but outlines and colours, he came out shredded, with 18 to 27 % of each picture's dots confirmed by another picture.

**Theory.** Matching fails because a leg can't be told from the leg behind it. If every picture is also painted by numbers, the same flat colour for the same named part in every view, a part needs to be compared only with itself.

| What we did | What happened | What it taught |
| --- | --- | --- |
| Asked the image generator to repaint each of four views by 13 named parts, left and right told apart | 97.5 to 98.1 % of the outline kept, every leg right in all four | An image generator can label its own pictures |
| Gave each part the width it has from front and back and the depth it has from the sides, and let it continue behind whatever covered it | A whole centaur with four separate legs in under a minute | Four labelled pictures make a better rough body than four pictures |
| Photographed that rough body from the four corners and asked for it finished | One face, one hammer, four legs, the same belongings in the same places | A rough body with the right depth is enough to ask from |
| Painted the corner views by numbers too | In one of them the two front legs had swapped colours, with every row still right | Equal heights can't catch twins. The order of the legs from that side can, so the body now undoes such swaps. A wrong body could lock in its own mistake, so settle it with a second view from a corner |
| Compared the two opposite side views, which must be mirror images | Thousands of leg dots faced open air from the other side, and no shift of the camera explained it | Views drawn apart disagree. Replace them with views asked from the body |
| Asked for the four square views again from the body, then solved cameras and depth with the part names as a rule | 55 to 77 % of dots confirmed after one round. Straps, buckle, cloth and tongs in the right places. One arm torn, the hammer head doubled, edges ragged | The first round gives a body to ask better questions from |

| Asked eight more views from that first body | His hair came back 90 to 137 dots wide, where the first eight views drew it 119 to 165 | The body's head was too thin, and the answers copied it |
| Told twins apart by asking the body built so far | A body built with one swapped picture voted that picture right | A body can't judge what it was made from |
| Told twins apart by how they move. As the camera goes round, a part swings from side to side along one sine wave, like a point in a CT scan | Three leg swaps undone. Comparing every pair also swapped his ribbon with his chest, and front legs with back legs | Only compare parts whose names differ in left and right, and leave close calls as they were painted. On a known model this undid all 30 planted swaps, but with the camera angles 5° wrong it made false changes in 8 of 14 trials |

**Limits.** One subject. A closed fist hides the handle inside it in every view, so something must say that the handle goes on. A name proposes what belongs together. It doesn't say where a joint turns or what moves a place.

### Agreement that isn't evidence

**Problem.** Sixteen pictures of one figure agreed on 81 to 94 % of their dots and still had the head too narrow. Eight of them had been asked from a photograph of the body, so they may have repeated the body's mistake.

**Two ways to find out.**

| Check | What it does | Result |
| --- | --- | --- |
| Ask the same question from two bodies that differ only in the thing in doubt | If the answers differ as much as the bodies did, they were copied | Heads 82 and 129 dots wide gave answers of 108 and 100, and 144 and 138. About four fifths of the difference came back, against 6 to 8 dots between repeats. The generator keeps the width it's shown and adds curls outside it |
| Compare the width of one slice across neighbouring angles. A solid seen from between two angles can only be so wide, whatever its shape | Finds sets of pictures that can't show one solid, with no new pictures and no known answer | Seven of the first eight pictures broke the limit against their newer neighbours. Sixteen photographs of a real model broke it never. Shrinking every picture alike also breaks nothing, so it finds contradictions, not the right width |

**What follows.** Every picture carries its parents. One asked from a body may speak for detail and for sides nobody has seen. It can't speak for a proportion it was shown. Proportions go by the design and by pictures made before there was a body.

**Dead end.** Two bodies and their answers were meant to give the width at which asking changes nothing. Because the generator mostly copies, the sum gave 185 dots, where the design has 136.

### Two pictures can't expose a wrong camera

**Theory, partly.** A generator asked for 45° may turn the thing 38°. When the camera is level and far away, matched positions in two views fit many pairs of angle and depth. Consistent tracks in a third view can expose a wrong angle.

**What prompted it.** With every angle taken on trust, matches held back from the fit landed within 3.1 dots at the median. The front still showed two half-mouths meeting, and pairs of views never compared parted by 8 to 25 dots.

**Result.** The solved angles came out 0 to 3° from what was asked in five of six pictures and 7.5° off in the sixth, with sideways slips up to 35 dots. All six pairs of views that were never compared moved closer, the worst from 25 to 19 dots and another from 20 to 9. The doubled nose stayed. So wrong angles were real and weren't the main fault.

**What's left over.** With the best cameras, a feature seen in three pictures still parts by about 7 dots on a head 920 dots tall. Redrawing that isn't rigid, bad matches and small camera errors all feed into that figure. A method that demands a tighter fit is chasing noise.

### A surface without cliffs

**Theory, holds on one subject.** Each view was treated as one rubber sheet, pushed nearer or farther in broad areas. A nose standing in front of a cheek is a cliff, and a sheet that can't tear stretches across it. Searching for the depth of every dot separately, and letting neighbouring dots part where the pictures say so, should remove the skin hanging in mid-air. It did.

**Cost.** Seven pictures at 254 depths each took 17 s in Rust with 16 threads. Matching and pushing areas took over three minutes in Python.

**Lesson about the check.** Holding out every tenth match is too kind, because its neighbours share the same drawing error. Hold out a whole feature, such as one earring, across every picture.

### What an image generator can be trusted with

| Asked for | Result | Use it for |
|---|---|---|
| The same picture with one part removed, lit differently or opened | 97 to 99 % of the outline shared, 0 to 1 dot of drift | Layers, hidden parts, mouth interiors, states |
| A depth picture | The nearer of two spots was right 54 % of the time at 2 to 5 cm apart and 83 % beyond 40 cm, on a figure 3.3 m tall | Nothing that needs distance between nearby spots. [Placing whole parts](#can-painted-distance-place-the-parts) is a later, narrower result |
| A picture of surface directions, with a ball of known shape in the corner to read the colours by | The ball read back to 1 to 3°, 2 to 6° at worst | Fine surface shape, though [the ball grades only itself](#can-a-relit-set-stand-in-for-a-light-stage) and [half of each tilt is missing](#which-half-of-a-tilt-does-a-painted-direction-map-carry) |
| The thing from another angle, drawn freely | Two opposite side views agreed on the front outline to 7.6 dots at the median in 920 | Broad depth |
| Level lines drawn on the surface | Wandered by 3.5 to 4.3 cm on a 3.3 m figure | Too coarse for shape |
| A printed suit to carry a pose | Drew a second arm | Dropped |
| A view "straight from the front" of a long body | Came back turned by 25 to 30°. Asked from the pure profile instead, the front came back square | Ask for the long side first, and solve the angle of every picture |
| A raised arm | A hammer 1.14 m long came back 1.01 m long, and the hand sat beyond the arm's reach | The intent of a pose, never lengths or joints |

Repeating a question measures the generator's noise. It doesn't measure its accuracy, since it can repeat a shared mistake perfectly. Put something known in the picture and grade the answer by that.

### Movement

**Theory, failed in the tested setting.** A picture of a pose, matched to the model, gives joints and skin weights.

**Why it can't.** Turn an elbow 60° about one axis and slide the joint's centre 14 cm along that axis. Every point lands in the same place, so infinitely many cameras can't tell the two joints apart. A second 60° turn about a perpendicular axis then moves the end by 14 cm. A raised arm with a stiff elbow says nothing about the elbow's weights. In a test with two planted influences, perfect matches, known cameras and known transforms, 3 dots of noise still gave weight errors of 0.18 at the ninth decile from one bend and 0.11 from two independent ones.

**Opening a mouth, reframed.** All 1,014 sampled dots inside the drawn lower teeth lay over beard strands on the closed model. The picture can't become a stretch of the existing surface. It is an excellent list of what has to be built: a cavity, teeth and a tongue.

**Learning how a surface follows, partly.** One gesture at a time, or half of a strap's motion, was held out. Given the other poses as rehearsals and three dots on each small patch, 24 patches on a hand and eight on the strap, learning how the rest follows cut the ninth-decile miss from 2.99 to 1.50 % of length on one hand, from 3.39 to 1.80 % on another and from 1.19 to 0.59 % on a strap. Letting every small neighbourhood turn without stretching cut edges that were off by more than half from 1.47 to 0.52 % on one hand and from 1.69 to 0.61 % on the other. Placing the controls where an earlier pose went wrong hurt both hands and helped the strap.

**Pushes in place of rehearsals, failed so far.** Twelve small trial pushes predicted an unseen fist no better than distance alone, 4.82 against 4.73 %.

**Grip by contact, failed as a goal.** Closing until every branch touches a rod left a hand resting on its fingertips, within range and without a collision, and a strap hooked over a drum. Seeking more contact widened the strap's hold from 26° to 52° and did little for the hand. Pushed harder it crushed an edge to 3 % of its length. Touching isn't holding.

**Playback trap.** Compressing a movement into shape keys produced negative amounts. The file held them correctly and Blender's importer clipped them in playback, an error of up to 673 parts in 1,000 of the model's size on a fist. Shifting every channel into the range from 0 to 1, with one shared shape to make up for it, brought the disagreement below 0.002 in 1,000 at five moments on each of four files.

### Watching movement

**Theory, partly.** Video catches faults that stills miss. This test used two clips of 2 s at 60 pictures a second and measured whether a faulty moment reaches the viewer at all, not whether the viewer notices.

| What the viewer gets | Slips lasting 3 frames that it contains, of 118 timings | With a small light blinking elsewhere |
|---|---:|---:|
| 8 evenly spaced frames | 22 | 22 |
| 16 evenly spaced frames | 46 | 46 |
| 4 neighbouring pairs with the biggest change in any small tile of the picture | 118 | 15 |
| 4 neighbouring pairs with the biggest movement of any part | 118 | 118 |
| Every frame | 118 | 118 |

Following parts missed most colour faults, so no single trigger is enough. An uneven rhythm was invisible in 8 and in 16 stills, all of them identical to the correct version. Watch every frame locally, then give the model a short loop for rhythm and the moments that matter for the request.

### Do we need our own engine, and in which language?

**Theory, open.** A solid that persists and can be questioned needs its own small engine, with Blender as a workshop at the end.

**What we measured.** Drawing a depth view of a dense model took 0.97 s in NumPy and 0.032 s in Rust, with no difference in 786,432 dots. Rust pays in the heavy loops. It doesn't pay for passing messages, which was never the slow part. Sculpt brushes in Blender 5.3.1 crash without a window and work with one at 12 ms a stroke.

**What would decide it.** A bust, a hard-edged machine and an odd-limbed creature, taken all the way round and judged as plain grey shapes against the starting models, by someone who doesn't know which is which. If it isn't clearly closer on two of the three, the engine isn't worth building.

**First version.** A program in Rust alone, with no Blender, opens a finished model of 1.3 million triangles and draws it in about 0.3 s, and from a new side in 0.14 to 0.21 s. It shows numbered places that stay the same from every side, distances, contour lines, slices and gaps. Whether any of that helps an agent is untested.

### Can an agent point at the right place?

**Theory, partly.** An agent can say where something belongs by pointing, so it never has to type a coordinate.

**Test.** 88 known places on 11 finished models, marked in one picture and to be found in another taken 52° further round. The error is a share of the model's size, measured in space.

| How it picked | Within 2 % of the place | On the right part |
|---|---:|---:|
| Opus 5.5 on xhigh, one look | 74 % | 59 % |
| Sonnet 5.5 on medium, one look | 16 % | 30 % |
| The same with a grid to read off | 35 % | 44 % |
| The same choosing from numbered dots | 23 % | 48 % |
| A rough pick, then a close-up with new numbers | 41 % | 64 % |
| A rough pick, then close-ups from three sides where a number is the same place in each | 50 % | 67 % |

**What went wrong.** At least one rough pick in ten landed on the wrong area, mostly the left leg for the right. Many of the rest were on the right part, on a smooth stretch with nothing to mark the exact place. Each way was tried once by one or two agents. One of the three sides lay close to the angle of the first picture, which made that version a little easier.

**Theory, failed.** If pointing works, a tool that puts one picked place on another will beat plain code at putting parts back.

**Test and result.** Eight parts were taken off three finished models. Sonnet 5.5 on medium had to put them back, with and without such a tool.

| | Plain Blender | With the tool |
|---|---:|---:|
| Back within 1 %, three models | 23 of 24 | 21 of 24 |
| Time for the three | 1,373 s | 1,736 s |
| Back within 1 %, a fourth and harder one | 7 of 8 | 6 of 8 |
| Time for that one | 1,302 s | 1,291 s |

**Why, as far as we can tell.** The agents didn't look for places. They reasoned about shapes, such as the mirror of the right pocket or a band that fits a crown, and worked out the position. One tried the tool once and went back to that. Every part existed already and many had a twin, so this says nothing about parts an agent has to invent.

**Also failed: a handful of points in place of typed numbers.** On models pushed 4 % out of shape, 24 marked points with a 1 % error brought them back to only 3 %, and 96 perfect ones to 2 %.

### Where the time and the mistakes go

**Writing and elapsed time were closely associated.** Over 65 finished builds, how long one took followed how much the agent wrote, at a correlation of 0.92 and about 26 tokens a second. A second count over 58 of them agreed. Digits made up 18 % of what was typed, around 1,500 numbers for each model.

**What gets repaired.** Sorted by hand, 57 corrections from one long build were a third about parts that didn't touch properly, a third about place, size or pose, and a quarter about form. 51 from another had form first with 16, then contact with 14 and pose or size with 11. Only one was clearly an earlier join broken by a later edit.

### Does it help to be told in words how the parts sit?

**Theory.** An agent repairs a model better when a program says in words how its parts sit, which of them match and what stands out.

**Test.** Six parts of a finished model were secretly moved, turned, resized or lifted off. Sonnet 5.5 on medium got the model and two pictures of how it should look. Half the runs also had a program that draws the model with depth and numbers and describes it in words. One run each.

| | Plain Blender | With the program |
|---|---:|---:|
| Repaired, first three models | 14 of 18 | 12 of 18 |
| Healthy parts changed | 2 | 0 |
| Tokens written | 96,338 | 44,889 |
| Time | 1,427 s | 461 s |
| Repaired, a character of 349 parts | 6 of 6 | 6 of 6 |
| Tokens written for it | 10,190 | 17,707 |

**What we make of it.** It was faster and did no harm, and it fixed slightly fewer. With one run each, 14 against 12 can be chance. On an engine of 1,409 parts the agent with the program fixed 5 of 6 and wrote 10,871 tokens. Without it, 3 of 6 and 22,509 tokens. On a character of 1,864 parts it fixed 6 of 6 with 43,857 in 23 minutes, and the agent without it had saved nothing when it was stopped after 30. Across six models no agent with the program changed a healthy part.

### Can one solver hold everything that has to stay true?

**Theory, partly.** A buckle on a belt, a planted foot, a hose with fixed ends, a level cabin on a cable and a handover between two hands are the same problem: places that must keep a relationship over time.

**Test and result.** One solver of 424 lines kept eight such scenes within 0.4 % of the subject's size, at 2.3 ms a frame or less, with no code written for any one scene. Weakened on purpose, it failed seven of the eight.

**Limits.** Stick figures, with bodies made of capsules. The scenes placed the walker's feet themselves, so holding a foot still wasn't tested. There is no contact between two meshes, and nothing here shows that agents can state such relationships well.

**Do places survive a rebuild?** A place remembered by where it lies in its part's box and which way it faced was found again on 224 parts rebuilt with other numbers, nine in ten within 5 % of the part's size. Remembered by its position in the scene, only 23 % were. Rebuilding with a different layout of triangles is untested.

### Whether agents use what we give them

- **Commands were easier to observe than advice.** Seven of seven makers used the measuring tool their own script needed. None of the seven used the painting tool described three times in the text, because it took a finished file and their work lived in a script.
- **Commands that accept any finished file are picked up. Libraries to import aren't.** One 4,123-line toolkit was never imported by a maker and was removed.
- **What an agent decides it's making settles the rest.** Runs that set out to make "a scene and a film of it" built a real place. Runs that set out to make "a GIF" drew one.
- **Check the tool's own log before reading a comparison.** A live connection to Blender looked as if it had made no difference. Its log was empty. Neither agent had called it once, so the two builds were the same setup twice and showed how much luck alone can do.
- **Having the plugin isn't an advantage by itself.** Two fresh judges both preferred the forest character built without it. On a second subject they split. Both plugin builds had opened a dozen guides and used the tools, so this time reading wasn't the problem. One build each, so luck could explain it.
- **One word can change the baseline.** Adding "3d" to a vague request made the unassisted results far stronger, so compare with the same words on both sides.
- **A lead that never opened the skill never used its page.** In one long session the lead agent built its own contact sheets for hours and never ran the command that makes the standard page of a model. Once tried, that command worked unchanged on its files in about a minute. The lead was working from a handoff that listed findings and named no tools. A handoff or a worker's brief has to name the tools it expects to be used.

### A smaller engine made for agents

**Theory, partly.** An engine built for agents, small, with few tools and a check that refuses a broken result, makes models faster and cheaper than Blender.

**Test.** GPT-6.3 Astra on medium did three jobs once each with Sculta's server and once with plain Blender scripts and no server: an exact bracket, a horn given by a formula, and an edit to a finished bison, horns a quarter longer and at most 4,000 triangles.

| Job | Sculta's server | Plain Blender scripts |
|---|---|---|
| Bracket with six holes | 92 s, 3,606 triangles, volume within 0.002 %, 114,500 tokens read | 105 s, 5,208 triangles, volume within 0.001 %, 46,400 |
| Horn, at most 20,000 triangles | 119 s, 99 % of faces within 0.76 mm, 174,000 | 108 s, within 0.78 mm, 46,000 |
| Bison edit | 299 s, 4,000 triangles, closed, 851,000 | 264 s, 3,994 triangles, 956 open edges, 659,000 |

**What it showed.** Quality was level and the smaller engine was neither faster nor cheaper. Pictures of the two bisons look the same. Sculta's agent had 68 of its 78 calls refused, 66 of them for parts passing through each other, before ten went through. The check works, but each refusal costs a round. The 956 open edges on the other side came from deliberately deleting faces that no direction can see, which is common for a static game model. Both agents said they had checked their work.

**How far it reaches.** One run each, and the other side had no server, so it says nothing about the official Blender server. Worth keeping is a check that refuses a known bad result. Better would be one that works out a valid alternative itself, in place of 66 refusals.

### What gets lost before anyone edits a model?

**Theory.** A failed edit may have started as a bad transfer. Run exactly the same transfer with no edit. Count refusals separately from missing information in a file the tool did write.

**Test.** Ten existing game exports and one closed bracket went through the actual MCP connections. The bracket went through both. Sculta 0.4.7 in strict mode refused all ten game exports for geometry such as open surfaces and overlapping shells. A separate diagnostic with strict checking off wrote files despite geometry errors. Inspection of those files found none of the original 18 clips on seven assets, three skins or four lights. Base colour and emissive image slots survived where present. Normal and occlusion slots disappeared on eight assets each, metallic and roughness on nine. These limits agree with the [format reference](https://github.com/wrong-nebula/sculta/blob/main/docs/reference/language-and-formats.md). Count instances as well as mesh records. Two sets of train wheels shared one definition on output. Both were still there.

**Other direction.** Blender 5.3.1 kept the counts of clips, skins, lamp attachments and material image slots. At 24 frames a second, two chest movements shortened from 0.85 and 0.60 seconds to 0.833 and 0.583 seconds. Default light import followed by COMPAT export divided a lamp's intensity by about 683 and lost its range. The game command already adjusts the frame rate. A new test for that command caught the light loss on a 12 candela lamp and checks the [default intensity](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_lights_punctual/README.md) on a second lamp. Matching light conversions and retaining range restored those fields on the game file and both cheaper versions.

**Give each tool the smallest job it can do well.** A separate closed handle made of nine parts passed Sculta's strict check. Attaching it in the moving lid's coordinates kept the old binary data and brought the chest from 12,358 to 13,294 triangles. Blender returned the same lid matrices at all 176 samples of the two movements. The handle stayed within a micrometre of its intended position relative to the lid. That checks a rigid attachment with a known parent. It cannot certify contact, bend quality or design quality.

### Can a tool find a view that exposes a mistake?

**Theory.** On a copy, remove the named part. Find the view that changes most. Check whether that camera also reveals a different error.

**Test.** Compare sixteen directions at 192 pixels. Count pixels that change by at least 16 in any colour channel. Pick one, then test at 448 pixels with a shift of 2% of the view width. A handle, foot and flipper invisible in the usual angled view became visible. A row of trees showed almost twice the changed pixels. On the remaining 41 named meshes of those four models, an oblique shift exposed more pixels in the chosen view than in the usual view 32 times, fewer seven times, with two ties. It beat the median view 40 times. Trying small shifts along three axes during selection gave worse median results at both sizes tried.

**Limits.** Hiding a parent hides its children too. The first attempt to move one lid had no effect because it already had a matrix. Moving its matrix translation fixed that case. The other 40 results repeated exactly. A zero change can mean a broken test. Repeated unchanged renders agreed. Seeing a part does not prove it belongs there. One agent used the local MCP to retrieve the handle and describe both mountings. A second agent saw pixelation in a flipper crop, so the prototype now renders a closer view from the geometry.

### Two useful views can put a part back

**Theory.** Two clear cameras can agree on the same two dimensions and tell us very little about depth. Choose a pair in which even the hardest direction of motion is measurable. Give the agent the choice of structure and let geometry supply the numbers.

**Test.** Shift each of 45 parts in a new direction by 1.5% of the framing width. Choose two cameras from renders of the faulty model, before seeing the target. Measure how the part must move in each of the two pictures to line up with its reference and solve for one 3D translation. Count only corrections removing at least three quarters of the original distance. Leave an unresolved part alone. Check the resulting change at a different resolution from the 12 to 14 directions neither method used to fit it.

| Cameras | Chest | Robot | Valley | Whale train | Total |
|---|---:|---:|---:|---:|---:|
| Front and right | 2/3 | 7/22 | 5/8 | 3/12 | 17/45 |
| Two fixed oblique views | 2/3 | 10/22 | 2/8 | 8/12 | 22/45 |
| Two clearest views of that part | 2/3 | 13/22 | 5/8 | 8/12 | 28/45 |
| Visibility and independent directions | 3/3 | 20/22 | 4/8 | 10/12 | 37/45 |

**Limits.** The middle two controls were added after the first result. The first method declined 25 corrections, the last declined one. Median disagreement on the unused views fell to 33% of the starting amount with the last method. One set of rods looked worse from those angles despite moving closer. The terrain did worse than front and right. The robot supplies almost half the cases. The solver knew the part, the calibrated cameras and the unchanged surroundings. This tests one rigid shift at a time in the same renderer, with no evidence yet for new design, drifting cameras, sculpture, skin, colour or taste. Related work includes [feature-driven inspection](https://link.springer.com/article/10.1007/s00138-020-01116-y) and [semantic view selection](https://www.sciencedirect.com/science/article/pii/S0097849309000259).

### A camera error can look like a bad model

**Theory.** The main advantage above is that more parts can be observed. When both pairs attempted a repair, each corrected 17 of 20. If the camera is wrong as well, the solver can even move a healthy part.

**Test.** Turn both target cameras three degrees around the model without telling the solver. With the chosen pair it recovered one of 45 displacements, declined 39 and moved four unchanged parts by more than 0.1% of the frame width. Four alternative pair rules recovered between zero and two. This was a camera problem across all the rules.

**A bounded repair.** Give each part a new shared angle error, randomly signed and between one and six degrees. On the same two references compare no calibration with a search for the angle at which the model as it stands agrees best with the pictures. Three sets of eight angles cost 48 extra renders. With no calibration the solver recovered one of 45 displacements. With calibration it recovered 40, including 36 of the original 37 successes. Unintended moves on the 45 unchanged copies fell from four to zero. Five failures remained on a robot hip, three terrain features and a set of connecting rods.

**How far it reaches.** The experiment uses a single unknown camera angle, the same renderer and fixed surroundings. It checks actual 3D displacement at a fit resolution of 256 pixels. No unknown focal length, pose, lighting, brushwork or design change is involved. The safe conclusion is to establish the camera before moving parts. This is too little evidence to give a tool permission to change arbitrary real models by itself.

### Does the expensive part of an eye belong in the texture?

**Theory.** An unlit colour map can supply the fine iris fibres. The opening itself must keep a relationship to the eyeball and the opposite lid under movement. A mesh can have good neutral and closed poses yet fail halfway.

**Test.** On an archived stylized head and the source head that shares its topology, isolate a patch with a globe, rolled eyelid and lashes. Compare the chord of a single closed shape to arcs compiled into morph weights. Separately test one image-model edit of an existing circular UV layout under two key lights. A direct texture swap was acceptable if the iris diameter stayed within 3%, the centre within 1% of image width and no obvious highlight was painted on.

**Findings.** The image model returned a 1,254-pixel square in place of a 1,024-pixel template. In normalized UV coordinates, the outer dark transition measured 47.91% of the image width against 48.5% specified. The centre was within 0.03% of the image width. The key highlight changed place under a different lamp. The simplest blink sealed but passed 0.93 mm inside the stylized globe. A closed target plus a second shape strongest at mid-blink cleared it. The same correction could still nearly collapse triangles behind the corner when the wall was tied rigidly to the rim. Less rotation near the corners relieved that compression. Two rounds of ordinary Loop subdivision left paired positions up to 2.65 mm apart when shut. Refining the two sides of the opening along their shared contact curve kept the seal.

**Limits.** One deliberately simple UV layout, one generated edit. It used an existing coloured map as its guide. A full face, seams across scattered islands, separate material channels and the shape under other expressions are untested. Treat the rim measurement as a bound on one named curve. It says nothing about the rest of the mesh. Compare [Epic's face materials](https://dev.epicgames.com/documentation/en-us/metahuman/materials-and-textures), [its rig and geometry](https://dev.epicgames.com/documentation/metahuman/metahuman-dna-rig-definition-and-rig-operation), [measured lid motion](https://studios.disneyresearch.com/2015/07/27/detailed-spatio-temporal-reconstruction-of-eyelids/) and [light-independent texture generation](https://arxiv.org/abs/2312.13913).

### Does giving the maker a contact check improve the result?

**Theory.** An automatic check could turn a correct endpoint into a correct movement. It earns a place in the maker's routine if it changes the result or reduces the work needed for the same quality.

**Test.** Two fresh GPT-6.3 Astra Medium makers received the same two defective patches, task, threshold, topology metadata, material and GDE guidance. One also got a program that reads the GLB and tests the opening, the whole swept rim and a lower bound on skin triangle area across linear interpolation. The other wrote its own checks. Each built one method for both shapes. Both chose a cubic contour per lid and four intermediate or terminal morphs. Both retained the original 24 rim landmarks and used 96 rim edges. All four files passed the contact screen at 6,752–6,964 triangles. One maker spent fewer triangles on the lash strips. The other removed a back latitude of the globe.

**What the screen missed.** Both looked similar in matched Blender views. The largest sampled root gap rose from 0.088 mm to 0.244 and 0.229 mm on the stylized input. The second maker's stored normals opposed two new faces near the rim on the stylized patch, and the worst sampled vertex normal differed by 94.55° from one recomputed from the moving mesh. Across 79 lash roots the greatest measured distance to the skin was 0.229 mm. Given the measurements, that same maker recomputed the normals per pose and carried each root by its position within one skin triangle. Worst rim disagreement fell to 6.10° on 22 sampled frames, and root distance fell below 0.00001 mm on both patches, at the same triangle counts. This tests one tracked root point per strand. It cannot exclude a collision further along a lash.

**Live inspection.** Another Medium session wrote down its verdict first, then made five native MCP requests to see the same revision at chosen times, angles and lights in the running Blender. It kept the original. An extreme angle was obscured by the cut side of the patch. The other views clarified which stippling came from the preview and whether the opening vanished at closure. This was on-demand inspection of a saved GLB, with temporary scene restoration. No comparison against equally good offline renders was made.

**Interpretation.** The two makers converged on a method. There was no demonstrated first-pass advantage to handing out the checker. The measurable improvement came after feedback about failures outside its scope. The second maker had access to the grading code and one more opportunity to revise. The study cannot separate extra effort from feedback quality. Both inherited a strong fitted mesh with pose targets and pigment. Neither designed the eye from the illustration.

### Can the contact be found again without vertex labels?

**Theory, supported within one family.** The movement supplies a clue to correspondence. One can follow pairs of vertices that approach one another along the actual mesh edges, even when the opening is not an open mesh boundary.

**Test.** A fresh Astra Medium session received two eye patches with reordered vertices and triangles and the contact metadata stripped out. It wrote an inspector. Its frozen code recovered the complete ordered loops on all five withheld files, allowing either corner and direction. A densely sampled opening sealed at a key but swept about 0.74 mm inside its sphere between keys. A coarser version stayed clear. A third remained 1.21 mm open. All three and two held copies were classified correctly. The first attempt at launching an inspector stopped before finishing and was excluded.

**Limit.** This is not recognition of arbitrary eyes. The examples share an origin, a rigid sphere, matching arc samples, a morph animation and known roles. Recovery without a matching topology, with a real cornea or with joint-driven skin remains unproved.

### How much can a larger sheet buy?

**Theory, mixed.** If loss is mainly from texture reduction, restoring the original colour map on the lighter mesh should outperform restoring the denser geometry and UV mapping with the small map. The layout must still correspond.

**Test.** Four archived pairs were used for development and ten were withheld. On exactly the shared camera rays in four oblique views, the median drop in linear RGB error was 12.5% for the larger map and 50.6% for the denser mesh at 768 pixels. The latter led in eight cases. The ghost and shopkeeper favoured the map. On another 15 files the denser mesh led on only eight. In a fixed central crop of four 2,048-pixel views on the one engine with a native 4K atlas, going back to 4K from 1K reduced error by 0.77%. Going back to the denser surface with the 1K map reduced it by 74.93%.

**An error a bigger colour texture cannot solve.** Pick the same reduced surface point and collect the original's colours along the rays that see it. The channelwise median gives the minimum absolute deviation for one constant colour. Even granting one freely chosen colour per point left a median 57.3% of the starting error across 14 pairs. This covers 26,034 points visible in two or more of 16 sampled directions, with no mip filtering or view-dependent shader. Missing surfaces do not contribute. The limit is specific to this sample and cannot predict how an arbitrary shader will look.

**A trap in the measurement.** Three pairs had different initial transforms. On one chest, matching poses raised silhouette overlap from 66.75% to 99.09%. Sampling a clip during export advanced the timeline. The next detail level was exported at the last frame. Restoring the prior frame and subframe inside the exporter fixed the default pose and retained identical time and rotation samples for both clips. See the [repair and the regression test](https://github.com/DevGuyRash/agent-tooling/pull/258).

**Separate lighting screen.** At the first game level, using the normal map reduced diffuse-light differences on all three registered direct sources that could be scored. On their distant copies it slightly increased the difference. A clipped chest was excluded. Five neighbouring exports with matching counts were weaker substitutes for unavailable exact GLB references. Do not treat these as a general test of sculpt conversion.

### Can a small atlas learn from the views it will be seen in?

**Theory, partly supported.** Measure how the lighter version samples the original from many directions, then fit the colour of the smaller atlas directly to those observations. Keep UVs, map dimensions, geometry and animation fixed.

**Test and failures.** Astra Medium wrote one procedure using fourteen views to fit and four others to decide whether to apply it. Of ten first withheld cases, three improved, six silently copied the input and one got worse. The damaged case fitted a different pose. Matching poses changed a 38% increase in error into a 12% reduction. The silent copies had been rejected because of an unrelated [emission multiplier](https://raw.githubusercontent.com/KhronosGroup/glTF/main/extensions/2.0/Khronos/KHR_materials_emissive_strength/README.md). Allowing that scalar and retaining the image-sharing checks gave ten improvements in a repeat on the same data. That repeat helped diagnose the failure. It was no longer blind.

**New test.** On 15 freshly selected pairs from the same exporter family, including simple fixtures, the frozen second procedure lowered average error on shared visible pixels on all 15. Median linear RGB error fell 23.0% from the archived distant map and 16.6% from a lossless box downsample. Four new orthographic views used the fitter's own rasterizer. The files together grew 1.51 MB, since the fitted images are PNG. A separate run in Blender Cycles with perspective, real shaders, two camera and light positions and no animation lowered mean display-colour error in 14 of 15 pairs. The median drop was 5.4%, or about 0.64 of a display step out of 255 in absolute terms. One case got 0.1% worse. Sampling noise and image codec matter.

**Why this stays a prototype.** The colour score got better even on a severely broken mesh with only 45.7% silhouette overlap in Blender. Some parts of the body had disappeared from the distant file before the experiment started. A score on shared pixels cannot penalize a missing object. Keep that geometry failure visible. This test covers static single-atlas bind surfaces and no human preferences. It does not demonstrate an advantage for a particular engine or live interface. See [appearance-driven simplification](https://research.nvidia.com/publication/2021-04_appearance-driven-automatic-3d-model-simplification) and [texture correspondence after reduction](https://www.sciencedirect.com/science/article/abs/pii/S0097849322000930).

### What a server says about itself

**Observed in the tested host.** A connected server without descriptive instructions appeared as a bare name. In an unattended run, operations that required interactive approval failed before the application received them. Read-only inspection on another server succeeded. An empty tool log can mean a discovery or authorization failure. Verify that the intended operation actually ran before comparing modeling ability. An approval decision remains with its owner.

### Can a turntable video give the shape?

**Failed as a source of shape. Partly open.** Seventy-two outlines of a turning model, carved into a block, gave the right envelope: 98 % outline overlap at a view halfway between two it used and 93 % from 30° above. Every hollow filled in, because no outline shows a dent. With slight camera wobble plus speed drift the horns and tail disappeared and overlap fell to 85 %. The test filled each outline's holes before carving, so holes you can see through went untested, and wobble and drift were never tried apart. A clip works as a ruler for sizes, angles and timing. Depth needs something else, such as learned depth from many views, which is untested.

### A small judge that runs for free

**Failed.** Small local models ordered 1,268 pairs of finished models, against rankings from our judges, who agree with each other 88 % of the time. The line drawn beforehand was 65 % on subjects a model hadn't seen. "The busier picture wins", with no model at all, reached 66 %. PickScore reached 64 % as it came and 64 % after training on our rankings, SigLIP 2 61 % and 55 %, DINOv2 45 % after training. Three subjects gave training little to learn from, but nothing beat counting edges, so a local judge can't steer a search yet.

### What outside work agrees on

**Reading, not our measurement.** Projects that never cite each other landed on the same shape. They fix the target before building, check each step with numbers from cameras the builder didn't choose, refuse a step that loses quality and let something other than the builder judge.

- A retopology tool for agents rejects a round below 97 % coverage or above 1 % of the model's size in near-worst distance ([QuadLoom](https://github.com/AidenZhao/QuadLoom)).
- A bake toolkit measures missed rays before baking and keeps, pixel by pixel, the first extrusion that hits cleanly. On its one test model that cut pixels tilted inward from about 7.5 % to between 1 and 2 % ([Scenario skills](https://github.com/scenario-labs/skills)).
- A head builder fits at 30° and 60° and checks at 45° ([anime-character-studio](https://github.com/ycwdjb599-hub/anime-character-studio)). Another found views asked for at +45°, +90° and −90° came back at +19°, −123° and +35° ([image-to-sculpt](https://github.com/gokayfem/image-to-sculpt)).
- Across 2,592 edits, a reviewer's written differences lifted all-pass from 67.6 % to 83.0 %, against 74.0 % from the builder's own renders ([3DCodeEdit](https://arxiv.org/html/2610.38231)).
- Long guidance alone didn't help. One skill pack's own comparison, one run per cell, found no change in pass rates and slower runs in three of six tasks ([blender-skills comparison](https://el4cteo.github.io/blender-skills/comparison/)).

### Can a ray catch what an outline misses?

**Theory, partly.** Look for a connected patch of first hits that the other copy cannot explain. Use the same camera for both and check in both directions. On a grid of 256 samples across the longest reference dimension, allow two samples laterally and in depth. Flag eight connected failures using four neighbours. These were trial settings.

**Test.** Two development subjects. Six further files, including two dragons, carried 42 planted shape changes and 18 surface controls. A 99% whole-outline cutoff found 7 changes. Local outlines found 18. Six axial depth views found 31. Four more oblique views brought that to 32. No control raised a depth flag. The controls deliberately preserve two-sided geometry. They include reversed winding and damaged UVs that this check should miss. A separate point-to-triangle measurement, refined in double precision on two selected points, added three of the ten misses at the two-sample scale. Hidden changes can matter to a different question.

**Where it broke.** Four misses appeared when the grid doubled to 512 at the same pixel limits. None appeared with the same physical limits. The largest patch at 256 poorly predicted the new result. One removed piece went from three samples to zero. A single point's exposure to 64 and 256 outgoing rays also failed to tell whether the whole change was visible. Five grid origins gave different answers on actual reductions at the margin. The check locates evidence. It cannot approve a model.

### Does the camera planner pay for itself?

**Theory, open.** Borrow next-best-view planning from robotics. Start facing the front, then choose views of the reference that reveal the most unseen surface cells. On a different seed, exclude 18 repeated surface files, leaving 30 shape changes and 12 controls on the same six subjects. Three chosen views saw about 78% of the ten-view cell pool and caught 23 changes. Front, side and top saw 56% and caught 21. All 36 fixed triples containing front ranged from 20 to 23. The most common chosen triple also found 23 when used for every file after the fact. A cheaper fixed layout remains competitive. Only new subjects can settle the choice.

### Does the same lighter file work as it walks?

**Test.** One Medium maker used the running Blender through its MCP bridge. Fourteen calls returned a clean scene. The maker compared CPU renders and re-opened the exports. A 7,958-triangle copy of a 47,067-triangle animal had 99.15% outline overlap at rest. The archived 7,963-triangle copy had 49.80%. Omitting the weld still gave 98.96%. The new versions also carried sixteen times the estimated image memory. On four additional pairs, the unchanged procedure reduced the largest patch once and tied three times. There was no matched test of live access against batch.

**Result, partly.** At 128 samples, the 7,958-triangle copy raised a flag at just one of five grid origins in one of five poses. A 4,496-triangle copy raised seven flags in the same 25 conditions. The archive raised 25. At 64 the two new copies raised none. Treat the result near the cutoff as an invitation to inspect the exact view. A rig at rest, a file as loaded and its first animation key can all differ. In a separate hinge example, the two smaller archived copies moved a lid point about 0.95 m between load and the opening's first key. All three exported opening clips rotated about 102 degrees. The corrected exports reduced the discrepancy to about 0.002 m across all three sizes.

### When is Shrinkwrap worth keeping?

**Theory, failed on two simplified meshes.** The closer the corners, the closer the mesh. A live Blender maker took an 83,836-triangle shell and a 47,067-triangle rigged animal at rest down to 8,000 triangles each. Separate copies kept the same faces. Nearest projection and limited normal projection each brought the 95th percentile vertex gap almost to zero. Sample the faces from the original towards the light mesh and nearest projection raised the gap from 0.117% to 0.179% of the shell's span and from 0.138% to 0.218% of the animal's. The reverse direction also worsened. Three seeds of 20,000 area-weighted samples each. Three extra cameras found more unmatched hits in both. Project turned 119 character face normals more than 90 degrees from where they started.

**Counterexample.** QuadriFlow cancelled on the shell at its original scale. Scaling to 100 metres temporarily, as the existing exporter does, gave 3,625 quads on a second call. One pair cannot establish why. At the resulting 7,250 triangles, the 95th percentile gap fell from 0.743% to 0.710% after nearest projection. The lip still lost the same strip. Two previously separate vertices 1.45 mm apart landed at the same point. Matched Decimate measured 0.126%. These are static results on a shell with overlapping coils. They cannot decide topology for a moving face.

**Cost control on the animal.** The earlier two new reductions were also exported with the archive's three identical encoded 512-pixel textures. All ten reimports matched the respective larger-texture surfaces at rest and at four walk moments. Both retained the body. Images alone cannot explain this loss.

### Can the mesh follow six drawings without a sculpt?

**Theory, partly.** Give a fresh Medium maker an existing mesh and six calibrated orthographic views of the intended mesh. Withhold target geometry and seven test cameras. Use the same contour fitter on a development bison and two unseen subjects. Supplied pixel disagreement fell from 388 to 156, 1,956 to 1,946 and 86 to 26. On the other views it went from 682 to 493, 801 to 754 and 438 to 441. Whole-file vertex RMS improved slightly only on the bison. A perfect start and a correct mesh with one camera three degrees off both stayed unchanged.

**Limit.** The supplied views came from the answer. Opposite silhouettes repeat the same constraint. All projections shared a rasterizer. Known vertex correspondence provided a separate check. The trial supports using overlays for broad shape and locating edits. It does not show that independently generated drawings can agree, or that correcting the outline alone recovers a hidden feature.

### Can a part be right on its own and wrong in place?

**Theory, partly.** A comparison between two stages can separate a change to a part from a change to its placement. A part can turn around its own center without moving the center. An image can miss an attachment entirely. The idea of checking local distances comes from [Mariani et al.](https://academic.oup.com/bioinformatics/article/29/21/2722/195896). [Predicted aligned error](https://www.ebi.ac.uk/training/online/courses/alphafold/inputs-and-outputs/evaluating-alphafolds-predicted-structures-using-confidence-scores/pae-a-measure-of-global-confidence-in-alphafold-predictions/) suggests keeping track of which part you lined up first. Here both shapes are available, so the measurements describe actual differences. They give no estimated confidence.

**Test.** A maker supplied 40 coded derivatives of four archived subjects. The plan, checks and predictions were frozen before opening the answers. There were 28 changes, including shifts, turns, dents and missing parts, and 12 controls with rigid motion, surface-preserving triangle splits or both. Registered depth from ten views flagged 19 changes. Labelled centers, moments, area and extents flagged and localized 22. Together they flagged 25. Neither flagged a control. Before registration 20 cases left the frame and remained unmeasured. Replaying the screen and assembly comparisons reproduced all 80 records.

**Cheaper alternatives after opening the key.** A center check using the same 0.1% of object diagonal tolerance as the distance check, plus part inventory and registered depth, flagged the same 26 as pair distances plus inventory and depth. Both missed two dents. Changing triangle count or depth caught all 28 but also flagged eight harmless controls. Keep count as a cost measure. Four identity and four coordinate rounding checks were quiet in a separate follow-up.

**Limit.** Exact controls, shared part IDs and four subjects with the same fault template. The smaller changes were also moved as a group. We have no independent estimate for retopology. A directed table of errors measured while aligned on each reliable part helped explain a turned trim. It did not decide any case. An orientation cue fired on five turns and also one dent.

### Can the maker leave the UV sheet to the exporter?

**Theory, partly.** One definition of a material in the undeformed object can be the reference for a native shader, a texture bake or colors stored at vertices. Each representation loses different details. The file that a game can use depends on the runtime.

**Test.** The maker expressed one banded stone pattern as a function of position. In live Blender the UV-free shader followed an animated creature through two poses with unchanged rest coordinates. The 1,024-pixel bake gave mean absolute linear RGB differences of 0.0046 and 0.0045 from that shader on opaque pixels. Vertex colors gave 0.0556 and 0.0582 on those poses. A shell gave 0.0078 and 0.0254 respectively with the first repair. Colors at the vertices themselves were accurate to half an 8-bit step. Interpolation lost the detail. The vertex files were smaller. All four checked phases of a separate walk preserved identical geometry between the original and both initial texture sizes.

**Where resolution stopped helping.** One shell had 124 triangles covering 1.88% of its surface but zero UV area. From 256 to 2,048 pixels per side, mean error at the same points fell from 0.02443 to 0.00259 on the rest of the shell. On the collapsed area it stayed near 0.109 at all four sizes. The ten usual views and four cap-normal views missed it. One of 32 extra directions exposed it. That direction supplied a close-up for diagnosis.

**The tradeoff.** At 1,024 pixels, pushing other charts aside reduced the mean color error on both caps to 0.00205 but raised error on the rest by 18%. Using nine free rows gave 0.00943 on the caps with 18 additional vertices. All other triangles kept their UVs and base-level bilinear samples. At the first smaller mip level, 354 of 294,341 samples elsewhere changed. In the chosen close-up the first repair won locally and the second won on the full image. Which area matters is a separate decision.

**Limit.** The controls reused a known color function. The two repairs were developed on the one affected object. The retained tangents need rebuilding before use with a tangent-space normal map. There was no image synthesis, relighting, engine benchmark or artist preference test. The commercial quality target remains open.

### Can the correction between corners be fitted without adding triangles?

**Theory, partly.** Treat a surface correction as a field shared by neighboring triangles. Instead of snapping the corners to a target, measure discrepancies in both directions through the area of each face and distribute the correction to the three vertices by barycentric weight. Cap displacement by local edge length and back out excessive face distortion or new detected intersections between triangles with no shared vertex. Compare a single weighted average and a coupled ten-step solve from the same samples. The inspiration is [data transfer in multiphysics](https://doi.org/10.1002/nme.1147). There is no common refinement or conservation guarantee here.

**Test.** One medium maker developed the code on an earlier shell and animal. A separate medium maker prepared four more static Blender subjects. The code was frozen before being run on them. With the same 9,999 or 10,000 triangles from native Collapse, both methods improved the 95th percentile in both sampling directions by at least 5% on the bat, ride and shop. Neither did on the whale. Default nearest Shrinkwrap made both directions worse in all four. The one-pass master-to-copy gaps as percentages of longest span went from 0.0865 to 0.0716, 0.1371 to 0.1223, 0.2834 to 0.2596 and 0.2504 to 0.2482 on the whale. Each direction uses the median over three independent 20,000-point samples. Six previously unused cameras were checked separately.

**What a good average hid.** The whale's largest connected depth discrepancy grew from 95 to 100 samples under both fits, even while its overall unmatched hit count fell. The evidence supports offering a reversible trial alongside leaving the reduction alone. More iterations did not increase the number of subjects passing. A closer point on a thin surface can be on its opposite side.

**Scope.** The first pass included a large scenery slab in the whale. The same revised thin-backdrop rule was applied to all four before testing either fit. The live replays returned identical coordinates and indices for all eight fitted arrays. This is a geometry-only test on aggregate, unshaded, fixed meshes with no per-subject parameter changes. Endpoint checks leave adjacent overlaps and motion unverified. No UV, rig, runtime speed or perceived improvement follows. The previously used subjects were new to this fit. They are four subjects, not hundreds of thousands of independent results.

### What does a smaller surface gap cost at first contact?

**Theory, mixed.** A copy closer to its master should touch a probe in nearly the same place. Keep two signs. A surface can stop a moving object early or leave a gap on the other side of the intended contact. [Robotics](https://arxiv.org/abs/2602.23206) suggested changing the contact measurement. [Scanning probe microscopy](https://www.nist.gov/publications/algorithms-scanned-probe-microscope-image-simulation-surface-reconstruction-and-tip) and [machining](https://github.com/aewallin/opencamlib) suggested testing a tip with a real radius from outside.

**First test.** Place spheres on the positive normal side of 20,000 area-weighted master samples per seed and exclude centers already obstructed on that original. At the same centers measure how early or late the surface would be met after the change. Both sizes, 0.5% and 2% of span, showed a larger intrusion tail after the weighted fit on all four transfer subjects. Face orientation and occlusion could give that result without a reachable contact changing. The whale reduction alone contained 235 pairs of faces using the same three vertex IDs with opposite winding. A check against introducing a new fold does not fix an old one.

**Second test, after seeing the first.** Approach from six directions along straight lines with a sphere of radius 1% of span. Find first contact against faces, edges and corners of the actual triangles. Repeat on 48 by 48 and 96 by 96 paths per direction. For comparisons measured in a common set of hits, keep zeros in the opposite tail. On all four subjects at both grid densities the 95th percentile of absolute error fell while the early-contact tail rose. At 96 across, the early tail grew from 0.085% to 0.114% of span on the bat, 0.113% to 0.158% on the ride, 0.232% to 0.319% on the shopkeeper and 0.082% to 0.113% on the whale. The point control gave the same warning in 47 of 48 individual direction and density comparisons, compared with 48 of 48 for the ball. Use a cheap signed depth check first. Count paths added and lost separately.

**Limits.** Earlier contact may be desirable for a protective hull and wrong for a tight socket. The approach excludes the tool holder, friction, deformation, swept animation and task-specific tolerances. The same four assets supply all directions. The observation is a bias tradeoff. It is not evidence of a collision in a particular task.

### Can the same fit buy 10% fewer triangles?

**Test.** Borrow two questions from [video coding](https://arxiv.org/abs/2304.12852). At equal cost, how much error remains? At equal error, how much cost can go away? Use native Collapse at targets of 10,000 and 9,000 triangles on exactly the same four references. Keep the same fitting code, both directions and two sets of three independent sample seeds. Reuse the same six cameras. The second set checks numerical stability rather than supplying new views.

**Result, partly.** The smaller unfitted copies matched the two distance targets on none. With a single area-weighted step the bat and ride matched both sets. The shop passed the first and missed the second. The whale missed both. None passed every replacement check. The bat's reflected-direction error rose about 7%. The ride had 427 unmatched hits against 378. The absolute sphere criterion omitted the direction of contact. At a radius of 2% of span the smaller fitted bat's absolute error rose about 1%, while its intrusion tail rose about 40%. Three directions of ideal reflected rays at matched surface samples are a slope diagnostic. They do not measure smooth shading or a baked material.

**Cost.** The two proposed fits together took 28 to 41 seconds per 10,000-target case on the test CPU, compared with 0.03 to 0.08 seconds for the native nearest operation. The scopes differ. The timings include checking for some new intersections in the fitter. No game frame, rig, materials or new topology were tested. No general 10% saving follows.

### When a deterministic number describes an ambiguous match

**Finding.** Two traversal orders gave exactly the same nearest distance on all 20,000 sampled master positions per subject in one test. The chosen triangle ID changed at 23, 48, 93 and 392 samples. Many pairs shared an edge. Thus the returned normal, reflected ray and a label read from the nearest face could change. A sequential backend reproduced 18 inspection reports in separate processes. Keep the face-interior-only results as a sensitivity check. Repetition cannot supply a unique answer where the surface has none.

**Execution failure.** A single-triangle process test of the original fitting command twice exited with a segmentation fault in 40 trials after writing a candidate. The same test in a sequential backend finished 40 times. The site of the fault inside native code remains unknown. The new launcher stages results in a separate process and publishes only after successful completion. Treat the completion record, both arrays, their digests and a successful exit as different evidence.

**Follow-up.** A launcher with a fresh process, a sequential backend and publication after success completed 60 out of 60 synthetic invocations. On rerunning the eight real subject and budget cases, 13 of 16 mesh variants matched byte for byte. Only the whale differed. All changed coordinates belonged to vertices on triangles paired with the same three indices in opposite winding. This association does not isolate the cause of the native crash. A changed face assignment can matter even if its distance stays the same. A second sequential run matched both whale budgets exactly in Blender. The changed vertices did not alter the distance or budget decisions. One unmatched hit changed at each budget on the single-pass mesh.

### Can overlapping inspectors count what they missed?

**Theory, failed as a general assurance.** [Capture–recapture in software inspection](https://doi.org/10.1109/32.852741) suggests estimating the total number of problems from the overlap of two lists. On the four-subject panel the retrospective Chapman estimate from registered depth and center distances with inventory was 28.3 for 28 planted changes. It was 26.1 with the assembly diagnostic. On an earlier six-subject panel, six axial views and the ten views that included them estimated 32 for 42 known changes. A point-distance check with depth estimated 35.1 changes. Two related tests can share their blind spots. An asset with no single agreed list of defects is harder. Keep planted controls and untouched cases. There is no assurance that a clean run means nothing is left to find.

### Can one unfamiliar shape supply its own first template?

**Theory, partly.** Treat a template as a way to carry known locations between designs. The final surface may be built separately on each recipient. Start without a library by making a light copy of one complete example and attaching known points to its triangles. Compare with using an existing artist-built head where one is available.

**Test.** Freeze one fitting program before exposing any challenge subjects. The maker used local surface correspondences in both directions, a smooth displacement field from sparse landmarks, and stiffness relaxed over three stages. Independent makers provided the target files and the withheld locations. The operator ran nine principal pairs under four conditions and two unrelated pairs with no anchors. Thirty-eight runs finished. Inputs included 12 head or 10 organic paired landmarks, none, the same markers displaced by 1% of box diagonal, and a swapped pair. Thirty-four head and 36 organic sites stayed outside the fitting code. All 36 meshes in the nine clean comparisons passed live Blender geometry readback, including rejected fits.

**What transferred.** On the asymmetric head, median withheld-site error fell from 0.963% of target diagonal to 0.264% and its worst site was at 0.808%. On a different profile, the median landed at 0.764% but the throat missed by 6.814%. The archived donor retained all 18,120 face-corner UV addresses on each fit. An address can be unchanged while it rests over the wrong feature. The head targets share ancestry. The profile target is a subdivision of an existing light mesh and is an unusually favorable case for direct reduction.

**Cold start.** A maker designed a closed organic form with paired wings, eyes and ridges. Reduce the first specimen to 6,000 triangles and use it on two further designs. The median error at 36 unobserved sites fell from 5.57% to 1.73% and from 3.22% to 0.75%. The worst points still missed by 7.72% and 7.32%. The two relatives used different sampling and one used a different profile law. They share procedural detail functions and material coordinates. A separate QuadriFlow run requested 3,000 quads and produced 2,395. Its lower realized budget confounds the comparison.

**Where it failed.** The fitter itself recommended transfer on seven of nine clean pairs. None met every independent requirement for replacing the recipient geometry. The through-opening and the two unrelated pairs were sent to rebuild. A new fin left the topology counts unchanged and passed the fitter's own screen. The worst of five new positions was 30.90 mm from the forced fit, against 1.23 mm on the fresh reduction. These distances measure coverage of the target surface. They do not measure whether an agent understood the fin.

**A different use.** Project only the fitted locations onto the independently reduced recipient. On all seven compatible donor–target pairs this beat the median of transferring after rough alignment. A radial field using only landmarks and two simpler distance descriptors generally placed familiar features less accurately. The field beat the full fit on the fin variant's old locations. These comparisons reuse subjects and do not supply seven independent replications. The hybrid leaves the recipient's geometry untouched. It transfers points, not an automatic UV map, a rig, or proof that a feature is correct.

**Counterchecks.** Two unrelated closed shapes with the same Euler characteristic were rejected in both directions without anchors. On an added control fitting a reduction to itself, even an identical surface moved slightly, up to 0.63 mm on that fixture. On eleven pairs, using the reduced recipient during fitting instead of the dense one changed the projected median error by less than 0.09 percentage points. The largest errors still matter. On the added-fin target, projecting the existing points directly without any fit beat all the other methods on the old sites. That example left most of the old anatomy unchanged.

### Can a skeleton supply a template for a new family?

**Theory, mixed.** A sparse graph can define a branched shape before any stored example exists. A maker supplied a tree of 25 stations with radii. Blender Skin and subdivision generated one quad mesh. A different construction made dense masters from overlapping spheres, voxel remeshing and smoothing. Compare the graph donor with the first dense example reduced to the same budget. The new targets changed branch reach, bend and thickness.

**Why checking the input matters.** The default Skin donor had 76 intersecting triangle pairs around three forks despite being a connected closed volume. Global branch smoothing and two smoothing passes on the cage removed the detected overlaps. The first frozen study used 5,360 triangles. The corrected study used 5,344 for each reduced mesh. The three dense originals were identical. The operator performing the correction had no access to fit scores. Keep the two studies separate.

**Result.** The corrected graph gave closer geometry than bending the reduced first example, but a fresh reduction was closer still. On the two new designs the graph’s forward 95th percentile gaps were 0.136% and 0.119% of target diagonal, versus 0.230% and 0.216% from the first specimen, and 0.028% and 0.027% for the fresh reduction. For transferring the 51 supplied branch locations onto fresh geometry the order reversed between the donors. Median errors were 1.75% and 1.11% from the graph, versus 1.05% and 1.02% from the reduced first example. Without the eight paired anchors, both initializations derived directly from the graph and their corrected counterparts stalled on both variations. The fitted coordinates were identical to their starting values.

**Limits.** The designer supplied the graph and coordinate convention. Surface sites were defined by rays, not motion tracking. One ray on the first variation exited on the trunk instead of the expected branch. Excluding mismatched paths after the fact lowered one worst recorded error from 8.72% to 2.37% without rescuing the whole mesh. A repeated graph-derived label carries a convention and can still refer to the wrong surface.

### Does a rig transfer when the vertex numbers do?

**Test.** Pose the same fitted surface twice with the same joint. In one version weights follow the old vertex indices. In the other, recalculate weights from the intended target branches. Match the pose of the dense model at rest, 25 degrees and 55 degrees with Blender's Armature modifier. For the first variation at 55 degrees the fitted graph had 30 detected intersections under copied weights and zero after recalculation. Its forward gap fell from 0.210% to 0.140% of the rest diagonal. In the second variation the dense reference itself had 106 detected intersections at that angle. A still closer match to a broken reference does not earn acceptance.

**Scope.** The same analytic weight formula and known target pivot favor the recalculated arm. This is one controlled branch bend and two related subjects. Pose samples do not cover all intermediate frames, faces sharing a vertex or real anatomy.

### Can a new subject tell us where it bends?

**Test.** Strip all labels and design data from seven meshes. A separate maker thinned the largest filled volume on grids with 128 and 192 cells across the longest extent and compared compact graphs. The three related branching meshes retained the intended tree structure with five endpoints, three forks and no cycles. All four other meshes raised a warning. On a head, one resolution happened to produce the same counts as the intended tree, while the other gave 17 endpoints and 12 forks. The through-opening retained a cycle at both resolutions. One default voxelization process crashed. Two sequential replays completed and reproduced all thirteen earlier successful observations. These are consistency checks on one positive family and four contrast surfaces.

**Geometry failed.** On all three stable trees, estimated branch radii and a Skin mesh produced 24 to 101 disjoint overlapping triangle pairs. Fitting to the source left 32 to 115. Keep a clean surface available separately.

**Motion, partly.** Give the maker only the direction to bend and a known axis. Place the pivot at the nearest fork of the terminal branch farthest in positive X. Use the recovered tree to estimate weights on the independently reduced mesh and also on the original vertices for scoring. At 25 degrees, moving-point p95 errors on the two scored dense targets were 1.90% and 1.74% of diagonal against prescribed motion. A simple bounding-box rule gave 5.97% and 5.48%. On supposedly stationary points p95 was zero, but 121 and 33 vertices moved by more than 1% of the diagonal. The graph moved more stationary points than the box rule on the second subject. Three exported two-bone object libraries reproduced the recorded neutral and bent coordinates on reopening.

**Limit.** The reference and estimated weight laws both use distances to line segments. The advantage over a weak control does not prove the rig is good or that unrelated families work. A graph can be useful for proposing a joint while being a poor choice of surface. The body structure, geometry, material addresses, weights and movement each need a check at the place they are used.

### Can a relit set stand in for a light stage?

**Failed.** One picture of a statue whose true shape was held back went to an image generator with a matte ball, a chrome ball and a grey card in the frame, asking for the same picture under each of eight single hard lights. The ball looked like one clean light in seven of the eight answers. Its light differed from the statue's by 17° to 29°. Two halves of the set agreed on the fine surface at 0.29 and 0.11, where real pictures agree at about 0.8, and the solved surface was no better than the starting shape. Each relit picture invents its own fine surface, and a calibration object in the frame grades only itself. One subject, one generator.

### Which single edits of one picture hold up?

**Holds for two rendered subjects.** The generator was asked for one change at a time to a lit picture.

| Edit | A plain statue | A bust with dark skin, curls and painted wrinkles |
|---|---|---|
| Paint removed, light kept (plain grey) | 0.95 against the true plain-grey picture | 0.81 |
| Light removed (flat colour) | 1 % of the shading left | 39 % left |
| A painted direction map | Follows the true surface at 0.5 to 0.9 by feature size | Cut the error by about a quarter |
| Relit | 0.57 to 0.70 | Not tried |
| Two changes in one request | 0.30 | Not tried |

Starting from a blurred copy of the true shape, median surface error fell from 24.9° to 16.8° on the statue with the plain-grey edit and the painted map together. One physically correct light gave the same solver 16.9°, and two gave 13.4°. On the bust it fell from 26.6° to 18.9°, and the painted map did most of that. Solving from the bust's shading alone made it worse, 31.9°, because paint, cast shadows and overlapping curls break what that solver assumes. Asked for plain grey, the generator also sculpted the bust's painted wrinkles, which scores as an error against a master whose face is smooth. Both inputs were renders, with one run per request.

### Does a plain-grey edit grade a shape better than the picture it came from?

**Failed as first reported.** At the shape stage there is no master to compare with, only a design picture. Candidate shapes were rendered in plain grey and scored against the generator's plain-grey edit of the lit picture: the master, three rough remeshes, one stretched by 5 % and, for the bust, five game copies. They fell in nearly the true order: 0.95 overall, 0.99 for fine relief and 1.00 for outline on the bust, and 1.00, 1.00 and 0.90 on the statue. A second agent then scored the same candidates against the lit picture with no edit at all. It ranked them as well: 0.96, 0.99 and 0.88, and 1.00 three times. These candidates differ so much that any picture of the subject sorts them.

- **What the edit added was the outline.** Taken from the edit it shared 0.93 with the true outline on the bust. Taken from the unedited picture it shared 0.34.
- **It is fragile at fine scale.** Moving the edited picture by one pixel changed which game copy won on fine relief. Moved by two, a game copy beat the master.
- **It is no absolute reference.** A perfect shape read 0.21 against the edit and 0.016 against the truth.

A test that would count needs candidates that agree from the front and differ when turned, relit or moved, or that differ exactly where paint would mislead.

### Which half of a tilt does a painted direction map carry?

**Holds on one subject. The second was refused.** The generator paints directions as colours, and what came back was graded only where the surface faces right or up. The other half came back as thin hard crescents. Read as it came, the median error against the held-back truth was 22.8° on the statue and 24.7° on the bust.

- **Asking in words for the other half failed.** The answer was hard-edged crescents, and a ball of known shape in the frame read at −0.24 against what it should have shown.
- **Flipping the picture about its diagonal worked.** The same request, sent with the picture transposed, puts what faced down and left where the generator grades, with the light still coming from the upper left. Both halves together read 19.7° on the statue. The generator's safety filter refused the flipped bust, and the refusal was left to stand.
- **A legend in the picture worked about as well.** A sphere showing the true colour for every direction was painted into the input, and the answer was read through a straight-line fit to a ball of known shape: 19.3° and 20.5°. The two readings averaged gave 17.9° on the statue.
- **A correction curve did not transfer.** A curve for how far the painted map leans, fitted on one subject, was wrong on the other and could reverse a comparison. It was dropped.

### How much depth survives adding up surface directions?

**Holds.** Heights added up from the painted directions followed the true heights at 0.95 on the statue and 0.59 on the bust, and reached about half and about a third of the true depth. A second agent added up the true directions themselves and recovered 59 % and 61 %. The loss is at every edge where one thing passes in front of another, since a direction says nothing about how far the nearer thing stands off. The first master built this way was an eighth as deep as it was tall. Better directions cannot repair that. The distance between parts has to come from a separate reading.

### Can painted distance place the parts?

**Holds for whole parts on these subjects, which narrows the earlier result.** [An earlier study](#what-an-image-generator-can-be-trusted-with) found a generated depth picture little better than chance at telling which of two nearby spots is nearer. Asked for a picture in which brightness means nearness, the generator's answer followed the true depth at 0.82 on the statue and 0.87 on the bust, and 0.80 and 0.88 by rank. A second agent measured its scale: depth per unit of brightness was 0.379 and 0.373 of the picture's width, within 2 % of each other.

It was then used for one thing only: where each named part sits and how it leans, from a robust plane through that part's pixels, and only when it orders the parts the way the maker stated them. On three new creatures it ordered them at 0.79 to 0.90 and implied 265 to 290 pixels of depth where the added-up relief held 42 to 69. Two known subjects and one generator stand behind the scale, and it has to be measured again whenever the generator changes.

### Where should the light be read from?

**Holds for these subjects.** Fitted to the painted directions, the light pointed 68° away from where a second agent measured it, and from the wrong side. One creature's own organ pipes, read under that light, followed a true cylinder at only 0.45, where 1.00 is a perfect match. A limb is round in section whatever anyone painted. So the maker states which parts are limbs, a program gives each the shape of a round swelling, the light is fitted to the plain-grey picture over those parts alone, and over limbs the painted directions give way to that shape. This arrived in the same build as four other changes, which together took one creature's brightness agreement with its design from 0.78 to 0.86, so its own share is unmeasured. It depends on the stated limbs being round.

### Can programs build a master from one design picture and a stated list of parts?

**Holds from the design's camera. Fails when turned.** Three body-horror creatures were built from the one line "The thing that grew in the organ loft". No point, proportion or depth was typed. An agent wrote the design prompts, relayed picture requests and stated one short list for each creature: what its parts are called, which is in front of which, whether each is a limb, a solid or a thin sheet, and optionally which part it sits on and how far it runs on behind the parts in front. One creature's list is eight lines. Programs did the rest.

| Step | What it is made from |
|---|---|
| Outline | The generator's plain-grey and flat-colour edits of the design |
| Parts | The generator's flat-colour diagram, painted to the stated list |
| Light | The limbs alone, taken as round |
| Surface | Two readings of the painted directions, averaged and added up, with limbs taken as round |
| Fine relief | What the plain-grey picture's own light and shade still asks for under that light |
| Depth between parts | Painted distance, at the measured scale |
| What is hidden | Each part runs on behind those in front, stretched from what shows, with its own colours carried across the edge |
| Dark cavities | A hole in the front outline that the rear outline covers is a pit with a dark floor |
| Back | A generated rear view through the same edits, on whatever surface is rearmost |
| Colour | Hue from the design, lightness from the flat-colour edit, and a fine layer for light and shade the shape leaves out |

| Creature | Master triangles, parts | Outline shared with the design | Brightness follows the design | Fine light and shade | In plain grey | Depth as a share of height |
|---|---|---|---|---|---|---|
| An organist of arms and pipes | 3,199,220 in 9 | 0.991 | 0.90 | 0.91 | 0.70 | 0.26 |
| A bellows with a ring of mouths | 3,544,840 in 7 | 0.995 | 0.88 | 0.92 | 0.83 | 0.31 |
| A choir of heads | 2,360,456 in 6 | 0.992 | 0.90 | 0.92 | 0.79 | 0.19 |

Each number compares a render of the master from the design's own camera, under two lamps fitted to the design, with the design picture, where 1.00 is identical. Colour is stored on the points, with no UV map and no texture. One creature went from 0.71 to 0.90 over six builds.

**What fails.** Turned 45° or more, each reads as a relief given depth: parts are slabs with stretched sides, and one creature's tall pipes are a single flat slab because they touch in the picture and were swollen as one. In plain grey the fine relief is soft, since hands, keys and faces are carried by colour more than by shape. The colour's fine layer was taken from one light and will not move under another. The back is the rear picture laid on parts that came from the front, and it shows where the two views disagree. Parts are kinds, not individuals: "arms" is one part, where movement needs each arm, finger and key. Nothing was compared with any other image-to-3D tool, and every scale here was read from one version of one generator.

### What may move when two parts share the same pixels?

**A rule that failed, and its repair.** Neighbouring parts share a ring one pixel wide so that no gap opens between them. A step that pushed the farther part back wherever two parts shared pixels therefore cut a groove along every join. The dark floor of every cavity pushed the visible surfaces round it back to its own depth: 14,513 visible samples displaced, and 1,031 edges on one creature's arms with a jump of more than 50 pixel widths, the largest about 374 mm on a figure 2 m tall. None of it showed from the design's camera, where every number was at its best. A second agent found it by replaying the pressure on the finished file.

With the rule "only a hidden stretch gives way, and a part is never moved where it shows", the displaced visible samples fell to zero. 1,013 jumps remained where hidden stretches began, and a side view still saw them, so cavity floors were then laid on whatever part runs on behind them, like a shadow. That last change had not been examined again when this was written.

### What does a reviewer who did not make it find at each stage?

**Holds for this build.** Every stage of the three creatures went to someone who had not made it and was asked only for errors: a second agent on another model family, fresh reviewers on a smaller model at medium effort, a frozen examiner with cameras and lamps nobody had tuned for, and the person who asked for the work. A fresh review took about a minute.

- **Forty-four findings.** Thirty-two were checked, real and acted on. Twelve were still open.
- **Four changed the method.** Lopsided pipes led to the picture flipped about its diagonal. "Melted fingers" led to reading the light from the limbs. A depth measurement led to placing parts by painted distance. The pressure replay led to the rule about hidden stretches.
- **The maker's own numbers found none of them.** Every change after the first build came from a reviewer or from a check against a known shape. The maker's numbers were all taken from the design's camera, and they were at their best while the turned views were at their worst.
- **One error only the maker could catch.** A helper file named like a standard library module silently broke two of three final runs. A failing step has to stop the chain.

### Can thin cut-out shells carry a ragged master under 10,000 triangles?

**Partly.** Each part became a regular net over its front and its back. The outline was carried by cut-out in the colour texture, so torn cloth, small holes and thin strands cost no triangles. Fine relief went into a normal map, and the mapping was a projection, where a point's place in the picture is its place in the texture and nothing is unwrapped.

| Creature | Triangles | Front, against its master | From behind | Turned 25° | Edge-on, master left bare |
|---|---|---|---|---|---|
| The organist | 9,892 | 0.96 | 0.99 | 0.81 | 20 % |
| The bellows | 9,452 | 0.94 | 0.94 | 0.83 | 17 % |
| The choir | 9,196 | 0.97 | 0.97 | 0.78 | 13 % |

On an earlier build of the organist, a frozen examiner with sixteen cameras and lamps compared it with the plugin's exporter.

| Copy | Triangles | Outline shared | Master left bare | Grey differs | Direction differs |
|---|---|---|---|---|---|
| Cut-out shells | 9,484 | 0.936 | 3.2 % | 0.110 | 20.3° |
| The exporter, asked for 10,000 | 27,739 | 0.966 | 3.0 % | 0.053 | 11.9° |
| The exporter's second level | 12,473 | 0.946 | 4.9 % | 0.082 | 20.0° |
| The exporter's third level | 4,149 | 0.895 | 9.5 % | 0.122 | 26.7° |

The exporter made the better copy at nearly three times the triangles it was asked for, on a master of nine parts. Inside the budget the shells beat its 4,149-triangle level on every reading and matched its 12,473-triangle level. They pay for it in texture, two pictures of 4,096 pixels, and edge-on they fail, because a shell has no side. A budget was met here. The lowest count that still holds was not looked for.

### Does a skin survive reduction, or only what it was for?

**Holds once.** A second agent bound a skeleton and three clips to one creature's master and to its game copy, with ten finger-on-key contacts required in each. Carrying the master's skin weights across to the copy kept five of the ten. Solving the same contacts again on the copy's own triangles kept all ten. The requirement survived the reduction and its implementation did not. One creature, and neither file passed that agent's full examination: triangles still crossed, and a jaw moved through a chest in one clip.

### Can a medium-effort worker make a creature with the programs alone?

**Holds once, with the same failure when turned.** A worker on a smaller reasoning budget was given a new one-line brief, "Something that used to keep bees", a one-page runbook and the programs, and nothing else from the three creatures above. It wrote three designs and chose one, a living beehive bound in braided hair with six legs and a pair of human hands. It made all 27 picture requests with no failure and no refusal, stated a list of eight parts, and asked for the rear view again because the first one kept the forward-facing palms. The programs then ran on its work unchanged.

| | The worker's creature | The three made by the lead |
|---|---|---|
| Outline shared with the design | 0.991 | 0.991 to 0.995 |
| Brightness follows the design | 0.84 | 0.88 to 0.90 |
| Fine light and shade | 0.86 | 0.91 to 0.92 |
| Depth as a share of height | 0.33 | 0.19 to 0.31 |
| Game copy against its master, front | 0.97 at 9,300 triangles | 0.94 to 0.97 |

From the front, the back and at 45° it is the creature in the picture. From the side the hive, which should be as deep as it is wide, is a thin slab, and the drop of honey hangs loose beside it. So the programs carried a worker with less reasoning to the place they carried the lead, and the failure is in the method and not in who runs it. One worker, one brief. Two things in the runbook had to be guessed: whether a limit of three or four sentences covered the fixed ending of each design prompt, and where to keep the first answers when a round was asked again.

### How low can the triangle count go without losing the asset?

**No certified minimum yet.** This study was run and written by the second agent, on another model family, against the first agent's master and game copy.

**Decision.** Minimize the triangle count of a delivered level of detail subject to stated quality, behavior and runtime requirements. The reference must already be acceptable for that use. An exact copy of a defect still fails the design. Specify the visible scale, camera, expected lighting and required movements. Preserve each important feature and physical attachment. Compare the complete file after import, including the worst local error and adverse views. Keep draw calls, texture memory, shader time and vertex cost within their own budgets. Missing evidence stays unassessed. A lower triangle count alone cannot earn a quality grade.

#### A static part-by-part search

A two-metre creature combined organ pipes, arms, keyboards, bellows and a torn cloak. Its master contained nine vertex-colored parts and 6,671,304 triangles. Godot 4.8 generated progressively smaller triangle index sets for each part, using a 60-degree normal merge setting. The [Godot ImporterMesh interface](https://docs.godotengine.org/en/stable/classes/class_importermesh.html) exposes these alternatives. The exported candidates used the source positions, normals and vertex colors at the retained indices. No texture or new material was added.

There is an inexpensive exact test for a finite family. First require each part to pass in isolation, even where other parts normally hide it. Find the cheapest passing level of each part. The sum is a lower bound for any assembly subject to those same requirements. If that particular assembly also passes, the lower bound is attained. If the assembly fails, search the alternatives or leave the minimum unresolved. The argument requires independent per-part choices and additive triangle counts. It does not apply directly to fusing objects, replacing geometry with maps or changing the rig. Isolation can disallow useful simplification of permanently hidden geometry.

The test used square images at 320 and 1,254 pixels, an orthographic width of about 2.013 metres, eight turns at 45-degree intervals, two elevated or lowered views and two opposing diffuse lights. Each pixel had four samples. At each view the sum of absolute coverage changes had to stay within 2% of the summed maximum coverage. Each pixel at least half covered needed a corresponding pixel within a three-by-three neighborhood in both directions. For each light and channel, mean absolute display error on the union could not exceed 3 levels of 255. The mean in every 16-pixel square had to stay within 12 levels. These were experimental limits chosen in advance. [Godot's screen-space LOD settings](https://docs.godotengine.org/en/stable/tutorials/3d/mesh_lod.html) illustrate why viewing scale matters. They do not establish these thresholds as universal perceptual limits.

The isolated checks reduced 58,169,180,160 possible combinations to individual level tests and an assembled check. Every cheaper level of each selected part failed at least one fitting view. The assembled candidates also passed twelve withheld orientations, including near-profile and elevated views. Removing a central keyboard strip or tinting it red failed at both scales. Reopening and rebuilding the two files reproduced identical bytes.

| Frame width | Fewest triangles in this family passing the software test | Worst held assembled 16-pixel-square error of 255 | Godot follow-up |
|---|---:|---:|---|
| 320 px | 2,852,218 | 7.77 | Worst local difference 18.91 |
| 1,254 px | 3,368,746 | 7.59 | One view reached a foreground mean of 3.09 |

The follow-up used five actual engine views at each scale, a colored background, the imported material and a separate lighting setup. Foreground was estimated from pixels different from the background. This did not repeat the entire software test. The discrepancies rule out claiming engine acceptance from software success alone. The source also had floating pipes and inadequate depth. These static fidelity results apply to one input family. They cannot establish recommended budgets.

#### A different minimum for the game file

The existing 9,892-triangle game mesh represented the same creature with paired front and back nets and two 4,096-square textures. A cutout texture decides which fragments survive. Some triangles lie entirely outside the painted material. They can be candidates for removal, but a face invisible at full texture resolution may appear in a filtered distance level. The [glTF mask rule](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html) retains equality at the cutoff.

For the restricted operation of deleting whole faces, preserve every face with even one potentially visible material point. Freeze positions, UV coordinates, texture data, material and filtering. For each triangle at each level, maximize bilinearly interpolated alpha over its UV domain. Test texel centers inside the triangle. Split each edge where it crosses the texel grid. Alpha on each segment is quadratic, so evaluate the endpoints and any interior maximum. The remaining cell boundaries are linear and the bilinear function has no strict interior maximum. Trilinear interpolation blends adjacent levels, so it cannot exceed the larger of their two maxima at a given point. For example, a bilinear field x times y restricted to the triangle x ≥ 0, y ≥ 0, x + y ≤ 1 has zero at all three corners but reaches 0.25 at the midpoint of the sloping edge. Corner tests alone can discard visible material.

In this study the cutoff was 0.5, and both mip chains had thirteen levels including the base. They were explicitly generated in Godot, once with ordinary filtering and once with its [alpha-coverage preservation option](https://docs.godotengine.org/en/stable/classes/class_image.html#class-image-method-generate-mipmaps). The shader test was measured separately from the mathematical maximum on the stored texels.

| Filter requirement | Faces removable | Faces required |
|---|---:|---:|
| Base texture alone | 606 | 9,286 |
| Ordinary mip chain | 428 | 9,464 |
| Both tested mip chains | 252 | 9,640 |

The 9,464-face copy passed the sampled appearance checks, yet 176 removed faces could cross the cutoff under coverage preservation. One cloth triangle reached at most 0.488 with the ordinary chain and 0.748 with coverage preservation. The 9,640-face file passed the appearance limits in 48 comparisons across two sizes, two lights, six new views and the two filter policies. The 9,286-face file failed the preserved-coverage test. A control with a hole cut into the keyboard failed both.

The 9,640 result is a minimum only under this face-preservation definition and these two explicit mip chains. Occlusion, different UV layouts, different samplers, GPU precision, image compression or reauthoring geometry can change the answer. One discarded face was within 0.00013 of the cutoff. Reimporting can change derived data such as tangents. Repeated renders of the unchanged original differed at a few pixels. The test establishes bounded differences. Repeated images can differ even for the same file. The file saved only 1,508 bytes and no new frame-time claim was tested.

Finally, even treating every 9,640-face triangle as opaque, 18,139 of 132,006 side rays through ordinary master surfaces missed all game geometry. The original already missed 17,863 such rays. Filtering out invisible faces changes this optimistic bound even if the rendered image holds. Neither file reproduced the master's profile. A lower-cost representation must first supply the missing side surfaces and meaningful physical connections. No release-quality minimum or animated equivalence was established.

### Can painted distance say how round a solid is?

**Holds on one creature, at a small cost from the front.** A master solved from one front picture was a slab from the side, and two causes were found.

- **The swelling stopped short.** The round swelling given to limbs and to the back of every solid was solved by plain sweeps, which need as many passes as a part's half-width squared. Stopped at 400, they left a wide part a cone a fifth as deep as it was wide. Solved small first and carried up one size at a time, a disc of radius 250 comes out 179 high at its middle, against 177 for a true dome.
- **A solid's front was only the added-up relief,** which [reaches a half to a third of a true depth](#how-much-depth-survives-adding-up-surface-directions).

Painted distance is poor between nearby spots and good across a whole part, and a part's broad form is exactly that. So for each part stated to be a solid, the broad form was blended from the solved one toward a round swelling in five steps. The step kept was the least that came within 5 % of the best fit to painted distance once a plane was taken out, and none at all unless it beat the solved surface by 15 %. On the hive of the beehive creature, what was left between the surface and its painted distance fell from 36 pixels to 23 at half a swelling and rose to 30 at a full one, so it took half. Its depth went from 0.21 of its own width to 0.57, and from the side it reads as a body where it had read as a slab. No solid of the organist earned any rounding by that rule.

Two things failed on the way. Choosing the blend by how well the shaded surface matched the plain-grey picture always chose no change, because the surface had already been fitted to that picture. And rounding a part without the parts that sit on it left those in grooves: braids on the hive threw dark ledges, and agreement with the design from the front fell from 0.84 to 0.63, then came back to 0.81 once attached parts rode out on the part they sit on, still below where it began. One creature, no held-back side picture, and a seam shows where front meets back.

### Restoring depth without losing a reference view

**An independent check of the study above, by the second agent, from the exported files.**

A creature made from the brief “Something that used to keep bees” had a hive for a torso. Two defects made it look thin. A broad swelling calculation converged too slowly on wide masks. Integrating surface directions also underestimated broad relief. The revised solver first solves small versions of the mask, scales up and refines. It then tries adding 0%, 25%, 50%, 75% and 100% of the missing broad swelling to a solid. It subtracts a fitted plane before scoring against painted distance. It chooses the smallest share within 5% of the lowest residual, and adds nothing unless that best residual improves on zero swelling by at least 15%. These are design choices for an experiment.

A numerical control separates solver convergence from the choice of shape. For a disk of radius R with zero boundary values, the equation −Δu = 2 has the radial solution u = (R² − r²)/2. Taking the square root gives a center height of R/√2. At R = 250, the rebuilt solver returned 178.47 pixels against 176.78 predicted. This checks the chosen dome calculation. A hemisphere of that radius would have center height 250. Agreement with the differential equation cannot identify the physical depth of an unseen object.

On the hive, the residual fell from 35.70 pixels for the original surface to 22.81 at half swelling, and rose to 30.27 at full swelling. The reported peak thickness-to-width ratio rose from around 0.21 to 0.57, and the exported triangles confirmed a widest front-ray depth range of 622.73 mm across a width of 1,086.05 mm. Most of the body is thinner. The median occupied front-ray range was 361.97 mm and the 95th percentile 570.56 mm. The entire front-to-rear bounding-box extent was 668.64 mm. These three measures answer different questions.

A first attempt to round the body left its attachments behind. Overall front-view brightness correlation with the design fell from approximately 0.84 to 0.629, and moving the attached features with the host displacement before applying their own offsets recovered 0.807, where the old baseline is supported by a saved JPEG comparison, about 0.843 on remeasurement. On matching raw renders of the two rounded attempts, local mouth correlation rose from 0.396 to 0.831 and braid correlation from 0.132 to 0.760, though the lighting fit and the bake also changed, so the recovery belongs to the combined workflow. The correlation is a measure of agreement with the input under the fitted lighting. It is not an independent depth reference.

The hive alone covered 229,640 sampled rays from the side. Filling each occupied row from its first to last hit would have produced 229,970, overstating coverage by 330. In the whole creature the hive supplied the first visible surface on 156,634 of 295,715 rays. There was no hit on a hive triangle with the earlier severe depth-edge flag. A one-grid-step jump test becomes less sensitive after fine voxel remeshing. The profile still showed a seam along the braids. The result supports fuller geometry with substantial recovery of the reference view. It leaves the intended physical depth uncertain.

### Backing color, closed rims and profile fitting

**No certified game copy yet.** Run and written by the second agent.

When an apparent cavity already has a surface behind it, store the dark color on that surface. At native grid resolution consider each cell independently. A part can support the cell only when all four corners exist on that part. At each exposed corner select the closest eligible surface. Adjacent cells may use different owners at the same image position. At a native vertex the interpolation coefficient on that vertex is one. Repeated targets agree, making direct color assignment an exact least-squares solution there. A later remesh changes the problem and may need a new fit on the actual triangles.

On the earlier organ creature only 13 floor cells lacked backing. A mask revision increased that to 2,230 of 13,865 cells. On the hive creature 1,283 of 1,535 cells lacked backing. A fallback grouped the unsupported cells, assigned locally flat depth and chose the depth maximizing complete edge contact with neighboring walls. It covered exactly the missing cells on both native grids, with an edge contact for each of 85 and 21 connected groups respectively. These patches remained separate surfaces. They were not welded and some extended beyond their neighbors. A native contact check cannot certify a later coarse mesh, remesh or moving joint.

The game-copy experiment used eight ordinary parts of the organ creature with the separate artificial floor excluded. A front and a back with the same triangulation and strictly positive thickness can be connected by two triangles per boundary edge. The mesh builder simplified mask contours, sampled interiors, triangulated in the picture plane and removed pinches. It kept the two sides paired. The fitter then used only isolated silhouettes at 55°, 90° and 125°. On each horizontal scanline it projected the triangles to intervals, took their union, matched left and right ends to like-facing reference boundaries and distributed each residual back to the two endpoint vertices by interpolation. Eight bounded depth updates held the front projection fixed, prevented each pair from crossing its original midplane and added no triangles.

On a second organ-creature rebuild the same 11,464 triangles improved from 90.92% to 96.42% side silhouette intersection over union. Missing side hits fell from 13,360 to 2,904 of 171,214 and extra hits rose from 2,411 to 3,342. With four samples per pixel, the sum of absolute coverage differences divided by summed maximum coverage improved on all four withheld views.

| Angle | Closed, before fitting | Closed, after fitting | Fitted, with rim faces removed |
|---|---:|---:|---:|
| 20° | 4.27% | 3.99% | 4.02% |
| 79° | 8.43% | 4.93% | 6.62% |
| 122° | 6.71% | 3.68% | 4.31% |
| 158° | 4.35% | 4.18% | 4.24% |

Removing the 3,228 rim faces controls for the benefit of genuine side surfaces after fitting. The numerically larger gain came from fitting. Six projected color and normal charts per part were packed into one pair of 4,096-square maps for the textured copies. A 9,940-triangle candidate reached 96.07% side overlap, and an 8,884-triangle candidate reached 95.65%. Neither preserved the required local details. Even the 26,336-triangle candidate exceeded the 2% coverage limit on every withheld view. After welding identical positions across texture seams, every tested closed candidate had balanced edges and single-cycle vertex fans. The 11,464-triangle candidate still had 24 disconnected shells, a pipe bank at least 20 mm away from the rest and a head face passing through the chest. A closed component, a connected assembly, an accurate silhouette and a faithful material each need their own checks. No release minimum was established.

One rendering control matters when comparing textured copies to vertex-colored masters. In Godot 4.8's Compatibility renderer under the same lamps, flat 0.18 linear gray panels produced mean displayed channel values of 165.7 through a material factor and 165.3 through an sRGB texture, versus 80.4 through imported vertex color. Converting the vertex colors in memory for this specific display path raised that reading to 163.2, and the [glTF specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html) defines vertex color as a linear multiplier, and [Godot's material documentation](https://docs.godotengine.org/en/stable/classes/class_basematerial3d.html#class-basematerial3d-property-vertex-color-is-srgb) limits the renderer support for its vertex color conversion option. Keep the portable file standard and calibrate the actual receiving path before attributing a brightness mismatch to geometry or paint. The corrected comparison still failed the strict color and local error tests.

A subsequent solver assigned dark colors at supported pixels and dilated only the unsupported pixel mask. This removed the extreme jumps in the residual floor. It still left 27 and three native cells open and double-covered six and 37 on the two subjects. Recomputing the missing cells from four-corner support and packing exactly those cells into separate sheet masks closed these gaps without changing any ordinary part. Such tests apply before remeshing. The patches require a separate physical attachment check.

## What the combined evidence supports

### A decision with the measurements left in

On one previously unseen bat reduction with 10,000 triangles, the larger direction of the two p95 gaps was 0.0867% of span. A single surface-weighted pass lowered it to 0.0723%. A 9,000-triangle version with that pass reached 0.0807%. It appears to buy a tenth of the triangles. Yet the reflected-direction result worsened by about 7% compared with the unmodified 10,000-triangle reference reduction. For a tangent sphere with a radius of 2% of span, the absolute error rose by less than 2% across both seed sets while the intrusion tail rose by about 40%. A team specifying a mating clearance has a different decision than one displaying a distant matte object.

In a separate experiment with no supplied skeleton, the brief supplied the branch direction, rotation axis and angle. A simple rule placed the pivot from the bounding box and the furthest point along the requested axis. Another placed it at the fork next to that tip on the recovered graph. At a 25-degree bend the latter cut moving-point p95 by about 68% on both scored subjects. Replacing the inferred pivot alone with the known pivot reduced the two errors to 1.53% and 1.54% of the diagonal. Replacing the weights alone reduced them to 1.43% and 0.55%. Those substitutions are diagnostic access to a known answer. Both errors matter. The two examples share a design and both laws use distance to line segments. No automatic inference of action intent, motion range or unfamiliar anatomy was demonstrated.

### Choose a representation by the failure it prevents

The strongest result is about separation of concerns. An inferred branch graph predicted a useful joint even when the mesh grown around that graph intersected itself. Fitting a donor projected familiar features better than a rough alignment while losing a new fin. Color sampled in undeformed coordinates stayed attached through two poses. Storing that same color at vertices blurred the detail between them. There is no common winner across those questions.

| Decision | Starting comparison | Evidence that should reverse it |
|---|---|---|
| Keep the sculpt as a source | Preserve it. Make a lighter copy and bake the detail that only changes shading | A feature changes outline, contact, self-shadow or the motion of a fold at intended distance |
| Replace a reduction with a fitted copy | Keep plain reduction available alongside a limited area-weighted correction | A protected gap vanishes, a feature is missing, a face turns over or a held pose gets worse |
| Reuse an earlier subject | Transfer named locations to a fresh recipient and review the uncertain ones | The part did not exist on the donor, markers disagree, or the fit crosses between sheets |
| Increase texture size | Compare the same points at two sizes before spending the budget | Local error plateaus, previously hidden UVs collapse or more image detail cannot explain different views |
| Give a maker another tool | Check that it returns information the maker cannot cheaply obtain and that the maker acts on it | Better tool output leaves equivalent or worse saved assets after matching time and attempt count |
| Replace the engine | Identify the missing operation, observation or execution guarantee and test that component | A native operation plus a useful measurement solves the same problem with less integration risk |

### A master from pictures, as far as it goes

An image generator's single edits of one picture can be read as measurements once each has been scored on a subject whose truth is held back, and the scales last only as long as that version of the generator. A shape known beforehand beat a painted one: a limb stated to be round gave the light that the painted directions got wrong. Directions give relief and never the distance between parts, which needs a reading of its own. What a maker states in a few lines, the parts, their order and their kind, was enough for programs to do the rest, for a lead and for a worker with less reasoning. And a number taken from the design's camera cannot see the failure that mattered most, a model that is a slab from the side. The examiner needs cameras the maker never used.

### The most useful negative controls

- A pair of images can agree because the second was conditioned on the first. Produce a deliberate disagreement, then observe which source the process follows.
- A reused template can fit a smooth area while features slide sideways. Withhold labelled points and include one intentionally incompatible body plan.
- A reconstruction can win on shared pixels by deleting surfaces. Count missing and added coverage separately.
- A rapid inspection can seem more successful because it skipped hard cases. Reconcile expected and observed case identities before adding up outcomes. In a replay, omitting one of six camera observations lowered the measured count from 427 to 371 and would have reversed a comparison with 378. The complete data were present.
- A default that looks harmless can erase a feature smaller than the sample spacing. Include variations both below and above the intended display scale. Where a violation is forbidden, count it even if it affects one point.

### How to challenge a traditional step

Start with what the step buys. For a UV map it may be a stable surface address and compatibility with a renderer. For a rig it may be an editable set of controls. For retopology it may be deformation and a bounded runtime cost. Keep that requirement fixed across a conventional method, a different representation and an omission control. The free choice is how to meet the requirement. An omitted authoring step may reappear as compilation, transfer, storage, runtime work or review effort.

A decisive test changes one assumption at a time. For a character, compare a shared template, a generated graph, a fresh reduction and a local transfer with the same motion target and total time. For a machine, compare a triangle solution to an assembly whose joints preserve their travel. For a landscape, compare patches, height fields and explicit geometry where the player can see under an overhang. Include a distant shot where the more elaborate representation should lose on cost. These comparisons are proposals.

### What remains unknown

The strongest current demonstrations use controlled families or one-off recovery. No trial in this record establishes reliable superiority to a specialized character system or a commercial generator. A claim that a method helps less capable agents needs a measured change in their completed work on independent subjects. Repeatedly improving the same example can teach a mechanism but cannot answer that question.

## Failure catalogue

These are failed uses under particular conditions. A different source of evidence, representation or resource budget may change the outcome.

| Idea | Why the trial failed |
|---|---|
| Bending a finished model until its outline matches a picture | Overlap rose from 72–81 % to 85–93 % while feet flattened, chins wrinkled and eyes went oval. The score rose as the model got worse |
| Merging views drawn separately | They're three slightly different things, 1 to 3 % apart, and merging breaks on the difference |
| Pasting a design picture onto a body as paint | Buckles land on legs and a second face lands on the nose wherever one part hangs in front of another |
| Asking for six or four views in one picture | Each view is a different sculpture |
| Averaging several paintings of fine detail | Fine detail shifts a little in each, so the average is blur |
| Working out the camera from an outline alone | Too many cameras give the same outline |
| Guessing which object is the studio floor | Failed three times. Have the maker name it |
| A single "percent of detail that survived" | It reads as precise and steers work towards the number |
| Carving the shape from a turntable's outlines | Hollows fill in, and thin parts vanish with a little wobble. Use the clip as a ruler |
| A small local judge of taste | None beat "the busier picture wins" on our rankings |
| A set of relit pictures as a light stage | Each relit picture invents its own fine surface. Two halves of the set agreed at 0.29 and 0.11 |
| Asking in words for the other half of a direction map | Hard crescents came back and a known ball read at −0.24, where flipping the picture about its diagonal got the missing half |
| Reading the light from painted directions | It pointed 68° off, from the wrong side. Read it from parts stated to be round |
| A correction curve for a painted map, fitted on one subject | Wrong on the next subject, where it could reverse a comparison |
| Pushing the farther part back wherever two parts share pixels | Grooves along every join, and visible surfaces pushed back by up to 374 mm. Only a hidden stretch may give way |
| Judging a master from its design's camera alone | Every number was at its best while the side view was a slab |

## Open experiments

The questions below retain the original motivation and proposed falsifiers. Later studies have tested parts of several proposals. The open question is whether the mechanism transfers to different subjects, tools, agents and delivery conditions.

**References and information**

[The solid that gets interviewed](#the-solid-that-gets-interviewed) · [Every source is a witness](#every-source-is-a-witness) · [Give every picture an exam](#give-every-picture-an-exam) · [Ask where the explanations differ](#ask-where-the-explanations-differ) · [Exact things stay exact](#exact-things-stay-exact) · [Every answer leaves a handle](#every-answer-leaves-a-handle) · [Blame](#blame) · [Show the change, not the scene](#show-the-change-not-the-scene) · [Say what it knows](#say-what-it-knows)

**Representation and preservation**

[Which part of the model should get the next triangle?](#which-part-of-the-model-should-get-the-next-triangle) · [Keep the design apart from the delivery](#keep-the-design-apart-from-the-delivery) · [A conversion that reports what it lost](#a-conversion-that-reports-what-it-lost) · [Keep the feature through a change of mesh](#keep-the-feature-through-a-change-of-mesh) · [Find what the build left out before fitting it](#find-what-the-build-left-out-before-fitting-it) · [Fit the surface that a triangle actually draws](#fit-the-surface-that-a-triangle-actually-draws) · [Fit a checked template, then test what the landmarks still mean](#fit-a-checked-template-then-test-what-the-landmarks-still-mean) · [Spend the error where a change is allowed](#spend-the-error-where-a-change-is-allowed) · [A template can carry locations without supplying the final mesh](#a-template-can-carry-locations-without-supplying-the-final-mesh) · [Can we learn only the parts worth keeping?](#can-we-learn-only-the-parts-worth-keeping)

**Testing and repair**

[Choose the next measurement for the edit](#choose-the-next-measurement-for-the-edit) · [Can a maker recover the contact without being given it?](#can-a-maker-recover-the-contact-without-being-given-it) · [Check the checks](#check-the-checks) · [Can a feature have its own tolerance?](#can-a-feature-have-its-own-tolerance) · [Does the next view change a repair?](#does-the-next-view-change-a-repair) · [Does a reversible native edit help a maker?](#does-a-reversible-native-edit-help-a-maker) · [Which loss should the maker repair first?](#which-loss-should-the-maker-repair-first) · [Can the same report serve a maker and an independent reviewer?](#can-the-same-report-serve-a-maker-and-an-independent-reviewer) · [Would the same finger still fit, and would the same light still catch?](#would-the-same-finger-still-fit-and-would-the-same-light-still-catch)

### Which part of the model should get the next triangle?

**Open.** Combine [the measured colour limit](#how-much-can-a-larger-sheet-buy) with the pixels where a whole part goes missing. Where different views of one point demand conflicting colours, try preserving a real fold or separating the occluding surfaces. Where the required colour stays steady, try fitting the texture first. Keep the same total triangle count. Return triangle or UV locations, camera and pose to the maker, so an inspection tool can show the actual loss.

**Test that could sink it.** Compare the existing reducer, a separate conventional bake per level and a reducer that spends triangles on the recurring errors. Freeze the procedure, then score on unrelated cameras, poses and models. If the same budget does no better than a new bake alone, or improves average colour while losing an opening or breaking contact, discard the allocation method. Include a case where a larger texture really is the better answer. [Adaptive surface refinement](https://openaccess.thecvf.com/content/ICCV2023/papers/Tang_Delicate_Textured_Mesh_Recovery_from_NeRF_via_Adaptive_Surface_Refinement_ICCV_2023_paper.pdf) is related work on changing a mesh where projection errors remain.

### The solid that gets interviewed

A generator can propose appearance. A geometry engine can measure its own representation, with errors from numerical precision, projection and sampling. Today an agent stands between them, retyping one into the other, and the detail dies there.

So let them talk directly. One solid exists from the first minute. The engine photographs it and asks a question that has a visible answer. "What does this look like from over there?" "The same, with the bag taken off?" "The same, lit from below?" The generator answers with a picture. The engine compares it with what it knows, believes the parts that fit, moves what has to move, and asks again where it knows least.

**The difference is the data.** A single picture says little about shape. Two pictures of the same thing with one change between them say a great deal, because everything that stayed put is a ruler for what moved.

**The kind of question hints at the kind of fault.** Ask the same question of the generator and of the model. Disagreement tells us where to look. The camera, the generator's change and the model can each be at fault, so settle it with a fact none of them was fitted to. A turn exposes depth. A pose exposes joints and weights. A lamp exposes slopes. Taking something off exposes layers. Opening the exported file exposes the export.

**What would sink it.** A hard-edged machine and an odd-limbed creature come out no closer than the starting method when judged blind as grey shapes.

### Every source is a witness

Words, a photo, several photos, a video, a sound, a scan and a half-finished model can all start the same solid or correct it, alone or together. Each is believed on what that kind of witness can know.

| Source | Can say | Can't say by itself |
|---|---|---|
| Words | What it is, what it's for, what must be there | Shape, beyond what the words fix |
| One picture | What one side looks like, to the dot across | How deep anything is |
| Several real photos | Depth, where the same feature can be found in two taken far enough apart | Anything hidden in all of them |
| Video | Depth when the camera travels, timing, what moves together | Depth when the camera only swivels |
| Sound | When something strikes, opens or speaks | Where, or what it looks like |
| An existing model | Exact shape | Whether that shape is what was wanted |

A witness is strongest when it proposes something testable, such as "these points travel together" or "the foot lands here". Then the engine can check what else that would mean.

**What would sink it.** Adding a second source makes results worse more often than better, because conflicts get averaged and not resolved.

### Give every picture an exam

Put something known into each request, such as a ball in the corner, a part that's already settled or a feature held back from the fit. Grade the answer by how well it treats the known thing, then believe the rest that far. Astronomers do this with a laser star made to correct for the air.

The same exam decides what each generator may be trusted with. A better one passes more of it and gets asked more, with no change to the method. That's the plan for models that don't exist yet.

**What would sink it.** Answers that pass on the known part and are wrong beside it. A second face on the back of a head passed on the rim and failed everywhere else, so the exam has to cover the area being asked about. A ball in the corner grades how the colours were read and says nothing about the cheek.

### Ask where the explanations differ

When two shapes explain every picture so far, more pictures from the same place settle nothing. Keep both, and find the cheapest view or movement in which they'd look different. A flat and a deep face part company in profile. A hinge and a ball joint part company on a second axis.

**What would sink it.** Picking the next question this way needs as many questions as walking round in even steps.

### Exact things stay exact

A barrel is a cylinder and a bolt repeats six times. Once an agent has said what a thing is, the pictures only have to say how big it is and where it sits. Grown forms come from pictures, made forms come from descriptions, and both live in the same solid.

**What would sink it.** Agents name the wrong kind of form often enough that repairing it costs more than sculpting would have.

### Every answer leaves a handle

Ask for the arm raised and the answer should leave a joint behind. Ask for the bag removed and it should leave a switch. Ask for older and it should leave a dial. Control then grows out of the questions that shaped the thing, and rigging stops being a separate job at the end.

A pose picture alone can't supply the joint, as the trials show. So the engine moves the solid within what its lengths and contacts allow, and the picture chooses among the results. Contact can do part of the work. Touching isn't enough, as the trials show. A grip should be judged by whether it holds, by pushing the object the ways it will be pushed in use.

**What would sink it.** Controls found this way do worse than standard ones on movements nobody asked about.

### Blame

Every place on the surface remembers which picture or instruction put it there and what has happened to it since. When the game file loses the nostrils, the engine replays the history, finds the first step where they went and sends the fault there. Programmers trace a line of code to the change that wrote it in the same way.

To test a pipeline before trusting it, send a small known change through all of it and see where the change dies.

### Show the change, not the scene

Every edit should answer with a small close-up of what changed, beside what it was, and nothing else. For choices of taste, show two and ask which is better, the way an eye test works. Models that watch video get a short loop. Others get the few frames that matter. The engine watches every frame itself.

**What would sink it.** Agents shown only the change miss damage elsewhere more often than agents shown the whole thing, and the saving doesn't pay for it.

### Say what it knows

Most tools for agents hand over pictures, because people need pictures. An engine holds the shape itself. It can say that this ring fits that crown, that these twelve rivets are a set and the ninth sits 7 mm deeper, or that nothing holds the lantern. Agents reason well about facts like these and badly about spots in a picture, so words may do more than any view. They cost less, and they reach a model that can't see. Pictures stay for what words can't settle, such as a likeness or a mood.

When something must be shown, show one plain view and say what else can be asked for, such as distances, a slice or the same place from another side.

**What would sink it.** Given finished models with a few parts knocked out of place, agents who get the facts in words find and mend no more of them than agents with plain Blender. Or the list of oddities in a healthy model is so long that nobody reads it.

### Keep the design apart from the delivery

Two failures look alike in a finished file. Either the editable original never matched the idea, or the game file lost what was good about it. Score both from the same cameras every time. When both are off, change the design. When only the delivery is off, change the conversion. A perfect copy of a mediocre sculpt is still mediocre.

**What would sink it.** Judges separate the two no better than they do from the delivered file alone.

### A conversion that reports what it lost

Measure every step from sculpt to game file against the sculpt: rays that miss before baking, pixels tilted inward after it, shading under lights nobody tuned and outlines from cameras nobody chose. Refuse a step that breaks a limit set beforehand. Further on, let the computer choose for each region whether a feature lives in triangles, a normal map or nothing at all.

**What would sink it.** On real pairs the numbers don't move where a person sees a difference, or choosing per region comes no closer than reducing and baking at the same budget.

### Keep the feature through a change of mesh

One way to start is a light, rigged surface with the sculpt built up in layers. Another starts with a dense source and fits a new surface to it. Both need a way to find the same eyelid, contact edge or hole after a change. Give that feature a label on the editable source. Carry it to the UV layout and each mesh level. A useful test sends distinguishable marks down to the game version and back, including the two sides of a narrow gap in a moving pose. The trial on connected pieces in [Trials](#can-the-best-whole-picture-lose-the-eyes) shows why whole-image error alone is unsafe.

When the result differs, try changing one cause at a time on copies. Restoring the original maps, normals, geometry or weights gives stronger evidence than guessing the cause from a highlight. Measure the combined change too. Show the maker where a requested feature got worse, with the original beside it and a short loop when the defect moves.

**What would sink it.** If marks cross between lips, fingers or cloth layers, the correspondence is unsafe there. If retaining the important regions costs more visible damage elsewhere than a simpler bend-aware reduction at matched cost, keep the simpler method. Compare the quality of the first design against the request separately from how well it survives conversion.

**Precedents.** [Budgeted detail selection](https://gfx.cs.princeton.edu/pubs/Funkhouser_1993_ADA/index.php), [joint geometry and shading optimization](https://research.nvidia.com/labs/rtr/publication/hasselgren2021diffmodeling/) and [different geometry and skin weights per MetaHuman level](https://dev.epicgames.com/documentation/en-us/metahuman/metahuman-dna-rig-definition-and-rig-operation).

### Choose the next measurement for the edit

Name the feature, the controls that could move it and the things that must stay put. On copies, nudge those controls. Choose a pair of observations that separates the explanations still possible. For a seam this might be two angles. For a painted dent versus a real dent it might be the same camera with two lamps. For a moving foot it might be two frames with the floor held still. Try a bounded correction and keep an unused view, light or pose to challenge it.

**What would sink it.** At equal reference and render cost, two ordinary pictures or an artist's named views recover as many seeded faults from independent references with no more damage to healthy features. Test unchanged assets too. A method that moves a correct part because the drawing has a different lens is unsafe. The first controlled rigid shifts are in [the trials](#two-useful-views-can-put-a-part-back).

### Find what the build left out before fitting it

Compare the user's stated requirements to a list of parts and relationships in the build. Keep extra ideas from an optional concept picture separate. A better camera cannot reveal a room the builder never made. If a dense reconstruction has the likeness and an editable model has the correct moving pieces, try fitting the named pieces to that surface while protecting eyes, contacts and seams. Check an angle neither method saw.

**What would sink it.** The comparison demands decorations the user never asked for, misses required relationships, or improves silhouette while damaging the face, motion or style. Compare to an unassisted build with the same request, references, budget and presentation.

### Can a maker recover the contact without being given it?

_Current evidence._ A related eye-patch test succeeded within one family. Transfer to unfamiliar topologies remains open.

The moving eye trial gave both makers an ordered lid edge, the corners and a closed shape. Remove one source of help at a time. First keep the same mesh and ask a fresh maker to find the edge and its two corners. Then change the loops and ask for the same movement. Mark only the contact the design requires. Validate against independent landmarks, held poses and relit renders. Keep the original eye beside the result. Use an undamaged copy too.

**What would sink it.** A method closes the wrong edges, changes the eye shape, cannot protect the lash attachments through a change of mesh or needs a hand-drawn correction for each new topology. Test the cost of selecting the landmarks separately from solving the motion.

### Check the checks

Plant known faults in good models and count what each check catches and how often it complains about healthy ones. Keep only the checks that earn their place, including ones written from the request alone.

**What would sink it.** Detectors only ever catch the fault they were written from.

### Can a feature have its own tolerance?

Borrow the way a machinist checks the seat of a bearing separately from the outside of the housing. Declare which small features matter to the action or intended view before reducing the mesh. Use a whole-object screen and a separate measurement of motion or relief at those features. Keep unapproved design sketches distinct from evidence of what the requester wanted.

**What would sink it.** On new subjects at equal review time, plain fixed views catch as many functional defects and prompt as few needless repairs. A close check that merely punishes relief successfully moved to a normal map needs a different measurement.

### Does the next view change a repair?

Use the measured location of a discrepancy to propose one view of the affected patch and another of its attachment. Compare advice from the fixed front and two oblique cameras with that view choice. Keep independent cameras, poses and costs for the later decision.

**What would sink it.** At equal inspection cost, makers only improve the suggested views, damage neighbouring features or do no better than with fixed views.

### Does a reversible native edit help a maker?

Give two groups the same native Blender operations and the same time. One also gets a preview that preserves the original, shows the largest surface change between vertices and identifies new contacts. Reserve separate cameras and motion samples for the final comparison. Record whether a rejected edit saved damage or prevented a good change.

**What would sink it.** Under the same budgets the preview slows the maker or makes them avoid useful edits, with no improvement in the saved assets. A tool that can only reject changes is particularly vulnerable to this.

### Which loss should the maker repair first?

_Current evidence._ The resolution study exposed two collapsed patches. The predictive value of a plateau across unseen materials remains open.

For each stage retain a source, an independent way to observe it and the runtime cost. For a bake with a known color function, sample the same surface points at increasing texture sizes. Flag regions that improve more slowly than matched controls. Then inspect the UV area, visibility and filtering footprint before proposing a change. An observed plateau alone cannot identify the cause. The inspiration is [checking a known solution under grid refinement](https://www.osti.gov/biblio/759450). A different choice of what the model needs to preserve can change the preferred repair.

**What would sink it.** Clean high-frequency surfaces plateau as often as broken ones, constant colors conceal most faults, or a cheaper direct chart test makes equally good repair choices. Compare on unused assets and at unseen mip levels and poses. Count harm to regions that were sound.

### Can the same report serve a maker and an independent reviewer?

Give each row a subject and a condition and each column one representation. Keep missing results visible. Let the maker see a diagnostic camera aimed at a measured loss. Preserve separate untouched subjects, poses and views for a final review. Compare how often makers use the result to choose a useful intervention with equal time, the same operations and a fixed-view alternative.

**What would sink it.** The matrix increases inspection cost without improving the delivered variants, changes the answer when the columns are permuted, or rewards a visible fix that damages a region outside the displayed view.

### Fit the surface that a triangle actually draws

_Current evidence._ The fixed-triangle trial above found a gain on three subjects out of four, with a contact tradeoff. The remaining test is whether a constrained edit can keep that gain while preserving an independently specified gap.

In a coupled simulation, a quantity has to cross two meshes with different edges. [Jiao and Heath](https://doi.org/10.1002/nme.1147) integrate what the elements represent. Try a related change after simplification. Ask for the correction at points inside the faces in both directions. Distribute each correction among its three corners by barycentric weight, then let neighboring corners share the work. Compare that solve with a single weighted pass, default nearest Shrinkwrap and leaving the reduction alone. [Earlier mesh optimization](https://hhoppe.com/proj/meshopt/) already treats fitting as an optimization problem. The question is which observations and safeguards make the operation reusable by a maker.

**What would sink it.** It improves only the samples that supplied the correction, makes an invalid contact, or a single weighted pass does just as well. If a ridge is absent from the available edges, test [feature-aware collapse](https://arxiv.org/abs/2605.14029) before investing in a more elaborate final fit.

### Would the same finger still fit, and would the same light still catch?

_Current evidence._ Static measurements now exist for both questions. A moving, task-specific contact and a relit material remain open.

[Robotic tactile exploration](https://arxiv.org/abs/2602.23206) uses different modes of contact. In digital art, preserve a set of sphere centers that just touch the master and measure both the lost clearance and the gaps opened by the game copy. A shifted surface can still have the right average distance. [Optical inspection](https://pubmed.ncbi.nlm.nih.gov/41842263/) suggests a complementary test. Look at what happens to a reflected pattern when the surface moves. Separate this from the question of the final material.

**What would sink it.** The measurements never change a decision compared with simpler face-normal or two-way distance checks, or their extra alarms are dominated by hidden backs, ambiguous nearest sheets, unattainable probe positions or intended shading. Only static evidence is available until a moving contact is checked throughout its path.

### Fit a checked template, then test what the landmarks still mean

_Current evidence._ The later fit study supported location proposals in related designs and rejected automatic replacement. The comparison of a supervised maker against an unaided maker on new families remains open.

[Body scan fitting](https://grail.cs.washington.edu/projects/digital-human/pub/allen03space.pdf) schedules trust in landmarks, dense data and smoothness. [MetaHuman's identity solve](https://dev.epicgames.com/documentation/en-us/metahuman/from-mesh) accepts a target of another topology and fits its template. The [template input route](https://dev.epicgames.com/documentation/en-us/metahuman/from-template-mesh) depends on whether individual loops still represent the right anatomical feature. That distinction is useful when deciding how much an agent should author. A project-owned template could supply loops, labels, UVs and attachment candidates. The target supplies the individual shape. Weight inheritance, UV distortion and pose behavior need independent checks.

**Test.** For one family, compare a reduced sculpt, automated nonrigid registration and a fit supervised by a weaker maker at equal triangle budget. Give the supervisor colored feature overlays, disagreement between plausible fits and the ability to reject bad matches. Compare automatic landmark proposals from [Diff3F](https://arxiv.org/abs/2311.17024) or [SGSoft](https://openaccess.thecvf.com/content/CVPR2026/papers/Yoon_SGSoft_Learning_Fused_Semantic-Geometric_Features_for_3D_Shape_Correspondence_via_CVPR_2026_paper.pdf) against a simple landmark baseline. Hold out labelled features, poses and a distinct source family. Test a target with an incompatible or extra part. A second template copied from the first supplies little independent evidence. [Atlas fusion](https://pubmed.ncbi.nlm.nih.gov/22732662/) and [weather forecast ensembles](https://journals.ametsoc.org/view/journals/mwre/126/12/1520-0493_1998_126_3292_trbesa_2.0.co_2.xml) give reasons to check that disagreement predicts actual error before using it for inspection priority.

**What would sink it.** A close fit moves the eyelid loop onto the cheek, erases an intentional exaggeration, accepts a mismatched part count or saves no total repair time. Templates may fit one family and fail for unrelated shapes. For mechanisms, test typed joints between named parts as in [Procedura](https://arxiv.org/abs/2608.26238). Terrain calls for a different representation.

### Spend the error where a change is allowed

An outward error and an inward one can have the same size. Ask which side needs to stay clear. For a lid, preserve the contact band while spending more deviation on the underside away from the hinge. For a distant figure, cartographers' practice of enlarging an important symbol suggests exaggerating a thin strap at a lower level of detail. Such a result could score worse by exact distance and work better in a recognition test. This remains a hypothesis.

**What would sink it.** At the same triangle and material budget a constrained fit adds no useful clearance through a full held-out movement, or exaggeration hurts recognition and temporal stability. A no-op, plain reduction, and correction with no protected areas belong in that comparison. A boundary constraint can consume degrees of freedom needed elsewhere.

### A template can carry locations without supplying the final mesh

[Partial functional correspondence](https://arxiv.org/abs/1506.05274) suggests learning which regions correspond at the same time as learning the mapping between them. First keep the new subject's own reduced geometry. Use a fitted donor to propose only the locations for which it supplies evidence. Show the proposed mark, where the projection landed, the local surface disagreement, and an explicit option for no counterpart. Leave a new fin or hole under the new subject's control. It is possible for every old label to pass while a new part has vanished.

**Test that could sink it.** Give a fresh maker a fixed number of chances to correct locations. Compare no suggestions, direct projection, sparse spatial interpolation, a fitted template and a local partial map. Test on separate source families. Include an unchanged surface, a sliding semantic boundary, an extra part and one that is meant to disappear. Reject an approach that increases total review effort or mistakes on critical features even if its median improves.

### Can we learn only the parts worth keeping?

Separate a reusable fork, eyelid loop, socket or contact strip from the surrounding mesh. [QuadLoom](https://arxiv.org/html/2612.09587) reports that nearly equal geometric errors can conceal very different loop structure. [Geometry Central](https://geometry-central.net/surface/intrinsic_triangulations/function_transfer/) describes transferring fields across triangulations of a shared domain. A transfer between unrelated shapes still needs a correspondence. Try saving a verified local region with a boundary, operating range, supported deformations and known exclusions. Keep the remainder of each new shape independent.

**What would sink it.** Joining a patch creates new intersections, visible seams or a pose failure that a fresh reduction avoids, or the cost of identifying and validating the boundary exceeds rebuilding it. A useful experiment should compare an isolated reusable patch with both a whole donor and a fresh local build under the same time and triangle limits.

### A solid as deep as it is wide

[A first trial](#can-painted-distance-say-how-round-a-solid-is) rounded one creature's body by what painted distance supports, and it reads as a body from the side. What it gained was judged by eye, because no side or corner picture was held back, and from the front it lost a little. The trial that would count holds back an oblique picture of a subject whose true shape is known, and scores the side it gains against the front it loses. Still open as well: the seam where front meets back, and whether the lean that painted distance gives a whole body is real.

### Each limb its own tube

Limbs that touch in the picture are swollen as one blob, so a rank of pipes is a single slab. Ask the image generator for a diagram in which every separate arm or pipe has a colour of its own, split the part by it, and give each piece its own swelling, its own place by painted distance and its own run behind what hides it. It fails if the pieces are not the same from one diagram to the next, or if a view turned 25° gains nothing.

### A side picture as evidence

A generated side view could not be scored, because both subjects with a held-back truth stand turned to the camera. Build a known subject that faces it squarely, score a generated side view against its true side, and only then let such a picture move a part.

### The lowest count that still holds

Game copies here were cut to a budget. The better question is how few triangles still look the same. [A first trial](#how-low-can-the-triangle-count-go-without-losing-the-asset) found two minima under narrow definitions and no certified one: the copy it started from has no sides, and its quality did not rise steadily with its triangles, so a search that halves a tolerance can throw the best candidate away. The next trial needs a representation that has sides and attachments first. Then minimize triangles with quality as the limit that cannot be broken, over kinds of representation as well as sizes, with tests that are shown to catch planted damage.

### Where the ideas were borrowed from

| Field | What it does | What we took |
|---|---|---|
| Surveying | Fixes a point from two known places and closes the loop to find drift | A feature seen from front and side is a whole place. Coming back round exposes error |
| Robotics | Fuses many poor depth views into one block of space | Weighted averaging into one solid |
| Film tracking | Works out where the camera was from its footage | Never trust the angle that was asked for |
| Astronomy | Corrects by a star of known shape | The ball in the corner |
| Radar | Uneven pulses, so false echoes never line up twice | Ask from uneven angles, so curls that look alike match only at their true depth |
| Sonar | Reads a wreck's height from its shadow | One hard, low lamp could measure how far a nose stands off a cheek. Untested, and it needs a block of known height in the picture |
| Optometry | "Better one, or two?" | Choices over descriptions for taste |
| Courts | Ask twice, and ask a witness only what they saw | Every source believed within its reach |
| Archaeology and surgery | Work by layers, and record each before disturbing it | Take parts off to find what lies under them |
| Electronics | Finds a weak signal by wiggling the input in a known way | Send a known change through and follow it |

## Reading and prior art

The studies above link sources at the point of use. These additional starting points explain the methods that preceded the experiments. External reports and project claims are distinct from the observations here.

- [The Bas-Relief Ambiguity](https://www.cs.columbia.edu/%7Ebelhumeur/conference/bas-relief97.pdf), Belhumeur, Kriegman and Yuille
- [KinectFusion](https://www.microsoft.com/en-us/research/publication/kinectfusion-real-time-dense-surface-mapping-tracking/), fusing many depth views into one implicit surface
- [BlenderArena](https://arxiv.org/html/2612.19785v1), agents in Blender through a server and through commands
- [Sculta](https://github.com/wrong-nebula/sculta), a small engine with a server for agents
- [CADTests](https://arxiv.org/html/2605.07807), checks written from the request and kept only if they catch broken copies
- [Claude's image accounting](https://platform.claude.com/docs/en/build-with-claude/vision) and [Gemini's video sampling](https://ai.google.dev/gemini-api/docs/video-understanding), for what a look or a loop costs
