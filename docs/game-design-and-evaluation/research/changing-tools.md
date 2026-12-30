# What survives a change of tools?

Suppose a chest needs a new handle. The handle has to fit the lid, travel with it, and leave the wood, the lighting and both movements alone. A good picture of the shut chest answers only the first question.

## Try the transfer without the edit

When an unfamiliar route might lose something important, put a copy through it unchanged. Use the actual import and export settings. Compare the files in the intended viewer. If the unchanged copy already fails, fix the transfer or give that tool a smaller part of the job.

- **Form.** Match the camera and scale. Check openings and silhouettes, including the small features people recognise. A whole picture can get closer while the eyes get worse.
- **Motion.** Check clip names and durations, then play them. Compare the hinge, grip or planted foot at the start, the hardest pose and the end. A clip can keep its name and change its timing.
- **Surfaces and light.** Compare base colour, surface detail under a moving light and the scene under its own lamps. Check the intensity and reach of a lamp as well as whether it exists. A glowing window may survive while the pool of light below it disappears.

[look.py](../../../plugins/game-design-and-evaluation/skills/game-assets/scripts/look.py) can compare two models and reuse a camera. For a pair that shares coordinates and a clip called Open, these commands hold the same moment and framing. Use a time within the clip.

    python3 scripts/look.py chest.glb --view front-left --clip Open --time 0.4 -o before.png
    python3 scripts/look.py edited.glb --view before.png -o after.png

Check that the feature is actually visible. An open lid can hide its own handle. Try the back or the top and repeat the pair from there. If in doubt, hide the part on a temporary copy. A view that looks the same without it tells you little about its fit.

## Give the tool just the work it can keep

A solid modeller can make a closed, bevelled handle without taking custody of the animated chest. Measure the mounting points in the lid's local frame. Build the handle separately, check its units and axes, and attach it under the moving lid in the master. Export to a new file and replay both movements. If the handle drifts, check the parent and pivot before changing the shape. A continuously bending surface needs skin weights or another deformation method.

For example, check [Sculta's GLB support](https://github.com/wrong-nebula/sculta/blob/main/docs/reference/language-and-formats.md) before sending a whole asset through it. Keep the rig, clips, lights and surface maps in the master when the route can't carry them. A file written after a geometry warning still needs inspection.
