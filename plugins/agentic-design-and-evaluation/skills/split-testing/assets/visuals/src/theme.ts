/** Design tokens for both themes. build.mjs compiles this pure module and
 * writes themeCss() ahead of the component styles; nothing here touches a DOM.
 *
 * The page is a document: near-white paper in light, graphite in dark, and no
 * color in its chrome. Color is kept for what it means here: an arm's identity
 * (eight hues) and a run's or rule's state (pass, fail, warn, invalid). */

type Palette = Record<string, string>;

const light: Palette = {
  "bg": "#fbfbfa", "surface": "#f3f4f1", "raised": "#ffffff", "sunken": "#ecede9",
  "ink": "#16191c", "ink-2": "#3d434a", "ink-3": "#5a6169", "line": "#e1e3de", "line-strong": "#b9beb6",
  "accent": "#1b5e9e", "accent-soft": "#e3ecf5", "accent-ink": "#ffffff", "focus": "#1b5e9e",
  "pass": "#16774b", "pass-soft": "#dcefe4", "fail": "#bb361a", "fail-soft": "#f8e2db",
  "invalid": "#7e837d", "invalid-soft": "#e9eae6", "warn": "#8a5800", "warn-soft": "#f5e9cf",
  "shadow": "0 1px 2px rgba(22,25,28,.06), 0 12px 32px -18px rgba(22,25,28,.28)",
};

const dark: Palette = {
  "bg": "#131517", "surface": "#1a1d20", "raised": "#212528", "sunken": "#0e1012",
  "ink": "#e9ebe8", "ink-2": "#bec3c0", "ink-3": "#959ca1", "line": "#2b3034", "line-strong": "#474e54",
  "accent": "#8dbbea", "accent-soft": "#1b2836", "accent-ink": "#0e1012", "focus": "#9cc6f0",
  "pass": "#55c48f", "pass-soft": "#13291f", "fail": "#ff866a", "fail-soft": "#341c16",
  "invalid": "#8f948f", "invalid-soft": "#24282b", "warn": "#e5ae52", "warn-soft": "#302610",
  "shadow": "0 1px 2px rgba(0,0,0,.5), 0 16px 40px -18px rgba(0,0,0,.8)",
};

/** Arm identities, each paired with a shape so no distinction depends on color alone. The order is chosen, not cycled:
 * in both themes every adjacent pair, and every pair among the first four, is at least ΔE 10 apart (OKLab ×100) for
 * readers with red–green color-vision deficiencies and at least 15 apart with full color vision. Lightness does part
 * of that work, so a deep magenta sits beside a light teal. Hues further apart in the order can be closer, the dark
 * teal and cyan most of all, and the dark orange, teal and gold sit near the fail, pass and warn colors; shapes and
 * labels keep those apart. */
export const armHues = {
  light: ["#1d6ec9", "#da720d", "#9b2673", "#26bdae", "#cc5ff7", "#0090a8", "#6343b3", "#ac9008"],
  dark: ["#3986e4", "#e1791b", "#bc4891", "#0db3a5", "#c562fe", "#06a0ba", "#7f62d5", "#b39609"],
};

/** Three voices, one face each. The document (the author's title, story, readings and decision) is set in a text
 * serif; the instrument (labels, numbers, axes, tables, controls) in the system sans; the record (ids, prompts,
 * outputs, commands, digests) in a monospace, and nothing else is. */
const fonts = {
  "font-display": '"Iowan Old Style", "Sitka Text", Charter, "Bitstream Charter", "Palatino Linotype", Georgia, "Noto Serif", serif',
  "font-text": '"Segoe UI Variable Text", "Segoe UI", system-ui, -apple-system, "SF Pro Text", Inter, Roboto, "Noto Sans", "Helvetica Neue", Arial, sans-serif',
  "font-mono": '"Cascadia Mono", "SF Mono", "JetBrains Mono", ui-monospace, Consolas, Menlo, "Liberation Mono", "DejaVu Sans Mono", monospace',
};

function block(p: Palette, hues: string[]): string {
  const lines = Object.entries(p).map(([k, v]) => `--av-${k}:${v};`);
  hues.forEach((h, i) => lines.push(`--av-arm-${i}:${h};`));
  // Aliases the bundled Mermaid renderer reads for its palette.
  lines.push("--av-plot:var(--av-raised);", "--av-sheet:var(--av-surface);", "--av-axis:var(--av-ink-3);",
    "--av-subtle:var(--av-sunken);", "--av-inspector-surface:var(--av-accent-soft);");
  return lines.join("");
}

export function themeCss(): string {
  const shared = Object.entries(fonts).map(([k, v]) => `--av-${k}:${v};`).join("")
    // The page and its running text grow with the screen, continuously: the page from 1180px to 88% of the screen (at most
    // 1800px), the measure from 68ch past a 1280px screen to 92ch, a readable limit every prose cap also keeps.
    + "--av-radius:8px;--av-radius-sm:5px;--av-measure:clamp(68ch,calc(68ch + (100vw - 1280px) * .35),92ch);"
    + "--av-page:clamp(1180px,88vw,1800px);--av-gutter:clamp(16px,4vw,40px);"
    // The top bar's height, the page's scroll reserve under it; enhance.ts sets the measured height once it runs.
    + "--av-bar-h:52px;"
    // The relative luminance at which black and white read alike on a fill, 4.58:1 each. A label on a lighter fill
    // takes black and on a darker one white, so it reads at 4.58:1 or better on any fill (.av-on-fill).
    + "--av-light-fill:.1791;";
  return [
    "/* Generated from src/theme.ts by build.mjs. */",
    `:root{${shared}${block(light, armHues.light)}color-scheme:light;}`,
    `:root[data-theme="dark"]{${block(dark, armHues.dark)}color-scheme:dark;}`,
    `@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){${block(dark, armHues.dark)}color-scheme:dark;}}`,
    // Paper is light whatever the screen theme; this selector outranks both dark rules by coming last at their specificity.
    `@media print{:root:not([data-theme="av-print"]){${block(light, armHues.light)}color-scheme:light;}}`,
    "",
  ].join("\n");
}

/** Token names both themes define; tests compare the two sets. */
export function themeTokens(): { light: string[]; dark: string[] } {
  return { light: Object.keys(light), dark: Object.keys(dark) };
}

/** Palette values for contrast checks in tests. */
export function themePalettes(): { light: Palette; dark: Palette } {
  return { light: { ...light }, dark: { ...dark } };
}
