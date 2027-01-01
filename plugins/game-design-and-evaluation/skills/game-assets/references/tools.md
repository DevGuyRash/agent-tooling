# Tools

Every command of this skill, and what we've run into that other tools' own manuals don't say, or that's easy to miss. Try it out before you build on it, since programs change.

## The commands

They are in `scripts`, next to this folder. They open `.blend`, `.glb`, `.gltf`, `.fbx`, `.obj`, `.ply`, `.stl` and all kinds of `.usd`, whoever made the file. Wherever a command takes a model, a named `.py` script can build it in an empty Blender scene instead. Only run scripts and imports you trust, even with `--check`. For example, `show.py Before=old.blend After=new.py` compares two versions. Scripts run in the folder you called the command from. For files beside the script, use its `__file__` path. If a driver uses a function defined by the script or a callback animates the model, bake that movement to keyframes before using commands that reopen a scene. Leave the scene open and avoid side effects such as overwriting a file. Name scripts directly each time, since folder searches skip them and saved pages cannot run them. With `--keep`, pictures of ordinary files can be reused across runs. A script can read changing inputs, so its pictures are taken anew. `--help` says the rest, and `run.py` says it when you give it nothing.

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
    python3 scripts/show.py Before=old.glb After=new.glb --near hand          two versions from the same places, whole and close up
    python3 scripts/show.py thing.blend --inspect                             a film round it and up close, its best moments on numbered sheets
    python3 scripts/facts thing.blend                                         what can be measured of it, stage by stage
    python3 scripts/move.py thing.blend moves.json                            pivots, poses and contacts turned into movement
    python3 scripts/game.py thing.blend --name Thing                          a light copy for a game, checked against the original
    python3 scripts/film.py thing.glb --clip Walk -o walk.gif                 a film of it
    python3 scripts/show.py thing.glb -o thing.png                            the page to show people
    python3 scripts/worlds                                                    every place there is to stand a model in
    python3 scripts/worlds sand-sea thing.glb -o thing.blend                  one of them with the model in it, as a scene to go on with

They estimate how much of a part no view has shown, which says how much the cameras missed and not whether the work is good.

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

**Lights** can come out hundreds of times too strong or too weak when export and import count them differently. The commands here use `export_import_convert_lighting_mode='COMPAT'` both ways.

**A strange route.** Before you send a model through a tool you don't know, send an unchanged copy there and back and compare the two.

## Image and video tools

They redraw instead of copying. Count the legs, the eyes and the windows each time. Asked for a camera, they give you something near it, so find out where a picture was really taken from with `sight.py` before you measure from it. Shown a mistake, they repeat it, so two generated pictures that agree don't prove each other.

**To have a part drawn from a side that nothing shows,** give the tool the design and something that shows the place to look from, because in small trials words alone drew it from somewhere else. A picture of your own model from just that side held the place best. But all three drawings made that way came out closer to the model's wrong proportions than to the right ones, although the tool had been told not to. So see what a drawing took over from your model, because it can't settle whether any of that is right. A bare box in the model's place, with its front coloured, passes on nothing but place and size, and holds the place less well.

**A drawing, a measurement and a photograph settle different things.** A drawing shows how a form runs, for your eyes and not for a ruler. Size and place come from what was measured. How something is really built, above all where it turns inward or lies hidden, comes from photographs, sections and plans of real ones.
