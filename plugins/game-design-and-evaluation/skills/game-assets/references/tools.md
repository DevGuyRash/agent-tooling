# Tools

Every command of this skill, and what we've run into that other tools' own manuals don't say, or that's easy to miss. Try it out before you build on it, since programs change.

## The commands

They are in `scripts`, next to this folder. They open `.blend`, `.glb`, `.gltf`, `.fbx`, `.obj`, `.ply`, `.stl` and all kinds of `.usd`, whoever made the file. Wherever a command takes a model, a named `.py` script can build it in an empty Blender scene instead. Only run scripts and imports you trust, even with `--check`. For example, `show.py Before=old.blend After=new.py` compares two versions. `chair.py@HEAD~1` is the script as it was at that commit, or at any other branch, tag or hash, so `cuts.py chair.py@HEAD~1 chair.py` shows what your last edits did to the shape. The whole commit is laid out in a temporary folder and the script runs in there, so its imports and files are as old as it is. A path written out whole still leads to the files as they are now, and what was never committed isn't there. Scripts run in the folder you called the command from. For files beside the script, use its `__file__` path. If a driver uses a function defined by the script or a callback animates the model, bake that movement to keyframes before using commands that reopen a scene. Leave the scene open and avoid side effects such as overwriting a file. Name scripts directly each time, since folder searches skip them and saved pages cannot run them. With `--keep`, pictures of ordinary files can be reused across runs. A script can read changing inputs, so its pictures are taken anew. `--help` says the rest, and `run.py` says it when you give it nothing.

    python3 scripts/run.py build.py                                           a script of your own inside Blender, without its chatter, an error last
    python3 scripts/look.py thing.blend                                       every side and movement, and faults that a picture hides
    python3 scripts/look.py thing.blend --part jaw -o jaw/07                  one part alone, in its place and at its seams, and what's still unseen
    python3 scripts/look.py thing.blend --part jaw --join throat              that one seam first, with only the two in it
    python3 scripts/look.py thing.blend --part jaw --distance 2 --opacity .3  its neighbours and theirs, each named and coloured, as see-through as you like
    python3 scripts/look.py thing.blend --group Coat 'fur_*' --part Coat      many objects taken as one part, in this one command
    python3 scripts/look.py thing.blend --group Coat 'fur_*' --part knee --only Coat --reach .1
                                                                              a part with just its stretch of what covers it, and how that goes on past the edge
    python3 scripts/look.py thing.blend --seams                               what touches what, as a list and without pictures
    python3 scripts/look.py design.png                                        words for an image tool, to have the design's other sides drawn
    python3 scripts/sight.py points.txt -o measured.json                      where a picture was taken from, and real positions read off it
    python3 scripts/look.py thing.blend --view camera --beside design.png     the model laid over the picture
    python3 scripts/beside.py measured.json old.glb new.glb --near hub        one place in every picture from sight.py, and where each version parts from it
    python3 scripts/beside.py measured.json car.glb --trace shapes.json       a shape you traced in a picture against that part of the model: how many mm off, and which way
    python3 scripts/show.py Before=old.glb After=new.glb --near hand          two versions from the same places, whole and close up
    python3 scripts/cuts.py old.glb new.glb                                   what changed, cut through, from three sides and place by place
    python3 scripts/cuts.py old.glb new.glb --bare                            only the cuts. --stats prints the numbers and draws nothing
    python3 scripts/cuts.py a.glb b.glb c.glb --first --within 0 8 4 5 --stats gap   each against the first within 5 mm of (0, 8, 4)
    python3 scripts/cuts.py a.glb b.glb --only 0 8 4 5 --above .1 --stats     fail if anything outside that sphere changed by over 0.1 mm
    python3 scripts/cuts.py case.blend --between lid rim              where two parts touch, gape or run into each other, as a map and cut open
    python3 scripts/cuts.py a.glb b.glb c.glb --above .1                      where each step differs by over 0.1 mm and how much surface that covers
    python3 scripts/cuts.py old.glb new.glb --along handle --count 12         small cuts across it from end to end, and how far apart the versions are on each
    python3 scripts/cuts.py case.blend --part hinge                           a broad section of the hinge with its surroundings
    python3 scripts/cuts.py case.blend --plane z=12                           a level cut 12 mm above world zero
    python3 scripts/cuts.py case.blend --plane 1,0,1 --mark 0 8 4 --radius 5  a slanted cut through that point, 10 mm across
    python3 scripts/show.py thing.blend --inspect                             a film round it and up close, its best moments on numbered sheets
    python3 scripts/facts thing.blend                                         what can be measured of it, stage by stage
    python3 scripts/move.py thing.blend moves.json                            pivots, poses and contacts turned into movement
    python3 scripts/game.py thing.blend --name Thing                          a light copy for a game, checked against the original
    python3 scripts/film.py thing.glb --clip Walk -o walk.gif                 a film of it
    python3 scripts/show.py thing.glb -o thing.png                            the page to show people
    python3 scripts/worlds                                                    every place there is to stand a model in
    python3 scripts/worlds sand-sea thing.glb -o thing.blend                  one of them with the model in it, as a scene to go on with

They estimate how much of a part no view has shown, which says how much the cameras missed and not whether the work is good.

**The ground.** `show.py`, `look.py`, `facts`, `beside.py` and `cuts.py` leave out a bare floor or backdrop that's far larger than everything on it, in the pictures and in the numbers. Out of a game file they leave only a flat ground that lies under all the rest and reaches past it on every side. They name what they left out, and `--ground` keeps it. `--part`, `--seams` and the views from the file's own camera or from where you stand show a game file's ground as it is.

**Pages.** The page itself says what was left out as the ground as well. A saved page remembers `--ground` until `--no-ground`. The places it shows from close by are found by looking at the model: a face first, then wherever there's the most fine work. `--near` names your own. A part of the usual page that would show next to nothing stays away and says why, unless `--parts` names it.

**The sheet.** `look.py` stands every side of a model on one floor at one scale, with a ruler in metres, before the backdrop that hides the least of its edge. Each picture says underneath what it shows. The file also says so in a note called `Pictures`, a JSON list of `[x, y, wide, tall, what it shows]` in dots, for a program that wants to cut one out, and no two of them are called the same. `--bare` leaves only the pictures and their names, also with `--part`.

Several models stand under each other at one scale, each level from four sides and then from above and below. What they stand before is the same for all unless it would hide one of them.

**Cuts.** One to six files, in order, each optionally named as in `Before=old.glb`. The picture goes beside the last file as `new.cuts.png` or wherever `-o` says. They keep their world positions and sizes. What stayed is grey, what's new red and what's gone yellow. Each frame is its own ruler, and the sheet says how long its bars are. Behind the cut stands what's left of the newest version in white, seen from the cut side. The crossings along the two lines through the cross and the spaces between them are printed, which can be material or air. Faces flat in the plane are skipped.

For each successive pair, the command samples vertices, triangle centres and points spread by area in both directions and finds the nearest surface of the other file, even inside. This can miss changes between samples or find a different part nearby. It measures separation. A point may have travelled farther. By default the cut goes through the ends of the largest gap found and zooms in if the marks would hide it. A normal starting with a minus sign goes after the equals sign in `--plane=-1,0,1`. With `--part` it looks for long outlines on that part of the last model. `--plane` takes x, y, z or a normal, optionally followed by `=` and the signed distance from world zero in mm. `--mark` sets the position instead.

The whole model stands below from three sides, redder where its surface lies further from the version before, with the number of each place on it. A hollow number lies behind or inside. Then come the places that changed most, each cut through and enlarged, with a line across its gap. `--places` draws up to nine of them instead of three, or none with 0.

`--above .1` counts gaps over 0.1 mm in the colours and areas. The default is one millionth of the larger model’s longest dimension in each pair to allow for rounding. Export rounding can exceed this. This leaves the cut and peak measurement alone. Each triangle shares its area among its centre and the extra points sampled on it. The two versions have separate estimates in mm² and as a share of their own surface. Nearby samples in touching cubes a sixty-fourth of that longest dimension across count as one place, unless it holds several peaks that lie well apart. This can still join close edits or split one. The command lists the first 24 with their positions and areas, or every one with `--all-places`.

**Comparing steps with numbers alone.** With two or more files, use `--first` to compare the first file with each later one, including unchanged steps. Use `--within X Y Z R` for one place or `--only X Y Z R` to allow edits there and check everywhere else. Either works with successive pairs too. Give the centre and radius in world mm. The boundary belongs to the sphere. Each sample on either version counts where it starts, before grouping, and looks for the nearest surface anywhere on the other. Even a small sphere probes the nearest point to its centre on each surface it reaches. A pair missing the whole region is marked as such. If the sphere misses every model, check its centre and radius. Area percentages still refer to the whole side. A change that stays on the same surface can be invisible.

Use plain `--stats` or name any of `gap area places`. The peak includes distances below `--above`. Only `--only` makes a change stop a script. It reports every pair and exits 1 if any outside sample exceeds the threshold. Errors also give a nonzero exit. Check the outside counts before treating a failure as a change.

**Two parts of one file.** Give `--between` two object names. The page maps where they touch in grey, where they gape in yellow and where they run into each other in red, each stronger the further it goes. Below that it cuts both open, and shows the widest gap and the deepest overlap up close. `--bare` leaves out the words, and plain `--stats` prints the numbers and draws nothing. Add `--ground` if one was left out. Look along the world axis closest to the line between their bounding box centres, or use `--plane z` or `--plane 1,0,1` to choose the direction across the joint. A 129 by 129 grid covers the overlap of the projected bounds. Only lines hitting both parts count. If they miss, try a direction closer to perpendicular to the joint.

On each line the closest pair of crossings picks a point on the first part. Its gap is the distance to the nearest surface of the second, zero for penetration or within rounding. Name the part you want to check first, for example a sheet over a support. The median, 95th percentile and largest gap include those zeros. Contact counts lines without penetration within the printed allowance for close neighbours, so a small measurable gap can still count as touching. For closed parts the crossings mark alternating stretches of solid and air. The report gives the longest stretch of shared solid and, in either direction, the deepest sampled surface point inside the other part and its distance to the nearest surface there. A sheet can lie inside a solid but has no inside of its own. With two open parts only separation is measured. A gap alone cannot rule out a crossing. These estimates can miss narrow features, extra layers or grazing crossings. Open edges, overlapping shells and self-intersections can make the inside ambiguous. Try another direction to check a doubtful result.

## Which line made what

`lines.py build.py` runs your program, notes which of its lines makes which faces, and paints the model in one colour for each of them, above those lines of the program. `--at 812,640` names the line behind that dot of its picture, and every call on the way there. Give `--at` the same `--near`, `--line`, `--bare` and `--ground` as the picture had, since they change where things stand on it. Three numbers are a place in the model in metres, and a minus in front needs `--at=-.15,0,.2`. `--line 9` turns it round and shows everything that line 9 had a hand in.

Faces keep the line that made them through joins, modifiers and later edits. So a line that only moves, scales, bends or paints something isn't named. What an extrusion, an inset or a copy adds counts for the line that does it, with the line that made the original after it. What a modifier adds counts for the faces it grew from. One that puts other faces there, such as a remesh or a node tree, counts itself, and where several of those follow each other no line can be told. Calls are followed through the program's own files, those beside it or deeper, and what a library elsewhere does counts for the line that called it. A program that gathers corners in lists and builds one mesh of them at the end has only that last line to show.

At most eight colours are given out, to what covers the most surface. The model is shown from the two sides that show most of them, and with `--line` what lies behind something else shines through it, paler. `--stats` draws nothing and prints the largest 24 lines, each for itself. `--stats size` prints only how large each part is, and `triangles`, `surface` and `place` work the same way.

The program runs as it would by itself, only slower, and a file that it saves has nothing of this in it. This takes a Blender whose Python is 3.12 or newer, which 4.5 doesn't have, and a program, since a saved model doesn't know what made it.

## One place in several pictures

    python3 scripts/beside.py measured.json Before=old.glb After=new.glb --near hub,.15
    python3 scripts/beside.py measured.json car.blend --places details.txt --as lines -o rims.png
    python3 scripts/beside.py measured.json car.blend --near hub --as color,clay,lines --bare --pictures hub/
    python3 scripts/beside.py measured.json a.glb b.glb c.glb --as together,edges,difference --bare
    python3 scripts/beside.py measured.json car.blend --trace shapes.json

The JSON from `sight.py` brings the pictures, cameras and points. `hub,.15` shows 15 cm either side of the point in every view that frames it. A name can also be a part, material or weighted group in the first model. The versions share coordinates in metres. The camera stays put even when the object moves. A point behind another surface shows what covers it. What a model was photographed on stays out.

A places file holds one request per line, for example `hub,.15`, `0,-2,.7,.2` for X,Y,Z and radius, or `side,420,80,160,120,4` for a box in one view at four times the size. Box pixels count from that view’s top left, even on a larger sheet. The same box works with `--box`. `--contrast` stretches tones separately. `--light side=-1,2,1` puts the sun to the left, above and towards the viewer in that picture.

For each place the sheet shows the picture, the last version from the same camera, and the picture washed pale under the outline of each version. What only the model covers is red, what only the picture shows is yellow, and a line measures the widest gap that lies wholly in the frame. A frame is its own ruler, in mm at the depth of the place. For a box or a whole picture that's the middle depth of what the first version shows there, and in pixels if it shows nothing.

Median and p95 give the middle and 95th percentile of nearest outline distances pooled both ways within the crop, holes included. The outline comes from transparency or a guess at plain background, which can mistake shadows for edges and bright spots for holes. Light that's seen, such as a flame, belongs to it. Without a plain background there are no colours and no gaps, only the lines of the model over the picture. Millimetres assume the selected depth and the scale from `sight.py`. Distances use the displayed grid. Shrinking loses fine differences and enlarging adds no precision to the original marks.

`--as` says what to compare, and takes several at once:

| Look | The picture | The model |
| --- | --- | --- |
| `color` | as it is | as it is |
| `grey` | light and dark alone | the same |
| `clay` | light and dark alone | in grey clay, which leaves its form and the light on it |
| `mesh` | light and dark alone | in clay, with the lines of its triangles |
| `lines` | as it is, under the model's lines | its outline, the rim of whatever stands in front of another part of it, and strong changes of shade, which can also be paint or a shadow |
| `apart` | pale, under the rest | red where only the model is, yellow where only the picture has something, its outline and the widest gap |
| `over` | as it is, under the model | see-through, over the picture |
| `edges` | its own lines: edges, seams and borders of paint or shade | its own lines. Dark is where both run, yellow only the picture's, red only the model's |
| `together` | pale, under the rest | the outlines of up to six versions at once, each in a colour of its own |
| `levels` | its light in eight steps, with a line between them like the heights on a map | the same, so that a form that turns at another place shows |
| `direction` | short strokes along hair, grain, folds or brushed metal, where they're clear | the same strokes, dark where they run as in the picture, red where they run another way, yellow where only the picture has them, grey where only the model has |
| `distance` | how far away things are as `--depth` says | red where the model is nearer than that, yellow where it's farther |
| `difference` | not shown | mid grey where it's as light as the picture once both are exposed alike, lighter or darker where it's that. Hatched is where only one of them is, or neither |

On bare tiles the outline is cyan, the rim of a part in front is green and a change of shade is pink. On the full sheet the first two are dark and the last is red. Gaps are measured between the outlines, and for `edges` between the lines. The full sheet always has `color` and `apart`, unless it's of traced shapes alone, and bare tiles and saved pictures have those two unless `--as` says otherwise. The widest gap is the widest that ends inside the frame, so the 95th percentile can be larger.

**Which way its detail runs.** `--as direction` gives the angle between the two and the spot where most of it is off. A stroke has no root or tip, and plain or noisy places get none. With `--pictures` it also saves a map for your own script: red is the cosine of twice the angle and green its sine, each running from -1 to 1 as 0 to 1, and blue is how clear it is. Twice the angle, because a strand that runs up also runs down. Most hair shaders want a plain direction instead, so halve the angle and decide yourself which end is the root. For the way the edges of a mesh run, use the look `mesh`.

**How far away it is.** A picture alone holds no distances, but programs that guess them from one picture exist, and `--as distance --depth front=guessed.png` holds the model against such a guess. Near may be light or dark and the scale any, since the points from `sight.py` in that view settle it. That takes at least four of them, half of all that are in the view, that agree with each other and lie at clearly different distances. Otherwise the model itself settles it, which the sheet says, and then one wrong part shifts all the rest a little. The file is of the whole picture at any size. One of the view alone works where its shape or its exact size shows that. A guess is smooth and often wrong about thin things, backs and mirrors. Take it as a hint where to look, never as a measurement.

**A picture by itself.** `beside.py photo.png --box photo,420,80,160,120` enlarges a place without any model and puts the picture's own dots on the frame, to read places off for `--box`, `--trace` and `sight.py`. `--unit px` does that on any sheet, and `--as direction` works there too.

### Trace a shape and see how far off the model is

An outline says little about what lies inside it, such as an eye, a window or a badge. Trace that in the picture, in pixels from the view's top left, and name the part that it is:

    {"front": {"iris":   {"circle": [[412, 310], [438, 296], [455, 322]], "part": "Iris"},
               "window": {"area":   [[120, 88], [240, 92], [236, 170], [118, 166]], "snap": 8, "part": "Glass"},
               "badge":  {"inside": [350, 402], "near": 0.15, "part": "Badge"},
               "crease": {"line":   [[90, 200], [160, 214], [230, 209]], "snap": 6}}}

`circle` and `ellipse` are fitted to the places you give, three or more and five or more. `area` closes a line through them and `line` leaves it open. `snap` draws a rough one to the strongest edge within that many pixels. `inside` takes one place and finds the edge of whatever looks alike around it, and a higher `near` lets more colours count as alike.

The sheet shows your trace in yellow and the same part of each version in red, and says for example `2.7 mm further right, 0.5 mm higher, 6 % larger. Half within 0.1 mm, all within 1.2 once that's put right`. The first part is for moving and resizing it. What's left is a matter of its shape, and where that's another one altogether, it says so. The bold number is the widest gap as it stands. What only one of them has counts too. Where something stands in front of the part, that stretch of either edge isn't counted. If all of it is hidden, you get the numbers as if it weren't, and it says that it's hidden. `--as` adds other looks at the same place, and `--unit cm`, `m` or `in` gives all lengths in that. Without `part`, the nearest of the model's own lines are taken, which only works where nothing else runs close by.

A trace is as good as its places, so look at the picture with your line on it before you trust the numbers.

In `cuts.py`, what's solid in both versions is grey, what only the newer one has is red and what only the older one has is yellow. Anything that's open in both, such as a boot, is hollow and keeps only its line. Where a part is closed in one version and has an opening in the other, it's filled in both, and the command says how wide the opening is. The close-ups show the largest change of each thing first, so the rims and the wall of one hole don't take all of them. Its numbers are those of the list it prints. With `--plane`, `--mark` or `--part` a small cross marks where the crossings are counted. Several versions are compared one step at a time, also with `--bare`, and never all on top of each other.

`--along` cuts straight across a way through the model, at even distances and all at one scale. That's for anything long whose shape changes as it goes, such as a handle, a fender or a jaw. The way is a part's own, from end to end through its middle, or the places you give in mm as in `--along "0,0,5 40,0,8 60,10,8"`. The sheet has the cuts by number, a bar for each with how far apart the versions are on it, and where they run. With several versions, every step that changed something has its row. Each bar is the largest gap within that cut, and the command says when the largest change lies on none of them. `--stats along` prints that alone.

## Just what you need while you work

`cuts.py`, `beside.py` and `lines.py` draw a sheet that anybody can read. `--bare` leaves only the tiles and their measurements, close together, which is quicker to look at over and over. `beside.py` draws those 1,024 dots long, or as long as `--size` says. Many of them make a sheet that may get shrunk before an agent sees it, and `--pictures FOLDER` saves each tile as a file of its own at its full size. `--stats` draws nothing and prints the numbers. `cuts.py --stats gap places` prints only those, out of `gap`, `area`, `places`, `along`, `cut`, `spans` and `crossings`.

## Blender

[Blender](https://www.blender.org/download/) is free, and the commands of this skill work through it.

**Which device draws.** `run.py` selects a live Cycles card when a script starts, resets Blender or opens a saved file. Opening a file keeps its render engine. To ask for the processor in a script, set `bpy.context.scene.cycles.device = "CPU"` after the last load or reset. A script that calls Blender directly handles any error from that call. The library checks its own pictures and bakes and retries failed Cycles work on the processor.

`look.py`, `film.py`, `game.py`, `worlds` and `show.py` take `--engine cpu`. Without it, `look.py` and `film.py` try hardware EEVEE before Cycles. A card that can run Cycles can still work where EEVEE cannot open a graphics context. `show.py --check` reports the renderer and devices selected for the check. That alone cannot tell whether a render will succeed.

**A live connection.** Blender Lab has [a server of its own](https://projects.blender.org/lab/blender_mcp) that lets an agent see and work in an open Blender: pictures of the view or of the whole window, jumping to an object, lists of what's in the scene, Python, and a search through the manual and the Python reference. Blender has to be open and allowed online access, with the add-on on and its server started. If the connection is refused, one of these is missing. Whoever starts another agent has to pass the server on, because many are started without it.

**One Blender for each agent.** Two agents in the same window move each other's view and selection, so give each its own on a port of its own. Start it with `blender file.blend --python own.py`, where `own.py` holds this:

```python
import bpy
bpy.context.preferences.use_preferences_save = False
bpy.context.preferences.addons["bl_ext.lab_blender_org.mcp"].preferences.port = 9877
```

The add-on then starts there by itself after a few seconds, if starting by itself is on in its preferences and Blender is allowed online access. It wants Blender 5.1 or newer, while the commands work from 4.5 on. Without the second line, closing that Blender can write the other port into the person's own settings. On Linux it can stand on a virtual display such as Xvfb, where it has its view and its brushes and disturbs nobody. Without any window, `blender --background file.blend --command blender_mcp --port 9877` builds and renders, but has no view to photograph and no brushes.

`BLENDER_MCP_PORT` tells the agent's side of the server where to call. Agents who share a session often share its connection as well. Each can then be started with a setting of its own, or call its Blender directly: send `{"type": "execute", "code": "...", "strict_json": true}` and a zero byte to the port, and what the code puts into `result` comes back the same way.

**Sculpting with the real brushes.** `bpy.ops.sculpt.brush_stroke` works from code in a window, in sculpt mode, with the 3D view as its context. Give it `override_location=True` and the places in the view as `mouse_event`. Without that it answers FINISHED and moves nothing. Before you rely on it, make one stroke at a spot you've picked in a picture of the view, turn the view, see where it landed, and take it back. The picture and the brush have to agree about the edges, the size and the direction of the view. Look at the far side too, because a brush can catch what lies behind.

**Someone else's scene.** Look at what's open before you touch it. Work in a scene or a file of your own, and leave theirs as it was.

## Files for games

**glTF and GLB** hold triangles, so quads and their loops live in the source file. They keep colour, roughness, metal and relief as pictures. A plain Principled material goes over as it is. What's worked out by other nodes, such as noise or a mix, has to be baked first, and a bump node isn't a normal map until it is.

**Fur, stone or brushwork from a picture.** `game.py thing.blend --paint picture.png` takes one clean spot of each of the model's plain colours from the picture and grows it over every part in that colour. Nothing has to line up. `paint.png` beside the game files shows the spots it took, so look there first when a part comes out wrong: a spot can hold some of the background. `--paint "#c8b090=40,300,120,90"` names a better one and `--paint "#c8b090=none"` leaves that colour plain.

**Lights** can come out hundreds of times too strong or too weak when export and import count them differently. The commands here use `export_import_convert_lighting_mode='COMPAT'` both ways.

**A strange route.** Before you send a model through a tool you don't know, send an unchanged copy there and back and compare the two.

## Image and video tools

They redraw instead of copying. Count the legs, the eyes and the windows each time. Asked for a camera, they give you something near it, so find out where a picture was really taken from with `sight.py` before you measure from it. Shown a mistake, they repeat it, so two generated pictures that agree don't prove each other.

**To have a part drawn from a side that nothing shows,** give the tool the design and something that shows the place to look from, because in small trials words alone drew it from somewhere else. A picture of your own model from just that side held the place best. But all three drawings made that way came out closer to the model's wrong proportions than to the right ones, although the tool had been told not to. So see what a drawing took over from your model, because it can't settle whether any of that is right. A bare box in the model's place, with its front coloured, passes on nothing but place and size, and holds the place less well.

**A drawing, a measurement and a photograph settle different things.** A drawing shows how a form runs, for your eyes and not for a ruler. Size and place come from what was measured. How something is really built, above all where it turns inward or lies hidden, comes from photographs, sections and plans of real ones.
