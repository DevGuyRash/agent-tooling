# Tools

Every command of this skill, and what we've run into that other tools' own manuals don't say, or that's easy to miss. Try it out before you build on it, since programs change.

## The commands

They are in `scripts`, next to this folder. They open `.blend`, `.glb`, `.gltf`, `.fbx`, `.obj`, `.ply`, `.stl` and all kinds of `.usd`, whoever made the file. Anything else has to be turned into one of these first. `--help` says the rest.

    python3 scripts/look.py thing.blend                                       every side and movement, beside the pictures that sight.py measured where those lie with it, and faults that a picture hides
    python3 scripts/look.py thing.blend --part jaw -o jaw/07                  one part alone, in its place and at its seams, and what's still unseen
    python3 scripts/look.py thing.blend --part jaw --join throat              that one seam first, with only the two in it
    python3 scripts/look.py thing.blend --part jaw --distance 2 --opacity .3  its neighbours and theirs, each named and coloured, as see-through as you like
    python3 scripts/look.py thing.blend --group Coat 'fur_*' --part Coat      many objects taken as one part, in this one command
    python3 scripts/look.py thing.blend --group Coat 'fur_*' --part knee --only Coat --reach .1
                                                                              a part with just its stretch of what covers it, and how that goes on past the edge
    hands.py, inside an open Blender                                          pictures of the live view beside the references, and real brushes that work in them
    python3 scripts/run.py build.py                                           a script of your own in a Blender without a window, with its error last if there is one
    python3 scripts/look.py thing.blend --seams                               what touches what, as a list and without pictures
    python3 scripts/look.py design.png                                        words for an image tool, to have the design's other sides drawn
    python3 scripts/sight.py points.txt -o measured.json                      where a picture was taken from, and real positions read off it
    python3 scripts/look.py thing.blend --over measured.json                  the model beside each of those pictures, seen from there, and see-through on top of them, with --opacity .7 more strongly
    python3 scripts/look.py thing.blend --over measured.json --near jaw --grid .01   that place alone, equally large in all of them, under squares of 1 cm
    python3 scripts/look.py thing.blend --view camera --beside design.png     the same for one picture, from a camera that stands in the file
    python3 scripts/look.py thing.blend --as relief --near jaw                red where the surface stands out from what's around it, blue where it lies back, which grey clay hides where a change is broad and shallow
    python3 scripts/show.py Before=old.glb After=new.glb --near hand          two versions from the same places, whole and close up
    python3 scripts/show.py thing.blend --inspect                             a film round it and up close, its best moments on numbered sheets
    python3 scripts/facts thing.blend                                         what can be measured of it, stage by stage
    python3 scripts/move.py thing.blend moves.json                            pivots, poses and contacts turned into movement
    python3 scripts/game.py thing.blend --name Thing                          a light copy for a game, checked against the original
    python3 scripts/film.py thing.glb --clip Walk -o walk.gif                 a film of it
    python3 scripts/show.py thing.glb -o thing.png                            the page to show people

What `--as relief` shows is exact, and there's nothing to hold a photograph against it with. So compare it with another model: the version before this one, the sculpt under the working mesh, or a finished one of the same kind.

They estimate how much of a part no view has shown, which says how much the cameras missed and not whether the work is good.

## Blender

[Blender](https://www.blender.org/download/) is free, and the commands of this skill work through it.

**A live connection.** Blender Lab has [a server of its own](https://projects.blender.org/lab/blender_mcp) that lets an agent see and work in an open Blender: pictures of the view or of the whole window, jumping to an object, lists of what's in the scene, Python, and a search through the manual and the Python reference. Blender has to be open and allowed online access, with the add-on on and its server started. If the connection is refused, one of these is missing. Whoever starts another agent has to pass the server on, because many are started without it.

**In Codex's sandbox on Linux** a Blender without a window does its work and then may never end. It waits for the computer's sound server, which it can't reach while that sandbox has no network, and [it has none](https://learn.chatgpt.com/docs/agent-approvals-security#network-access) until somebody turns it on. `scripts/run.py` and the other commands here keep theirs away from it. Start one of your own as `ALSOFT_DRIVERS=null blender -b ...`, since `-noaudio` doesn't help.

**One Blender for each agent.** Two agents in the same window move each other's view and selection, so give each its own on a port of its own. Start it with `blender file.blend --python own.py`, where `own.py` holds this:

```python
import bpy
bpy.context.preferences.use_preferences_save = False
bpy.context.preferences.view.show_splash = False
bpy.context.preferences.addons["bl_ext.lab_blender_org.mcp"].preferences.port = 9877
```

The add-on then starts there by itself after a few seconds, if starting by itself is on in its preferences and Blender is allowed online access. It wants Blender 5.1 or newer, while the commands work from 4.5 on. Without the second line, closing that Blender can write the other port into the person's own settings, and without the third the welcome screen can lie over the view. On Linux it can stand on a virtual display such as Xvfb, where it has its view and its brushes and disturbs nobody. Without any window, `blender --background file.blend --command blender_mcp --port 9877` builds and renders, but has no view to photograph and no brushes.

`BLENDER_MCP_PORT` tells the agent's side of the server where to call. Agents who share a session often share its connection as well. Each can then be started with a setting of its own, or call its Blender directly: send `{"type": "execute", "code": "...", "strict_json": true}` and a zero byte to the port, and what the code puts into `result` comes back the same way.

**An agent that runs by itself** may be refused such a server's tools. Whether it gets them is for the person to decide, because code in Blender runs with all their rights and outside of any sandbox. Ask before you start it, and don't get around it.

**Someone else's scene.** Look at what's open before you touch it. Work in a scene or a file of your own, and leave theirs as it was.

**Panels wait for the next call.** Blender 5.3 crashed when a script shut a panel of the 3D view in the same call that had opened the file or turned on full screen. In the call after that it worked.

## Sculpting

`scripts/hands.py` is loaded into an open Blender that has a window, a virtual one too. It photographs the 3D view, from as many sides as you like on one picture, each beside the reference that was taken from there, the same place equally large:

```python
clay = hands.on("Boot")
clay.like("/work/heel.jpg", (180, 10), at=(0, .1, .03), tall=.07)
clay.look((0, 0), (90, 0), (35, 25), "heel")
```

Strokes go through places in that picture. `clay.look()` without any view then goes to what changed, and shows it before and now from the eye you worked from, and once more from farther round. Beside the two, the same view is red where the surface went outward and blue where it went inward, with a scale, so you see what a change did where grey clay hardly shows it. Whether it was right, only the reference and the best version can say. It does that for any change, whether a stroke, code or an undo made it, on this mesh or on any other that shows:

```python
clay.strokes([("Grab", [(420, 310), (455, 300)], .02), ("Clay Strips", [(610, 220), (640, 250)], .008)])
clay.look()
```

**The pictures come back by themselves** through `scripts/live.py`, a server with one tool, `blender`, that runs Python in the open Blender. Its answer holds the words, and up to four pictures that were written during the call and are named in what it printed or returned. It speaks to the add-on of [Blender's own server](https://projects.blender.org/lab/blender_mcp), so that has to be on in the Blender, which means 5.1 or newer, and needs nothing but Python itself. Any program that takes MCP servers starts it as `python3 THE FOLDER OF THE SCRIPTS/live.py`, with `BLENDER_MCP_PORT` for a Blender that listens elsewhere than on 9876. `hands` is loaded there already. Through anything else that runs Python in Blender, also an older one, begin with `import sys; sys.path.insert(0, "THE FOLDER OF THE SCRIPTS"); import hands`, print or return what `look` gives you, and open the picture it names.

**Hold it against any version.** `clay.against("start")` is how it was when you began in this file, and `clay.against("/work/v19.blend")` any file you kept, with whatever shows here and is called the same there. It stands beside what's there now from then on, and the next `clay.look()` goes to where the two differ. The file that the card calls the best so far stands there without being asked for.

It finds by itself what `sight.py` measured, if that lies with the open file. Any other picture you name once, with the side it shows, the place in its middle and how much it shows from top to bottom. The answer says which reference it took for each side and where there's none. A first look has two pictures more, and later ones have them on request: `relief=True` is red where the clay stands out from what's around it and blue where it lies back, which shows ridges and broad, shallow bumps that a light hides, and `over=.4` lays the clay on top of its reference, see-through, which a first look leaves out where the picture was taken from so near that the two only agree in the middle. `clay.like("NAME", over=False)` keeps a drawing out of that which is right for forms and not for places. Meshes that lie hidden inside, such as a skull, show through with `inside=True`. The first lines of the file say the rest. With a brush you haven't used here yet, it pays to look after a stroke or two and take them back with `clay.undo()`.

- **Begin with dense clay.** Join the rough masses, remesh them by voxels about a third as large as the smallest form you want now, and sculpt that. Remesh again, or use `fine`, when a form needs more. Undo goes back stroke by stroke, and stops where somebody else has done something in between. A copy of the file after every good round goes back further.
- **Grab for the large forms,** Clay Strips to build up, Draw to raise and, inverted, to hollow, Crease Polish for folds, Scrape/Fill for planes, Smooth in between.
- **A stroke catches what's near it on the far side too,** such as the inside of a thin wall. A mask on it keeps it still.
- **If you call the brushes yourself,** `bpy.ops.sculpt.brush_stroke` wants sculpt mode, the 3D view's window region as its context, `override_location=True` and the places as `mouse_event`, from the region's bottom left. Without that it answers FINISHED and moves nothing. The places have to be as far apart as the brush's own spacing. It leaves out how Blender lightens a hand's strokes where they overlap, so they come out several times too strong. From Blender 5 on, a brush's size is measured across and not from its middle. While dynamic topology is on, the mesh reads as it was before, until `bpy.ops.ed.flush_edits()`.

## Files for games

**glTF and GLB** hold triangles, so quads and their loops live in the source file. They keep colour, roughness, metal and relief as pictures. A plain Principled material goes over as it is. What's worked out by other nodes, such as noise or a mix, has to be baked first, and a bump node isn't a normal map until it is.

**Lights** can come out hundreds of times too strong or too weak when export and import count them differently. The commands here use `export_import_convert_lighting_mode='COMPAT'` both ways.

**A strange route.** Before you send a model through a tool you don't know, send an unchanged copy there and back and compare the two.

## Image and video tools

They redraw instead of copying. Count the legs, the eyes and the windows each time. Asked for a camera, they give you something near it, so find out where a picture was really taken from with `sight.py` before you measure from it. Shown a mistake, they repeat it, so two generated pictures that agree don't prove each other.

**To have a part drawn from a side that nothing shows,** give the tool the design and something that shows the place to look from, because in small trials words alone drew it from somewhere else. A picture of your own model from just that side held the place best. But all three drawings made that way came out closer to the model's wrong proportions than to the right ones, although the tool had been told not to. So see what a drawing took over from your model, because it can't settle whether any of that is right. A bare box in the model's place, with its front coloured, passes on nothing but place and size, and holds the place less well.

**A drawing, a measurement and a photograph settle different things.** A drawing shows how a form runs, for your eyes and not for a ruler. Size and place come from what was measured. How something is really built, above all where it turns inward or lies hidden, comes from photographs, sections and plans of real ones.
