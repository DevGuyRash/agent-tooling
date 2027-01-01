"""Numbers the way people read them. Every length, share and count that a command prints is written here. Plain Python."""

PLAIN = "it wears no pictures, only plain colours"


def quantity(n, noun):
    return f"{n:,} {noun}" + "s" * (n != 1)


def listing(names, most):
    return ", ".join(names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")


def figures(value):
    """A number to three figures, and to the whole from a thousand on."""
    if abs(value) >= 999.5:
        return f"{value:,.0f}"
    return f"{value:.3g}" if abs(value) >= 1e-4 or not value else "under 0.0001"


def length(metres, imperial=False):
    """A length in the unit a person would use."""
    if metres < 0:
        return "-" + length(-metres, imperial)
    if imperial and metres >= 1e-6:
        inches = metres / 0.0254
        if inches < 11.95:
            return f"{inches:.2g} in" if inches < 1 else f"{inches:.1f} in"
        if inches < 1200:
            feet, inches = divmod(round(inches), 12)
            return f"{feet} ft {inches} in" if inches else f"{feet} ft"
        return f"{inches / 12:,.0f} ft"
    if metres < 1e-6:
        return "<0.001 mm" if metres else "0 m"
    if metres >= 1e5:
        return f"{metres / 1e3:,.0f} km"
    if metres >= 100:
        return f"{metres:,.0f} m"
    if metres >= 0.9995:  # or a ball would be 100.0 cm wide and 1.00 m tall
        return f"{metres:.2f} m"
    return f"{metres * 100:.1f} cm" if metres >= 0.01 else f"{metres * 1000:.2g} mm"


def area(square_metres, imperial=False):
    if imperial:
        feet = square_metres / 0.09290304
        return f"{figures(feet)} sq ft" if feet >= 1 else f"{figures(feet * 144)} sq in"
    return f"{figures(square_metres)} m²" if square_metres >= 0.1 else f"{figures(square_metres * 1e4)} cm²"


def volume(cubic_metres, imperial=False):
    if imperial:
        feet = cubic_metres / 0.028316846592
        return f"{figures(feet)} cu ft" if feet >= 1 else f"{figures(feet * 1728)} cu in"
    if cubic_metres >= 1:
        return f"{figures(cubic_metres)} m³"
    return f"{figures(cubic_metres * 1e3)} litres" if cubic_metres >= 1e-3 else f"{figures(cubic_metres * 1e6)} cm³"


def share(part):
    """A part of a whole. Never 0% or 100% of something that isn't quite, but for what was lost in adding up."""
    if abs(part - round(part)) < 1e-9:
        return f"{part:.0%}"
    if 0.01 <= part <= 0.99:
        return f"{part:.0%}"
    rest = min(abs(part), abs(1 - part))
    digits = next((n for n in range(1, 5) if rest * 100 >= 10**-n), 4)
    return f"{part:.{digits}%}" if rest * 100 >= 1e-4 else "nearly none" if part < 0.5 else "nearly all"


def speed(metres_a_second, imperial=False):
    return length(metres_a_second, imperial) + " a second"


def span(seconds):
    """A stretch of time, to two units at most."""
    if seconds < 60:
        return f"{seconds:.3g} s"
    left = round(seconds)
    days, left = divmod(left, 86400)
    hours, left = divmod(left, 3600)
    minutes, left = divmod(left, 60)
    parts = [(days, "day" + "s" * (days != 1)), (hours, "h"), (minutes, "min"), (left, "s")]
    first = next(i for i, (n, _) in enumerate(parts) if n)
    return " ".join(f"{n} {unit}" for n, unit in parts[first : first + 2] if n)


def anyhow(value):
    """Whatever a value is, the way people read it: no more figures than say something, yes and no, and lists without brackets."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, (list, tuple)):
        return ", ".join(map(anyhow, value))
    return figures(value) if isinstance(value, float) else f"{value:,}" if isinstance(value, int) else str(value)


# How a value of each unit is said. A value is always metric, and a share is a part of one.
UNITS = {
    "": lambda v, _: anyhow(v),
    "count": lambda v, _: anyhow(v),
    "metres": length,
    "square metres": area,
    "cubic metres": volume,
    "metres a second": speed,
    "share": lambda v, _: share(v),
    "times": lambda v, _: f"{figures(v)}x",
    "degrees": lambda v, _: f"{figures(v)}°",
    "seconds": lambda v, _: span(v),
    "megabytes": lambda v, _: f"{figures(v)} MB" if v < 1000 else f"{figures(v / 1000)} GB",
    "dots": lambda v, _: f"{v:,.0f} px",
    "dots a metre": lambda v, _: f"{v:,.0f} px a metre",
    "metres wide, deep and tall": lambda v, imperial: " x ".join(length(side, imperial) for side in v),
}
