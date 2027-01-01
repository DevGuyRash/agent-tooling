"""Tells what a page settles by itself for some models, why, and how to have each thing otherwise. Plain Python: the page has been laid out, and nothing drawn yet."""
from asking import MANY
import facts
from facts import limits
from facts.say import listing
from figures import near
from figures.numbers import cut_from
import laying
import looks
import singles


def chosen(ask):
    """What a finished page settled that changes most, as the options that would ask for it. Only what nobody had asked for."""
    said = []
    if ask.view and not ask.asked_view and not split(ask):  # with that option the split would turn as well
        said.append(f"--view={ask.view[0]:g},{ask.view[1]:g}")
    if ask.look == looks.AUTO and ask.paper:
        said.append(f"--look '{ask.paper.wears.colours['ground']}'")
    if ask.roles and not ask.asked_role:
        said.append(f"--role {ask.roles[0]}")
    return "settled by itself: " + " ".join(said) + ". --explain tells why, and what else can be had otherwise" if said else ""


def split(ask):
    """From where two versions are seen that are cut into one, where that's another side than the rest of the page shows, or None."""
    solid = [model for model in ask.models if not model.flat]
    if len(solid) != 2 or not ask.view or not any(figure.name == "halves" and not figure.look for figure, _ in laying.parts(ask)):  # some looks have a cover of their own in its place
        return None
    view, _ = cut_from(ask, solid)
    return view if view != tuple(ask.view) else None


def explained(ask, page, wide, tall):
    """All of it, a line for each thing: what it is, why, and the option that changes it. page: as laying.lay() gives it. wide, tall: how many dots a picture of the page gets."""
    solid = [model for model in ask.models if not model.flat]
    lines = []

    def say(what, is_, why, change):
        lines.append(f"{what}: {is_}. {why[:1].upper() + why[1:]}. {change}")

    if ask.view:
        around, up = ask.view
        say("view", f"{around:g} degrees round, {up:g} up", "you asked for it" if ask.asked_view else f"the side that says most about {solid[0].name}, for all of them alike" if len(solid) > 1 else "the side that says most about it",
            "--view ROUND,UP, or a side by its name")
    if apart := split(ask):
        say("split", f"{apart[0]:g} degrees round, {apart[1]:g} up", "it goes right through the face, seen from straight ahead", "--view turns it with the rest")
    colours = page.wears.colours
    say("look", f"{ask.look}, on {colours['ground']} with headings in {colours['type']}", "made from the models' own colours" if ask.look == looks.AUTO else "you asked for it",
        "--look NAME or --look '#24403f', --letters serif or bold. --try looks shows all")
    say("judged as", " and ".join(f"{role} ({limits.ROLES[role]})" for role in ask.roles) + f", on {limits.TARGETS[ask.target]}", "going by size and skeleton, and all of a page alike", "--role, --target")
    for model in solid:
        if model.picture:
            sides = ", ".join(f"{one['around']},{one['up']}" for one in model.told["pictured"]) or "nobody could tell, so its front"
            say(f"side of {model.name} in its picture", sides, "found by its outline and its colours", "--match-view ROUND,UP")
    shown = [figure.name for figure, _ in laying.parts(ask)] + [area["name"] for area in page.areas if area["name"] in facts.STAGES]
    left = [f"{name}, because {why}" for name, why in laying.left_out(ask)]
    say("parts", ", ".join(shown), "left out: " + "; ".join(left) if left else "whatever has something to show", "--parts, --stage. --list parts tells what each one shows")
    say("numbers", f"{len(ask.names)} of {len(facts.FACTS)}", "the ones to look at first" if len(solid) < 7 else "the ones that are read in no time", "--numbers NAME or a stage, or all. --list numbers")
    if solid and all("named" in model.told for model in solid):
        for text in ask.near:
            lines.append(near.explained(text, solid))
        others = [{one["name"] for one in model.told["named"]} for model in solid[1:]]
        shared = [one for one in solid[0].told["named"] if others and all(one["name"] in names for names in others)]
        both = {one["name"] for one in shared}
        each = [(f"{model.name}: " if len(solid) > 1 else "") + near.names(model, both) for model in solid] if len(solid) <= MANY else ["--explain with one of them tells its own"]
        lines.append("places to name: " + (f"in all of them {near.by_kind(shared)}. " if shared else "") + ". ".join(each) + ". --near NAME shows one close up, 'gold*' all parts that begin so, or bones or materials where no part does, "
                     "and 'ONE=NAME,OTHER=NAME' where each calls it something else. --explain --near 'gold*' names each of them, and '*' whatever there is")
    if some := [(name, group[0].part) for name, _, group in singles.named(ask.models, page)]:
        one = next((name for name, part in some if name != part), "")
        lines.append(f"pictures: {listing([name for name, _ in some], 40)}. --pictures FOLDER puts each into a file of its own, and --dots 4096 says how large all of them are" + f", or --dots {one}=4096 this one" * bool(one))
    clips = list(dict.fromkeys(clip["name"] for model in solid for clip in model.clips))
    if clips:
        say("movements", ", ".join(ask.clips or clips), "every one it has" if not ask.clips else "you asked for them", "--clips NAME")
    cuts = laying.sheets(page, tall * page.wide / wide) if tall else [0]
    say("size", f"{wide} dots wide, {len(cuts)} picture{'s' * (len(cuts) != 1)} of up to {tall}" if tall else f"{wide} dots wide, all in one picture", "no larger than whoever looks at it sees unshrunk", "--eyes agent or person, --wide, --tall")
    lines.append("settings: " + ", ".join(f"{part}.{name}={value}" for part in ("page", *shown) for name, value in vars(ask.of(part)).items()) + ". --set PART.NAME=VALUE. --list settings tells what each one does")
    return lines
