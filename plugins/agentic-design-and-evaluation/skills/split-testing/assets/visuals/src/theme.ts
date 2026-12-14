/** Design tokens and the base layer of every report's stylesheet. build.mjs runs themeCss() at build time (this
 * module must stay pure and self-contained) and appends styles/components.css and styles/blocks/*.css after it.
 *
 * Two themes share one set of names: the light theme is warm paper and ink; the dark theme is a deep, luminous
 * night. Every name below is read by the component styles, the charts and the Mermaid palette, so a theme is
 * changed in exactly one place, and a block an author adds styles itself with the same names.
 *
 * Contrast, measured as WCAG 2 ratios against the opaque color behind the text:
 * - ink reaches 7:1 on the canvas and every surface. ink-2, ink-3 and ink-4 reach 4.5:1 there, and they keep
 *   distinct steps of lightness (about 9 to 22 L*), so the hierarchy holds as well as the contrast. ink-3 also
 *   reaches 4.5:1 on every tint (the *-soft colors), so text on a tinted row uses ink-3 or stronger.
 * - The status and accent text colors (pass, fail, warn, invalid, accent, accent-ink) reach 4.5:1 on the canvas,
 *   the surfaces and their own tint. Text dims through these colors, never through opacity.
 * - Marks (*-mark, accent, axis and the eight identities) reach 3:1 against the surfaces they are drawn on, and
 *   the meters' marks reach 3:1 against their track. They hold that drawn whole: a translucent mix of an identity
 *   falls below 3:1, so tints serve context (an interval's fill, a wash) and never stand alone for a value.
 * - A label drawn on a fill takes its ink from the fill (see ON_FILL below). */

type Tokens = Record<string, string>;

/** Alternative identities: eight hues, chosen to stay apart in hue and lightness for the common color-vision
 * deficiencies. Shape (eight) and fill (solid, then hollow) multiply them, so 128 identities stay distinct before
 * a label is needed; every identity is always shown with its label as well. This is the one palette: the views
 * read it as --av-id-0 to --av-id-7, and authors' blocks as --av-arm-0 to --av-arm-7, which name the same colors. */
const IDENTITY_LIGHT = ["#4255D4", "#D56514", "#0F8F86", "#C0368E", "#7650E0", "#A87B00", "#1A86C9", "#A3502F"];
const IDENTITY_DARK = ["#8894FF", "#FF9A4D", "#2CC6B7", "#F06DC2", "#AE93FF", "#E5B83F", "#4FB6FF", "#E08A63"];

const light: Tokens = {
  canvas: "#F6F6F3",
  "canvas-2": "#EFEFEA",
  surface: "#FFFFFF",
  "surface-2": "#F4F4F0",
  "surface-3": "#EAEAE5",
  "surface-glass": "rgb(255 255 255 / 0.72)",
  ink: "#0D0F14",
  "ink-2": "#3A3F47",
  "ink-3": "#4E535E",
  "ink-4": "#646871",
  "ink-inverse": "#FFFFFF",
  line: "rgb(13 15 20 / 0.08)",
  "line-2": "rgb(13 15 20 / 0.14)",
  "line-3": "rgb(13 15 20 / 0.30)",
  track: "#E8E8E3",
  "track-2": "#DCDCD6",
  axis: "#626771",
  grid: "rgb(13 15 20 / 0.07)",
  accent: "#4B44DC",
  "accent-ink": "#3D35C4",
  "accent-soft": "rgb(75 68 220 / 0.09)",
  "accent-line": "rgb(75 68 220 / 0.32)",
  "accent-glow": "rgb(75 68 220 / 0.28)",
  pass: "#127535",
  "pass-mark": "#189446",
  "pass-soft": "rgb(26 154 72 / 0.11)",
  fail: "#C42828",
  "fail-mark": "#E0454A",
  "fail-soft": "rgb(224 69 74 / 0.10)",
  invalid: "#62666F",
  "invalid-mark": "#7F848D",
  "invalid-soft": "rgb(98 102 111 / 0.11)",
  warn: "#975200",
  "warn-mark": "#B8720A",
  "warn-soft": "rgb(217 138 18 / 0.13)",
  "v-adopt": "#127535",
  "v-reject": "#C42828",
  "v-mixed": "#975200",
  "v-inconclusive": "#5B3FC4",
  "v-none": "#62666F",
  "v-adopt-glow": "rgb(26 154 72 / 0.22)",
  "v-reject-glow": "rgb(224 69 74 / 0.20)",
  "v-mixed-glow": "rgb(217 138 18 / 0.22)",
  "v-inconclusive-glow": "rgb(118 80 224 / 0.20)",
  "v-none-glow": "rgb(98 102 111 / 0.16)",
  "add-soft": "rgb(26 154 72 / 0.14)",
  "add-strong": "rgb(26 154 72 / 0.30)",
  "del-soft": "rgb(224 69 74 / 0.12)",
  "del-strong": "rgb(224 69 74 / 0.28)",
  "code-bg": "#F1F1EC",
  "mark-bg": "rgb(255 214 10 / 0.38)",
  scrim: "rgb(13 15 20 / 0.32)",
  "shadow-1": "0 1px 2px rgb(13 15 20 / 0.05), 0 0 0 1px rgb(13 15 20 / 0.06)",
  "shadow-2": "0 1px 2px rgb(13 15 20 / 0.04), 0 8px 24px -10px rgb(13 15 20 / 0.16), 0 0 0 1px rgb(13 15 20 / 0.06)",
  "shadow-3": "0 2px 6px rgb(13 15 20 / 0.06), 0 28px 70px -18px rgb(13 15 20 / 0.34), 0 0 0 1px rgb(13 15 20 / 0.08)",
  "hero-wash": "radial-gradient(1200px 520px at 12% -10%, var(--av-v-glow) 0%, transparent 62%), radial-gradient(900px 480px at 92% -20%, rgb(75 68 220 / 0.10) 0%, transparent 60%)",
  "grain-opacity": "0.035",
};

const dark: Tokens = {
  canvas: "#0A0B0E",
  "canvas-2": "#0E1014",
  surface: "#121419",
  "surface-2": "#181B21",
  "surface-3": "#20242B",
  "surface-glass": "rgb(18 20 25 / 0.70)",
  ink: "#EEF0F3",
  "ink-2": "#BDC3CD",
  "ink-3": "#A1A7B3",
  "ink-4": "#868C97",
  "ink-inverse": "#0A0B0E",
  line: "rgb(238 240 243 / 0.08)",
  "line-2": "rgb(238 240 243 / 0.14)",
  "line-3": "rgb(238 240 243 / 0.30)",
  track: "#22262E",
  "track-2": "#2C313A",
  axis: "#8E95A1",
  grid: "rgb(238 240 243 / 0.07)",
  accent: "#9690FF",
  "accent-ink": "#B0ABFF",
  "accent-soft": "rgb(150 144 255 / 0.13)",
  "accent-line": "rgb(150 144 255 / 0.40)",
  "accent-glow": "rgb(150 144 255 / 0.38)",
  pass: "#4ED07D",
  "pass-mark": "#3CC46F",
  "pass-soft": "rgb(60 196 111 / 0.15)",
  fail: "#FF7A7E",
  "fail-mark": "#F25C61",
  "fail-soft": "rgb(242 92 97 / 0.15)",
  invalid: "#A3A8B2",
  "invalid-mark": "#7E848F",
  "invalid-soft": "rgb(163 168 178 / 0.13)",
  warn: "#F2B34A",
  "warn-mark": "#E9A334",
  "warn-soft": "rgb(233 163 52 / 0.16)",
  "v-adopt": "#4ED07D",
  "v-reject": "#FF7A7E",
  "v-mixed": "#F2B34A",
  "v-inconclusive": "#B09CFF",
  "v-none": "#A3A8B2",
  "v-adopt-glow": "rgb(60 196 111 / 0.20)",
  "v-reject-glow": "rgb(242 92 97 / 0.20)",
  "v-mixed-glow": "rgb(233 163 52 / 0.20)",
  "v-inconclusive-glow": "rgb(150 120 255 / 0.22)",
  "v-none-glow": "rgb(163 168 178 / 0.14)",
  "add-soft": "rgb(60 196 111 / 0.14)",
  "add-strong": "rgb(60 196 111 / 0.32)",
  "del-soft": "rgb(242 92 97 / 0.14)",
  "del-strong": "rgb(242 92 97 / 0.32)",
  "code-bg": "#171A20",
  "mark-bg": "rgb(255 214 10 / 0.26)",
  scrim: "rgb(0 0 0 / 0.55)",
  "shadow-1": "0 1px 2px rgb(0 0 0 / 0.4), 0 0 0 1px rgb(238 240 243 / 0.07), inset 0 1px 0 rgb(255 255 255 / 0.03)",
  "shadow-2": "0 2px 4px rgb(0 0 0 / 0.35), 0 16px 40px -14px rgb(0 0 0 / 0.6), 0 0 0 1px rgb(238 240 243 / 0.08), inset 0 1px 0 rgb(255 255 255 / 0.04)",
  "shadow-3": "0 4px 10px rgb(0 0 0 / 0.4), 0 36px 90px -20px rgb(0 0 0 / 0.75), 0 0 0 1px rgb(238 240 243 / 0.10), inset 0 1px 0 rgb(255 255 255 / 0.05)",
  "hero-wash": "radial-gradient(1100px 560px at 10% -12%, var(--av-v-glow) 0%, transparent 60%), radial-gradient(900px 520px at 95% -25%, rgb(150 144 255 / 0.16) 0%, transparent 62%)",
  "grain-opacity": "0.05",
};

/** Theme-independent tokens: type, space, shape, motion and layers. */
const shared: Tokens = {
  font: '"AV Sans", ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans", "Helvetica Neue", Arial, sans-serif, "Apple Color Emoji", "Segoe UI Emoji", "Noto Color Emoji"',
  mono: 'ui-monospace, "SF Mono", "Cascadia Mono", "JetBrains Mono", "Roboto Mono", Menlo, Consolas, "Liberation Mono", "DejaVu Sans Mono", monospace',
  "text-xs": "0.75rem",
  "text-sm": "0.8125rem",
  "text-md": "0.9375rem",
  "text-base": "1rem",
  "text-lg": "1.125rem",
  "text-xl": "clamp(1.25rem, 1.1rem + 0.6vw, 1.5rem)",
  "text-2xl": "clamp(1.5rem, 1.25rem + 1.1vw, 2.125rem)",
  "text-3xl": "clamp(1.875rem, 1.45rem + 1.9vw, 2.875rem)",
  "text-display": "clamp(2.125rem, 1.45rem + 3vw, 4rem)",
  "leading-tight": "1.12",
  "leading-snug": "1.32",
  "leading-body": "1.6",
  measure: "68ch",
  "content-max": "1040px",
  "rail-w": "220px",
  gutter: "clamp(1rem, 0.6rem + 2vw, 2.5rem)",
  "s-1": "0.25rem", "s-2": "0.5rem", "s-3": "0.75rem", "s-4": "1rem", "s-5": "1.5rem", "s-6": "2rem", "s-7": "3rem", "s-8": "4rem", "s-9": "6rem",
  "r-1": "6px", "r-2": "10px", "r-3": "14px", "r-4": "20px", "r-pill": "999px",
  "ease-out": "cubic-bezier(0.16, 1, 0.3, 1)",
  "ease-in-out": "cubic-bezier(0.65, 0, 0.35, 1)",
  "ease-spring": "cubic-bezier(0.34, 1.4, 0.64, 1)",
  "t-1": "120ms", "t-2": "220ms", "t-3": "420ms", "t-4": "760ms", "t-5": "1100ms",
  "z-rail": "20", "z-bar": "40", "z-dock": "60", "z-sheet": "80", "z-lens": "90", "z-modal": "100", "z-toast": "110",
  "bar-h": "56px",
  /* The relative luminance at which black and white ink read alike on a fill (4.58:1 each); see ON_FILL. */
  "light-fill": "0.1791",
};

const vars = (tokens: Tokens): string => Object.entries(tokens).map(([k, v]) => `--av-${k}:${v};`).join("");
const ids = (colors: string[]): string => colors.map((c, i) => `--av-id-${i}:${c};`).join("");
/** The identities under their published names, --av-arm-0 onward (catalog.md, New block types): each names the identity color of its index,
 * so both themes, print and any later palette change reach authors' blocks with nothing to keep in step. */
const arms = (): string => IDENTITY_LIGHT.map((_, i) => `--av-arm-${i}:var(--av-id-${i});`).join("");

/** Labels drawn on a color fill: the published class, then the built-in views' labels that sit on a fill (stacked bar
 * segments and the two sides of a pairwise tug), whose stylesheets name that fill in --fill as the class asks. A
 * label takes black ink on a fill whose relative luminance is above --av-light-fill and white ink below it, so it
 * reads at 4.58:1 or better on any opaque fill, in either theme. The choice is made in XYZ (D65), whose y is the
 * luminance WCAG measures, and the ink is always opaque. It overrides the label's own color, since a block's
 * stylesheet comes later and may be more specific; where relative colors are unsupported, the label keeps the color
 * its own stylesheet gives it. */
const ON_FILL = [".av-on-fill", ".av-seg-part", ".av-tug-a", ".av-tug-b"];
const whiteness = "clamp(0, (var(--av-light-fill) - y) * 1e6, 1)"; // 1 on a fill darker than the threshold, else 0
const onFill = `@supports (color: color(from red xyz-d65 clamp(0, y * 2, 1) y z / 1)){:is(${ON_FILL.join(",")}){color:color(from var(--fill) xyz-d65 calc(0.95046 * ${whiteness}) ${whiteness} calc(1.08906 * ${whiteness}) / 1) !important;}}`;

/** The theme's CSS: tokens for both themes, the system preference honoured unless the reader chose a theme
 * (data-theme on the root element, set before first paint by the startup prelude), and the base element layer
 * scoped to the report so a host page keeps its own styles. No content may widen the page: a word, link or id too
 * long for its line breaks there (overflow-wrap), and a visually hidden table is laid out fixed, with bare cells and
 * its caption out of flow, since a table otherwise keeps its content's and caption's width whatever width it is given
 * and would push the page sideways. Its caption still names it, and every cell is still read. */
export function themeCss(): string {
  const lightVars = vars(light) + ids(IDENTITY_LIGHT);
  const darkVars = vars(dark) + ids(IDENTITY_DARK);
  return `/* Generated from src/theme.ts by build.mjs. Edit the source, then rebuild. */
:root{${vars(shared)}${arms()}${lightVars}color-scheme:light;}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){${darkVars}color-scheme:dark;}}
:root[data-theme="dark"]{${darkVars}color-scheme:dark;}
:root[data-theme="light"]{${lightVars}color-scheme:light;}
@media print{:root:root:root{${lightVars}color-scheme:light;}}
body:has(> .av-mount){margin:0;background:var(--av-canvas);color:var(--av-ink);}
.av-mount{min-height:100vh;}
.av-app,.av-app *,.av-app *::before,.av-app *::after,.av-layer,.av-layer *,.av-layer *::before,.av-layer *::after{box-sizing:border-box;}
.av-app,.av-layer{font-family:var(--av-font);font-size:var(--av-text-base);line-height:var(--av-leading-body);color:var(--av-ink);font-feature-settings:"kern" 1,"calt" 1;font-optical-sizing:auto;-webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale;text-rendering:optimizeLegibility;-webkit-text-size-adjust:100%;text-size-adjust:100%;overflow-wrap:break-word;}
.av-app{background:var(--av-canvas);min-height:100vh;position:relative;isolation:isolate;}
.av-app :where(h1,h2,h3,h4,h5,h6,p,ul,ol,dl,dd,figure,blockquote,pre,table){margin:0;}
.av-app :where(h1,h2,h3,h4,h5,h6){font-weight:620;line-height:var(--av-leading-snug);letter-spacing:-0.012em;text-wrap:balance;}
.av-app :where(p,li,dd){text-wrap:pretty;}
.av-app :where(ul,ol){padding-inline-start:1.25em;}
.av-app :where(a){color:var(--av-accent-ink);text-decoration-thickness:0.06em;text-underline-offset:0.18em;text-decoration-color:var(--av-accent-line);}
.av-app :where(a:hover){text-decoration-color:currentColor;}
.av-app :where(code,kbd,samp,pre){font-family:var(--av-mono);font-size:0.9em;}
.av-app :where(button,input,select,textarea){font:inherit;color:inherit;}
.av-app :where(button){cursor:pointer;}
.av-app :where(table){border-collapse:collapse;font-variant-numeric:tabular-nums;}
.av-app :where(svg){overflow:visible;}
.av-app ::selection{background:var(--av-accent-soft);color:inherit;}
.av-app :where(:focus-visible),.av-layer :where(:focus-visible){outline:2px solid var(--av-accent);outline-offset:2px;border-radius:4px;}
.av-app :where([hidden]){display:none !important;}
.av-num{font-variant-numeric:tabular-nums;font-feature-settings:"tnum" 1,"kern" 1;}
${onFill}
.av-sr{position:absolute !important;width:1px !important;height:1px !important;padding:0 !important;margin:-1px !important;overflow:hidden !important;clip:rect(0 0 0 0) !important;white-space:nowrap !important;border:0 !important;}
table.av-sr{table-layout:fixed !important;}
table.av-sr caption{position:absolute !important;}
table.av-sr :is(th,td){padding:0 !important;border:0 !important;}
@media (prefers-reduced-motion: reduce){.av-app *,.av-app *::before,.av-app *::after,.av-layer *,.av-layer *::before,.av-layer *::after{animation-duration:1ms !important;animation-iteration-count:1 !important;transition-duration:1ms !important;scroll-behavior:auto !important;}}
`;
}
