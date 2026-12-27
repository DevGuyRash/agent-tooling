"""Every stage of making a model for a game, in the order they usually come, and the phases they belong to. This is the only list of them. A stage is left out of the making of many
models, on purpose or not, and that is worth knowing too."""

PHASES = {  # {a phase: (what it's about, {each of its stages: what that is, for somebody who has never heard the word})}
    "planning": ("before anything is built", {
        "reference": "the pictures it's made from",
        "measuring": "the cameras and sizes worked out from those pictures",
    }),
    "shape": ("its form, without the paint", {
        "blocking": "its big forms: size, proportions and outline, before any detail",
        "modelling": "how it's put together: its parts, shells and edges, and whether they hold",
        "sculpting": "its fine forms, such as folds, wrinkles and dents, that are in the shape and not only painted on",
        "retopology": "the light mesh a game draws: how many triangles it has, how they lie and what they're spent on",
    }),
    "surface": ("what it's made of and painted with", {
        "uv": "how its surface is cut open and laid flat, so that pictures can lie on it",
        "baking": "what was printed from the shape, or from a heavier model, into its pictures",
        "texturing": "all its pictures together: how many, how large, how fine and how heavy",
        "material": "what each part is made of, and what light does there beyond colour and shine",
        "hair": "strands, cards and sheets, which is what fur, feathers, leaves and cloth are made of too",
    }),
    "maps": ("its pictures one by one, each of which tells one thing about every spot", {
        "colour": "what colour it is before any light falls on it",
        "roughness": "how dull or glossy it is",
        "metal": "what is metal and what isn't",
        "normal": "bumps that are only painted on, and that light falls on as if they were there",
        "ambient_occlusion": "how much of its surroundings each spot can see, which makes corners darker",
        "height": "how far each spot stands out, for bumps that really move the surface",
        "opacity": "what is cut away and what can be seen through",
        "glow": "what gives off light of its own",
    }),
    "movement": ("how it moves", {
        "rigging": "its skeleton, and what else carries its parts",
        "skinning": "how its surface follows the skeleton",
        "faces": "shapes its surface can take on by itself, such as a blink or a smile",
        "animation": "its movements",
        "simulation": "what moves by rules and not by hand, such as cloth, water or falling stones",
        "effects": "what isn't solid or doesn't stay, such as smoke, sparks and splashes",
    }),
    "light": ("how it's lit and shown", {
        "lighting": "its lamps",
        "shadows": "what keeps light away",
        "reflections": "what shows up in it, from a mirror to a broad sheen",
        "ray_tracing": "what it takes to follow rays of light through it",
        "camera": "where it's seen from, through which lens, and where it stands in the picture",
        "rendering": "how a picture of it was worked out, and what that left in it",
        "grading": "how bright, how strong and how tinted the finished picture is",
    }),
    "game": ("how it does in a game", {
        "lods": "lighter copies that take over far away, also called levels of detail",
        "collision": "what players and bullets bump into",
        "export": "the file a game loads",
        "placing": "how it fits into a world: its ground, its grid and its neighbours",
        "sound": "what it sounds like",
        "performance": "what it costs while the game runs",
    }),
    "delivery": ("whether it's right, and how it came about", {
        "testing": "what is wrong with it, and which stages were left out",
        "likeness": "how close it is to its design, its original or an earlier version",
        "handover": "what somebody else needs to go on with it: its sources, names and licence",
        "making": "time, tries, cost and who made what",
    }),
}
STAGES = {stage: about for _, stages in PHASES.values() for stage, about in stages.items()}
PHASE = {stage: phase for phase, (_, stages) in PHASES.items() for stage in stages}  # {a stage: the phase it belongs to}


def titled(stage):
    """A stage's name as it stands over a page."""
    return {"uv": "UV", "lods": "LODs"}.get(stage, stage.replace("_", " ").capitalize())


# What else people call them, so that somebody who knows the trade finds them by their own word.
ALSO = {word: stage for stage, words in dict(
    reference="picture concept", measuring="measure", blocking="blockout greybox", modelling="model modeling", sculpting="sculpt", retopology="topology retopo", uv="uvs unwrap unwrapping", baking="bake",
    texturing="texture textures", material="shading shader lookdev", hair="grooming groom fur feathers foliage cloth", colour="color albedo base_color diffuse", roughness="gloss glossiness",
    metal="metallic metalness", normal="normals bump", ambient_occlusion="ao occlusion", height="displacement parallax", opacity="alpha transparency", glow="emission emissive", rigging="rig",
    skinning="skin weights", faces="face facial blendshapes morphs", animation="animations", simulation="physics", effects="vfx particles water fog", lighting="lights", shadows="shadow",
    reflections="reflection", ray_tracing="raytracing path_tracing", camera="composition lens", rendering="render", grading="post post_processing tone_mapping", lods="lod levels_of_detail",
    placing="world modular", sound="audio", performance="optimisation optimization", testing="qa", handover="licence license", making="time cost",
).items() for word in words.split()}
