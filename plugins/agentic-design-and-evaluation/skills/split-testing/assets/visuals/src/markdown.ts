/** A small, safe Markdown reader for recorded messages and author prose. Nothing in the input can become markup:
 * every character is escaped and only the structures below are built, so evidence stays evidence.
 *
 * Blocks: paragraphs (a single line break is kept as a break, as chat messages and comments mean it), ATX and setext
 * headings (drawn as styled lines, never as document headings, so a message cannot reshape the report's outline),
 * fenced code, block quotes, nested bullet, ordered and task lists, thematic breaks and GitHub tables. A table needs a
 * header row and a delimiter row with the same number of cells, so a short pipe-separated answer such as "42|71|26"
 * stays exactly that answer; a line with more cells than the header ends the table, so an answer right after one does
 * too. Indented code (four columns, outside a paragraph) is code too, and tabs are kept as written.
 * Inline: code spans, strong, emphasis (an underscore inside a word is a character, so snake_case survives),
 * strikethrough and backslash escapes. The reader is offline and its text is evidence, so nothing in it can send the
 * reader elsewhere: a link shows its text with its address beside it, an image shows its description and address, and
 * a web address is plain text that emphasis cannot reach into. Only a link to a place in this document ("#id") stays a
 * link. HTML in the source is shown as written. */
import { escapeText } from "./core";

const esc = (s: string): string => s === "" ? "" : escapeText(s);
/** A destination inside this document: the only kind of link the reader keeps. */
const IN_DOCUMENT = /^#[A-Za-z][A-Za-z0-9_.:-]*$/;
/** An address shown as text beside what it was attached to. */
const address = (url: string): string => '<span class="av-md-url">(' + esc(url) + ')</span>';

// ------------------------------------------------------------------ inline

const PUNCT = /[!-/:-@[-\`{-~\u2000-\u206F\u2E00-\u2E7F]/;
const isSpace = (c: string | undefined): boolean => c === undefined || /\s/.test(c);
const isPunct = (c: string | undefined): boolean => c !== undefined && PUNCT.test(c);
const isWordChar = (c: string | undefined): boolean => c !== undefined && /[\p{L}\p{N}]/u.test(c);

interface Delim { char: string; count: number; at: number; open: boolean; close: boolean }

/** Inline Markdown to HTML. */
export function markdownInline(source: string): string {
  if (typeof source !== "string" || !source) return "";
  return renderInline(source);
}

function renderInline(src: string): string {
  // Pass 1: split into literal text, code spans, links and autolinks; collect emphasis delimiters in the text.
  type Tok = { kind: "text"; text: string } | { kind: "html"; html: string } | { kind: "delim"; d: Delim };
  const toks: Tok[] = [];
  let buf = "";
  const flush = () => { if (buf) { toks.push({ kind: "text", text: buf }); buf = ""; } };
  let i = 0;
  while (i < src.length) {
    const c = src[i];
    if (c === "\\" && i + 1 < src.length && isPunct(src[i + 1])) { buf += src[i + 1]; i += 2; continue; }
    if (c === "\`") {
      let n = 0; while (src[i + n] === "\`") n++;
      const fence = "\`".repeat(n);
      let j = i + n, end = -1;
      while (j < src.length) {
        const k = src.indexOf(fence, j);
        if (k < 0) break;
        if (src[k + n] !== "\`" && src[k - 1] !== "\`") { end = k; break; }
        j = k + 1;
      }
      if (end >= 0) {
        flush();
        let code = src.slice(i + n, end).replace(/\n/g, " ");
        if (code.length > 2 && code[0] === " " && code[code.length - 1] === " " && code.trim()) code = code.slice(1, -1);
        toks.push({ kind: "html", html: `<code class="av-md-code">${esc(code)}</code>` });
        i = end + n; continue;
      }
      buf += fence; i += n; continue;
    }
    if (c === "!" && src[i + 1] === "[") {
      const link = parseLink(src, i + 1);
      if (link) { flush(); toks.push({ kind: "html", html: '<span class="av-md-image">[image' + (link.text ? ": " + esc(link.text) : "") + "]</span> " + address(link.url) }); i = link.end; continue; }
    }
    if (c === "[") {
      const link = parseLink(src, i);
      if (link) {
        flush();
        const inner = renderInline(link.text);
        toks.push({ kind: "html", html: IN_DOCUMENT.test(link.url) ? '<a href="' + esc(link.url) + '">' + inner + "</a>" : link.text.trim() === link.url ? address(link.url) : inner + " " + address(link.url) });
        i = link.end; continue;
      }
    }
    if (c === "<") {
      const m = /^<((?:https?:\/\/|mailto:)[^\s<>]+)>/i.exec(src.slice(i));
      if (m) { flush(); toks.push({ kind: "html", html: esc(m[1]) }); i += m[0].length; continue; }
    }
    if ((c === "h" || c === "H") && (i === 0 || !isWordChar(src[i - 1]))) {
      const m = /^https?:\/\/[^\s<>"'\`]+/i.exec(src.slice(i));
      if (m) {
        let url = m[0];
        // Kept whole, so an underscore or asterisk in it stays a character. Trailing punctuation belongs to the
        // sentence, and an unbalanced closing parenthesis to the text around it.
        while (/[.,;:!?'")\]]$/.test(url) && !(url.endsWith(")") && (url.match(/\(/g) || []).length >= (url.match(/\)/g) || []).length)) url = url.slice(0, -1);
        flush(); toks.push({ kind: "html", html: esc(url) });
        i += url.length; continue;
      }
    }
    if (c === "*" || c === "_" || c === "~") {
      let n = 0; while (src[i + n] === c) n++;
      if (c === "~" && n !== 2) { buf += c.repeat(n); i += n; continue; }
      const before = src[i - 1], after = src[i + n];
      const leftFlank = !isSpace(after) && (!isPunct(after) || isSpace(before) || isPunct(before));
      const rightFlank = !isSpace(before) && (!isPunct(before) || isSpace(after) || isPunct(after));
      let open = leftFlank, close = rightFlank;
      if (c === "_") { open = leftFlank && (!rightFlank || isPunct(before)); close = rightFlank && (!leftFlank || isPunct(after)); if (isWordChar(before) && isWordChar(after)) { open = false; close = false; } }
      if (open || close) { flush(); toks.push({ kind: "delim", d: { char: c, count: n, at: toks.length, open, close } }); }
      else buf += c.repeat(n);
      i += n; continue;
    }
    buf += c; i++;
  }
  flush();
  // Pass 2: pair delimiters (a simplified CommonMark process: the nearest compatible opener wins).
  const out: string[] = toks.map(t => t.kind === "text" ? esc(t.text) : t.kind === "html" ? t.html : "");
  const delims = toks.map((t, idx) => t.kind === "delim" ? { ...t.d, idx, left: t.d.count } : null).filter((d): d is Delim & { idx: number; left: number } => !!d);
  const openTags: Record<number, string[]> = {}, closeTags: Record<number, string[]> = {};
  for (let ci = 0; ci < delims.length; ci++) {
    const closer = delims[ci];
    if (!closer.close) continue;
    while (closer.left > 0) {
      let found = -1;
      for (let oi = ci - 1; oi >= 0; oi--) {
        const o = delims[oi];
        if (o.char !== closer.char || !o.open || o.left <= 0) continue;
        if ((o.close || closer.open) && (o.count + closer.count) % 3 === 0 && !(o.count % 3 === 0 && closer.count % 3 === 0) && o.char !== "~") continue;
        found = oi; break;
      }
      if (found < 0) break;
      const o = delims[found];
      // Delimiters between the pair can no longer open anything that closes past this point.
      for (let k = found + 1; k < ci; k++) if (delims[k].open) delims[k].open = false;
      const use = closer.char === "~" ? 2 : Math.min(o.left, closer.left) >= 2 ? 2 : 1;
      const tag = closer.char === "~" ? "del" : use === 2 ? "strong" : "em";
      (openTags[o.idx] ||= []).unshift(`<${tag}>`);
      (closeTags[closer.idx] ||= []).push(`</${tag}>`);
      o.left -= use; closer.left -= use;
    }
  }
  for (const d of delims) {
    const rest = d.char.repeat(Math.max(0, d.left));
    // An opener's unused characters stay before its tags; a closer's after.
    out[d.idx] = (closeTags[d.idx] || []).join("") + (d.left > 0 && !closeTags[d.idx] ? esc(rest) : "") + (openTags[d.idx] || []).join("") + (d.left > 0 && closeTags[d.idx] ? esc(rest) : "");
  }
  return out.join("");
}

function parseLink(src: string, at: number): { text: string; url: string; end: number } | null {
  if (src[at] !== "[") return null;
  let depth = 0, j = at;
  for (; j < src.length; j++) {
    if (src[j] === "\\") { j++; continue; }
    if (src[j] === "[") depth++;
    else if (src[j] === "]") { depth--; if (depth === 0) break; }
    else if (src[j] === "\n" && src[j + 1] === "\n") return null;
  }
  if (depth !== 0 || src[j + 1] !== "(") return null;
  let k = j + 2, paren = 0, url = "";
  while (k < src.length && src[k] === " ") k++;
  for (; k < src.length; k++) {
    const ch = src[k];
    if (ch === "(") paren++;
    else if (ch === ")") { if (paren === 0) break; paren--; }
    else if (ch === " " || ch === "\n") break;
    url += ch;
  }
  // An optional title in quotes, then the closing parenthesis.
  const rest = /^\s*(?:"[^"]*"|'[^']*')?\s*\)/.exec(src.slice(k));
  if (!rest || !url) return null;
  return { text: src.slice(at + 1, j), url: url.replace(/^<|>$/g, ""), end: k + rest[0].length };
}

// ------------------------------------------------------------------ blocks

// A backtick fence's info string has no backtick, so a line such as ```x``` is a code span, not an open fence.
const FENCE = /^( {0,3})(?:(\`{3,})([^\`]*)|(~{3,})(.*))$/;
const HEADING = /^ {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$/;
const HR = /^ {0,3}((?:\*[ \t]*){3,}|(?:-[ \t]*){3,}|(?:_[ \t]*){3,})$/;
const BULLET = /^( {0,3})([-*+])([ \t]+|$)(.*)$/;
const ORDERED = /^( {0,3})(\d{1,9})([.)])([ \t]+|$)(.*)$/;
const QUOTE = /^ {0,3}> ?(.*)$/;
const SETEXT = /^ {0,3}(=+|-+)[ \t]*$/;
const blankLine = (l: string) => /^[ \t]*$/.test(l);
/** The columns a line's leading spaces and tabs fill, a tab reaching the next multiple of four. */
function lead(l: string): number {
  let col = 0;
  for (const ch of l) { if (ch === " ") col++; else if (ch === "\t") col += 4 - (col % 4); else break; }
  return col;
}
/** The line without its first n columns of indentation; a tab that reaches past them leaves its remainder as spaces,
 * and every other character, tabs inside code included, is kept as written. */
function dropLead(l: string, n: number): string {
  let col = 0, k = 0;
  while (k < l.length && col < n && (l[k] === " " || l[k] === "\t")) { col += l[k] === " " ? 1 : 4 - (col % 4); k++; }
  return " ".repeat(Math.max(0, col - n)) + l.slice(k);
}

/** Cells of a table row: pipes split cells, an escaped pipe and a pipe inside a code span do not. */
function splitRow(line: string): string[] {
  let s = line.trim();
  if (s.startsWith("|")) s = s.slice(1);
  if (s.endsWith("|") && !s.endsWith("\\|")) s = s.slice(0, -1);
  const cells: string[] = [];
  let cur = "", code = 0;
  for (let i = 0; i < s.length; i++) {
    const ch = s[i];
    if (ch === "\\" && s[i + 1] === "|") { cur += "|"; i++; continue; }
    if (ch === "\`") { let n = 0; while (s[i + n] === "\`") n++; code = code === n ? 0 : code || n; cur += "\`".repeat(n); i += n - 1; continue; }
    if (ch === "|" && !code) { cells.push(cur.trim()); cur = ""; continue; }
    cur += ch;
  }
  cells.push(cur.trim());
  return cells;
}
const DELIM_CELL = /^:?-+:?$/;
function delimiterRow(line: string): Array<"left" | "right" | "center" | null> | null {
  if (!line.includes("-")) return null;
  const t = line.trim();
  if (!t.includes("|") && !/^:?-+:?$/.test(t)) return null;
  const cells = splitRow(line);
  if (!cells.length || !cells.every(c => DELIM_CELL.test(c))) return null;
  return cells.map(c => c.startsWith(":") && c.endsWith(":") ? "center" : c.endsWith(":") ? "right" : c.startsWith(":") ? "left" : null);
}

/** How a table cell holds its text. A value of up to 20 characters (a sum, a time, a name) keeps its line, so the table
 * scrolls before it would break one. Longer text wraps, but never narrower than holds it on about two lines, up to a
 * comfortable column, so a column the table has no room for is not crushed to a word a line. */
export function cellFit(text: string): { cls: string; vars: string } {
  const n = text.trim().length;
  return n <= 20 ? { cls: "is-short", vars: "" } : { cls: "is-text", vars: "--n:" + Math.min(n, 60) };
}

/** How much room a table needs with every word whole, in em: for each column the longest word of its heading or of a
 * cell, or the whole of a value that never breaks (a number). Paper reads it to set the table's type so that every
 * column fits the sheet without a word or a number split (styles/blocks/90-print-motion.css). A table too wide even at
 * the smallest legible type is marked tight: there, and only there, a heading may break inside a word. A heading that
 * leads with a mark (an alternative's glyph) adds its width in em. */
export function tableMeasure(head: string[], rows: string[][], whole: (column: number) => boolean, mark: (column: number) => number = () => 0): string {
  const longest = (s: string) => s.split(/\s+/).reduce((m, w) => Math.max(m, Array.from(w).length), 0);
  const em = head.reduce((sum, h, c) => sum + 1.1 + mark(c) + 0.6 * Math.max(longest(h), ...rows.map(r => {
    const v = (r[c] ?? "").trim();
    return whole(c) ? Array.from(v).length : longest(v);
  })), 0);
  return ' data-av-fit' + (em > 96 ? '="tight"' : "") + ' style="--av-tw:' + em.toFixed(1) + '"';
}

/** A value read as a number (an amount, a share, a duration, a ratio): it keeps its figures together and aligned. */
export const numberLike = (v: string): boolean => /^[\s~≈$€£¥+−-]*\d[\d.,:/]*\s*(%|x|×|s|ms|k|M|h|min)?\s*$/.test(v);

interface Options { depth: number }

/** Block Markdown to HTML. */
export function markdown(source: string): string {
  if (typeof source !== "string" || !source) return "";
  const lines = source.replace(/\r\n?/g, "\n").split("\n");
  return blocks(lines, { depth: 0 });
}

function blocks(lines: string[], opts: Options): string {
  const out: string[] = [];
  let i = 0;
  let para: string[] = [];
  const endPara = () => {
    if (!para.length) return;
    out.push(`<p>${para.map(l => renderInline(l.replace(/^[ \t]+/, "").replace(/[ \t]+$/, ""))).join("<br>")}</p>`);
    para = [];
  };
  while (i < lines.length) {
    const line = lines[i];
    if (blankLine(line)) { endPara(); i++; continue; }
    // Fenced code.
    const fence = FENCE.exec(line);
    if (fence) {
      endPara();
      const marker = fence[2] || fence[4], indent = fence[1].length, lang = (fence[2] ? fence[3] : fence[5]).trim().split(/\s/)[0];
      const body: string[] = [];
      i++;
      while (i < lines.length && !new RegExp(`^ {0,3}${marker[0] === "\`" ? "\`" : "~"}{${marker.length},}[ \t]*$`).test(lines[i])) {
        body.push(dropLead(lines[i], Math.min(indent, lead(lines[i]))));
        i++;
      }
      i++;
      out.push(`<div class="av-md-pre">${lang ? `<span class="av-md-lang">${esc(lang)}</span>` : ""}<pre data-av-scroll="Code${lang ? " in " + esc(lang) : ""}"><code>${esc(body.join("\n"))}</code></pre></div>`);
      continue;
    }
    // Indented code: four columns in, where no paragraph is open to continue.
    if (!para.length && lead(line) >= 4) {
      const body: string[] = [];
      while (i < lines.length && (lead(lines[i]) >= 4 || blankLine(lines[i]))) { body.push(dropLead(lines[i], 4)); i++; }
      while (body.length && blankLine(body[body.length - 1])) { body.pop(); i--; }
      out.push(`<div class="av-md-pre"><pre data-av-scroll="Code"><code>${esc(body.join("\n"))}</code></pre></div>`);
      continue;
    }
    // Setext heading: a paragraph line followed by === or ---.
    if (para.length === 1 && SETEXT.test(line) && !/^ {0,3}-+[ \t]*$/.test(para[0])) {
      const level = line.trim()[0] === "=" ? 1 : 2;
      out.push(`<p class="av-md-h av-md-h${level}">${renderInline(para[0].trim())}</p>`);
      para = []; i++; continue;
    }
    const heading = HEADING.exec(line);
    if (heading) {
      endPara();
      out.push(`<p class="av-md-h av-md-h${heading[1].length}">${renderInline(heading[2] || "")}</p>`);
      i++; continue;
    }
    if (HR.test(line) && !(para.length && /^ {0,3}-+[ \t]*$/.test(line))) { endPara(); out.push('<hr class="av-md-hr">'); i++; continue; }
    // Table: a header row, then a delimiter row with the same number of cells.
    if (line.includes("|") && i + 1 < lines.length) {
      const aligns = delimiterRow(lines[i + 1]);
      const head = splitRow(line);
      if (aligns && aligns.length === head.length && !(head.length === 1 && !line.trim().startsWith("|"))) {
        endPara();
        const rows: string[][] = [];
        i += 2;
        // A line with more cells than the header is not a row of this table: its extra fields would be lost, so it ends
        // the table and stays text as written.
        while (i < lines.length && !blankLine(lines[i]) && lines[i].includes("|") && splitRow(lines[i]).length <= head.length) { rows.push(splitRow(lines[i])); i++; }
        // A heading wraps when it must; a value keeps the fit cellFit gives it.
        // A column whose every value reads as a number keeps each one whole and its figures aligned.
        const numeric = head.map((_, k) => rows.some(r => (r[k] ?? "").trim()) && rows.every(r => !(r[k] ?? "").trim() || numberLike(r[k])));
        const cell = (tag: "th" | "td", text = "", k: number) => {
          const fit = tag === "td" ? cellFit(text) : { cls: "", vars: "" };
          const cls = [fit.cls, tag === "td" && numeric[k] ? "is-num" : ""].filter(Boolean).join(" ");
          const style = [aligns[k] ? "text-align:" + aligns[k] : "", fit.vars].filter(Boolean).join(";");
          return `<${tag}${tag === "th" ? ' scope="col"' : ""}${cls ? ` class="${cls}"` : ""}${style ? ` style="${style}"` : ""}>${renderInline(text)}</${tag}>`;
        };
        // Named by its first columns, so a reader moving between regions knows which table this is.
        const name = "Table: " + head.slice(0, 3).map(h => renderInline(h).replace(/<[^>]*>/g, "")).join(", ") + (head.length > 3 ? ", …" : "");
        out.push(`<div class="av-md-table" data-av-scroll="${name}"><table${tableMeasure(head, rows, k => numeric[k])}><thead><tr>${head.map((h, k) => cell("th", h, k)).join("")}</tr></thead><tbody>${rows.map(r => `<tr>${head.map((_, k) => cell("td", r[k], k)).join("")}</tr>`).join("")}</tbody></table></div>`);
        continue;
      }
    }
    // Block quote.
    if (QUOTE.test(line)) {
      endPara();
      const inner: string[] = [];
      while (i < lines.length && (QUOTE.test(lines[i]) || (!blankLine(lines[i]) && inner.length && !blankLine(inner[inner.length - 1]) && !FENCE.test(lines[i]) && !HEADING.test(lines[i])))) {
        const m = QUOTE.exec(lines[i]);
        inner.push(m ? m[1] : lines[i]);
        i++;
      }
      out.push(`<blockquote class="av-md-quote">${opts.depth > 8 ? esc(inner.join("\n")) : blocks(inner, { depth: opts.depth + 1 })}</blockquote>`);
      continue;
    }
    // Lists.
    const bullet = BULLET.exec(line), ordered = ORDERED.exec(line);
    if ((bullet && !(para.length && bullet[4] === "")) || (ordered && (!para.length || ordered[2] === "1"))) {
      endPara();
      const isOrdered = !bullet;
      const items: string[][] = [];
      const start = ordered ? Number(ordered[2]) : 1;
      let markerChar = bullet ? bullet[2] : ordered![3];
      while (i < lines.length) {
        const b = BULLET.exec(lines[i]), o = ORDERED.exec(lines[i]);
        const m = isOrdered ? o : b;
        if (!m || (isOrdered ? o![3] !== markerChar : b![2] !== markerChar)) break;
        const indent = isOrdered ? o![1].length + o![2].length + 1 + Math.max(1, o![4].length) : b![1].length + 1 + Math.max(1, b![3].length);
        const first = isOrdered ? o![5] : b![4];
        const item = [first];
        i++;
        // Continuation: indented lines, and blank lines followed by indented lines.
        while (i < lines.length) {
          const l = lines[i];
          if (blankLine(l)) {
            let k = i + 1; while (k < lines.length && blankLine(lines[k])) k++;
            if (k < lines.length && lead(lines[k]) >= Math.min(indent, 4) && !(BULLET.test(lines[k]) && lead(lines[k]) < indent)) { while (i < k) { item.push(""); i++; } continue; }
            break;
          }
          const cols = lead(l);
          if (cols >= Math.min(indent, 4)) { item.push(dropLead(l, Math.min(cols, indent))); i++; continue; }
          // A lazy continuation line of the item's paragraph.
          if (!BULLET.test(l) && !ORDERED.test(l) && !QUOTE.test(l) && !FENCE.test(l) && !HEADING.test(l) && !HR.test(l) && item.length && !blankLine(item[item.length - 1])) { item.push(l); i++; continue; }
          break;
        }
        items.push(item);
        markerChar = isOrdered ? o![3] : b![2];
      }
      const tight = items.every(it => !it.slice(0, -1).some(blankLine));
      const li = items.map(it => {
        let text = it;
        let task = "";
        const t = /^\[([ xX])\][ \t]+/.exec(text[0] || "");
        if (t) { task = `<span class="av-md-task" data-done="${t[1] !== " "}" aria-hidden="true">${t[1] !== " " ? "✓" : ""}</span><span class="av-sr">${t[1] !== " " ? "Done: " : "Not done: "}</span>`; text = [text[0].slice(t[0].length), ...text.slice(1)]; }
        const inner = opts.depth > 8 ? esc(text.join("\n")) : blocks(text, { depth: opts.depth + 1 });
        const body = tight ? inner.replace(/^<p>([\s\S]*?)<\/p>/, "$1") : inner;
        return `<li${task ? ' class="av-md-taskitem"' : ""}>${task}${body}</li>`;
      }).join("");
      out.push(isOrdered ? `<ol class="av-md-list"${start !== 1 ? ` start="${start}"` : ""}>${li}</ol>` : `<ul class="av-md-list">${li}</ul>`);
      continue;
    }
    para.push(line);
    i++;
  }
  endPara();
  return out.join("");
}

/** Whether text uses Markdown structure a reader would see rendered differently from the source: then views offer
 * both the rendered text and the exact source. */
export function hasMarkdown(source: string): boolean {
  if (typeof source !== "string" || !source) return false;
  return /(^|\n) {0,3}(#{1,6} |[-*+] |\d{1,9}[.)] |> |\`{3}|~{3})|\*\*[^*\n]+\*\*|__[^_\n]+__|(^|[^\w*])\*[^*\s][^*\n]*\*(?!\w)|\`[^\`\n]+\`|\[[^\]\n]+\]\([^)\s]+\)|~~[^~\n]+~~/.test(source)
    || source.split(/\r\n?|\n/).some((l, i, all) => l.includes("|") && i + 1 < all.length && !!delimiterRow(all[i + 1]));
}

/** Author prose: paragraphs separated by blank lines, a list given as an array of paragraphs, inline Markdown
 * within each, and lists where the author wrote them. */
export function proseHtml(text: unknown): string {
  const parts = Array.isArray(text) ? text.filter((x): x is string => typeof x === "string" && !!x.trim()) : typeof text === "string" && text.trim() ? [text] : typeof text === "number" && Number.isFinite(text) ? [String(text)] : [];
  return parts.map(p => markdown(p)).join("");
}
