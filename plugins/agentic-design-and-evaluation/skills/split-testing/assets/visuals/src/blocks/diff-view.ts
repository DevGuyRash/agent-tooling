/** A line diff as a table: line numbers on both sides, a sign that does not rely on color, word-level marks inside
 * replaced lines, and unchanged stretches folded. A fold never opens in place: the whole diff opens in the inspector,
 * so revealing lines never moves the page, and print shows every line. */
import type { DiffLine } from "../diff";
import { diffRuns, wordDiff } from "../diff";
import { esc, fmtInt } from "../core";
import { icon } from "../ui";

function pieces(ps: Array<{ text: string; changed: boolean }>, cls: string): string {
  return ps.map(p => p.changed ? '<mark class="' + cls + '">' + esc(p.text) + '</mark>' : esc(p.text)).join("");
}

/** name: the region's name while it scrolls, which says which texts it compares. */
export function diffBody(lines: readonly DiffLine[], name = "Line by line difference"): { html: string; rows: number } {
  const runs = diffRuns(lines, 3, 6);
  let rows = 0;
  const row = (l: DiffLine, textHtml?: string) => {
    rows++;
    const sign = l.op === "add" ? "+" : l.op === "del" ? "−" : "";
    const word = l.op === "add" ? "added" : l.op === "del" ? "removed" : "unchanged";
    return '<tr class="av-dl av-dl--' + l.op + '"><td class="av-dl-n" aria-hidden="true">' + (l.a ?? "") + '</td><td class="av-dl-n" aria-hidden="true">' + (l.b ?? "") + '</td><td class="av-dl-m" aria-hidden="true">' + sign + '</td><td class="av-dl-t"><span class="av-sr">' + word + ': </span>' + (textHtml ?? esc(l.text)) + '</td></tr>';
  };
  const render = (ls: readonly DiffLine[]) => {
    let out = "";
    for (let i = 0; i < ls.length; i++) {
      // A stretch of removed lines followed by added ones: pair them for word marks.
      if (ls[i].op === "del") {
        let j = i; while (j < ls.length && ls[j].op === "del") j++;
        let k = j; while (k < ls.length && ls[k].op === "add") k++;
        const dels = ls.slice(i, j), adds = ls.slice(j, k);
        const marks = dels.map((d, x) => x < adds.length ? wordDiff(d.text, adds[x].text) : null);
        out += dels.map((d, x) => row(d, marks[x] ? pieces(marks[x]!.before, "av-wd-del") : undefined)).join("");
        out += adds.map((a, x) => row(a, x < marks.length && marks[x] ? pieces(marks[x]!.after, "av-wd-add") : undefined)).join("");
        i = k - 1;
        continue;
      }
      out += row(ls[i]);
    }
    return out;
  };
  const html = '<div class="av-diff" data-av-diff><div class="av-table-wrap" data-av-scroll="' + esc(name) + '"><table class="av-difftable">' + runs.map(r => r.fold
    ? '<tbody class="av-dl-foldrow"><tr><td colspan="4"><button type="button" class="av-dl-foldbtn" data-av-diff-open>' + icon("chevron-down") + fmtInt(r.lines.length) + ' unchanged lines</button></td></tr></tbody><tbody class="av-dl-fold" data-av-fold hidden>' + render(r.lines) + '</tbody>'
    : '<tbody>' + render(r.lines) + '</tbody>').join("") + '</table></div></div>';
  return { html, rows };
}
