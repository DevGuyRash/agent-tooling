"""Contrast on the surfaces, tints and meters the shipped stylesheet uses."""
from __future__ import annotations

import re
import unittest

from visual_harness import VISUALS

STYLESHEET = VISUALS / "styles" / "agentic-visuals.css"
COMPONENTS = VISUALS / "styles" / "components.css"


def declarations(css: str, opener: str) -> dict[str, str]:
    start = css.index(opener) + len(opener)
    return dict(re.findall(r"--av-([\w-]+):([^;]+);", css[start:css.index("}", start)]))


def rule(css: str, selector: str) -> str:
    match = re.search(r"(?:^|\})\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", css, re.M)
    if not match:
        raise AssertionError(f"no {selector} rule")
    return match.group(1)


def linear(color: str) -> list[float]:
    value = color.strip().lstrip("#")
    if len(value) == 3:
        value = "".join(c * 2 for c in value)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", value):
        raise AssertionError(f"not an opaque hex color: {color}")
    channels = [int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]


def luminance(color: str) -> float:
    r, g, b = linear(color)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


class ThemeTokensTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.css = STYLESHEET.read_text(encoding="utf-8")
        cls.light = declarations(cls.css, ':root[data-theme="light"]{')
        cls.dark = declarations(cls.css, ':root[data-theme="dark"]{')
        cls.system_dark = declarations(cls.css, '@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){')

    def test_light_and_dark_define_the_same_tokens(self) -> None:
        self.assertGreater(len(self.dark), 30)
        self.assertEqual(self.light.keys(), self.dark.keys())
        initial = declarations(self.css, ":root{")
        self.assertEqual({k: initial[k] for k in self.light}, self.light)

    def test_system_dark_matches_the_explicit_dark_theme(self) -> None:
        self.assertEqual(self.system_dark, self.dark)

    def test_eight_arm_identities_per_theme(self) -> None:
        for name, palette in (("light", self.light), ("dark", self.dark)):
            with self.subTest(theme=name):
                arms = sorted(k for k in palette if k.startswith("id-"))
                self.assertEqual(arms, [f"id-{i}" for i in range(8)])
                self.assertEqual(len({palette[a].lower() for a in arms}), 8, "arm colors repeat")

    def test_every_referenced_token_is_defined(self) -> None:
        defined = set(re.findall(r"(--av-[\w-]+)\s*:", self.css))
        used = set(re.findall(r"var\((--av-[\w-]+)", self.css))
        self.assertGreater(len(used), 10)
        script = (VISUALS / "dist/agentic-visuals.js").read_text(encoding="utf-8")
        # A table can ship its width in its own style attribute, available before any measurement runs.
        defined.update(re.findall(r"""style=["'](--av-[\w-]+)\s*:""", script))
        measured = set(re.findall(r"""setProperty\(\s*["'](--av-[\w-]+)["']""", script))
        self.assertEqual(used - defined - measured, set())
        for name in (used - defined) & measured:
            self.assertRegex(self.css, rf"var\({name},\s*[^)]+\)", "a measured property needs a fallback before mount")

    def test_text_contrast_meets_wcag(self) -> None:
        for theme, colors in (("light", self.light), ("dark", self.dark)):
            for ground in ("canvas", "surface", "surface-2", "surface-3"):
                for token in ("ink", "ink-2", "ink-3", "ink-4", "accent", "accent-ink", "pass", "fail", "warn", "invalid"):
                    with self.subTest(theme=theme, foreground=token, ground=ground):
                        self.assertGreaterEqual(contrast(colors[token], colors[ground]), 7.0 if token == "ink" else 4.5)

    def test_tints_keep_labels_and_secondary_text_legible(self) -> None:
        for theme, colors in (("light", self.light), ("dark", self.dark)):
            for state in ("pass", "fail", "warn", "accent", "invalid"):
                rgb, opacity = colors[state + "-soft"].removeprefix("rgb(").removesuffix(")").split("/")
                alpha = float(opacity)
                for ground in ("canvas", "surface"):
                    with self.subTest(theme=theme, state=state, ground=ground):
                        base = bytes.fromhex(colors[ground].lstrip("#"))
                        tinted = bytes(round(int(c) * alpha + b * (1 - alpha)) for c, b in zip(rgb.split(), base))
                        for token in (state, "ink-3"):
                            self.assertGreaterEqual(contrast(colors[token], tinted.hex()), 4.5, token)

    def test_chart_marks_stand_out_on_the_plot(self) -> None:
        for theme, colors in (("light", self.light), ("dark", self.dark)):
            for token in ("pass-mark", "fail-mark", "invalid-mark", "warn-mark", "accent", "axis"):
                with self.subTest(theme=theme, mark=token):
                    self.assertGreaterEqual(contrast(colors[token], colors["surface"]), 3)
            for token in ("pass-mark", "accent"):
                with self.subTest(theme=theme, meter=token):
                    self.assertGreaterEqual(contrast(colors[token], colors["track"]), 3)


class CheckShadingStyleTest(unittest.TestCase):
    def test_each_outcome_uses_its_checked_text_color(self) -> None:
        css = COMPONENTS.read_text(encoding="utf-8")
        for outcome in ("pass", "fail", "invalid"):
            with self.subTest(outcome=outcome):
                self.assertIn(f"var(--av-{outcome})", rule(css, ".av-ob--" + outcome))

    def test_an_outcome_uses_a_pass_mark_and_a_measure_is_neutral(self) -> None:
        css = COMPONENTS.read_text(encoding="utf-8")
        self.assertIn("--av-pass-mark", rule(css, ".av-meter--pass > span"))
        measure = rule(css, ".av-meter > span")
        self.assertNotRegex(measure, r"--av-(pass|fail)")
        self.assertIn("--av-accent", measure)


if __name__ == "__main__":
    unittest.main()
