/** A line diff as markup, shared by every view that shows one (setup, alternatives, diff): each line with its number in
 * both texts and its sign, the words that changed where a removed line is replaced by an added one, and long unchanged
 * stretches folded behind their count. */
import { esc, fmtInt } from "../core";
import { diffRuns, DiffLine, wordDiff } from "../diff";

function diffRow(l: DiffLine, pieces?: Array<{ text: string; changed: boolean }>): string {
  const sign = l.op === "add" ? "+" : l.op === "del" ? "−" : "", word = l.op === "add" ? "Added: " : l.op === "del" ? "Removed: " : "";
  const body = pieces ? pieces.map(p => p.changed ? `<mark class="av-diff-word">${esc(p.text)}</mark>` : esc(p.text)).join("") : esc(l.text);
  return `<div class="av-diff-row av-diff-row--${l.op}"><span class="av-diff-n" aria-hidden="true">${l.a ?? ""}</span><span class="av-diff-n" aria-hidden="true">${l.b ?? ""}</span><span class="av-diff-sign" aria-hidden="true">${sign}</span><span class="av-diff-text">${word ? `<span class="av-sr">${word}</span>` : ""}${body}</span></div>`;
}

/** Rows for a run of diff lines; a removed line directly replaced by an added one marks the words that changed. */
function diffRows(lines: readonly DiffLine[]): string {
  let out = "";
  for (let i = 0; i < lines.length;) {
    if (lines[i].op !== "del") { out += diffRow(lines[i]); i++; continue; }
    let d = i; while (d < lines.length && lines[d].op === "del") d++;
    let e = d; while (e < lines.length && lines[e].op === "add") e++;
    const dels = lines.slice(i, d), adds = lines.slice(d, e), words = dels.map((l, k) => k < adds.length ? wordDiff(l.text, adds[k].text) : null);
    out += dels.map((l, k) => diffRow(l, words[k]?.before)).join("") + adds.map((l, k) => diffRow(l, words[k]?.after)).join("");
    i = e;
  }
  return out;
}

/** A whole diff's rows, unchanged stretches folded, and how many rows it shows before any fold is opened. */
export function diffBody(lines: readonly DiffLine[]): { html: string; rows: number } {
  const runs = diffRuns(lines);
  return {
    rows: runs.reduce((n, r) => n + (r.fold ? 1 : r.lines.length), 0),
    html: runs.map(r => r.fold
      ? `<details class="av-diff-fold"><summary><span>${esc(`${fmtInt(r.lines.length)} unchanged ${r.lines.length === 1 ? "line" : "lines"}`)}</span></summary>${diffRows(r.lines)}</details>`
      : diffRows(r.lines)).join(""),
  };
}
