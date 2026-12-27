"""What sight.py worked out from the picture before anything was built: where it was taken from and where in space its marks lie. And how far what was built is from those."""
from .fact import Known, Nothing, fact, not_yet, np
from .say import listing


def _seen(m):
    import views

    return views.load(m.given["measured"])


@fact("measuring", "Pictures placed", "pictures, or parts of a sheet, of which it's known where the camera stood", "count", "read", takes="measured")
def pictures_placed(m):
    seen = _seen(m)
    each = {name: ", ".join(m.length(float(v)) for v in view.place) for name, view in seen.items()}
    return Known(len(seen), note=listing([f"{name} from {place}" for name, place in each.items()], 4), each=each)


@fact("measuring", "Width of the lens", "how wide the widest of those cameras saw, from its left edge to its right. A person takes in about 50 degrees at a glance", "degrees", "read", takes="measured",
      beware="Over 60 a picture pulls what is near the edge apart, so sizes there can't be read off it by eye")
def width_of_the_lens(m):
    each = {name: float(2 * np.degrees(np.arctan(view.width / 2 / view.focal))) for name, view in _seen(m).items()}
    if not each:
        raise Nothing("it holds no pictures")
    top = max(each, key=each.get)
    return Known(each[top], note=top, each=each)


@fact("measuring", "Places measured", "marks in the pictures whose place in space is known", "count", "read", takes="measured")
def places_measured(m):
    return len(_seen(m).points)


@fact("measuring", "Off its measurements", "how far the places measured in the picture are from the nearest surface that was built. Half of them are nearer", "metres", "measured", takes="measured", better="less", first=True,
      beware="The middle of a wheel or a joint lies inside the model and is never on its surface")
def off_its_measurements(m):
    points = _seen(m).points
    if not points:
        raise Nothing("it holds no places")
    each = {name: float(m.surface.tree.find_nearest(place.tolist())[3]) for name, place in points.items()}
    far = sorted(each, key=each.get, reverse=True)
    return Known(float(np.median(list(each.values()))), note="furthest off: " + listing([f"{name} {m.length(each[name])}" for name in far], 3), each=each)


not_yet("marks_that_disagree", "measuring", "Marks that disagree", "how far the marks in a picture are from where the camera that fits them best would see them",
        "sight.py prints it and doesn't keep it in the file it writes", "dots")
