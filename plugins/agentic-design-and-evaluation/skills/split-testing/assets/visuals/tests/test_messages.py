"""Exercise mixed-format messages through the standalone report the reader opens."""
from __future__ import annotations

import test_browser as browser
from visual_harness import told_spec


class MessageTest(browser.BrowserCase):
    def test_recorded_table_values_and_case_sensitive_units_survive_display(self) -> None:
        columns = ["Test", "mW", "MW", "Offset", "Record ID"]
        values = ["Idle", 0.00045, 0, -12.375, "9007199254740993"]
        spec = told_spec({"title": "Meter readings", "sections": [
            {"title": "Outputs", "blocks": [{"type": "table", "columns": columns, "rows": [values]}]}
        ]})
        page = self.build("--spec", self.trial_file(spec))
        rows = self.drive(page, width=998, script="""
const table = document.querySelector('[data-av-block="table"] table');
return [...table.rows].map(row => [...row.cells].map(cell => cell.innerText.trim()));
""")["result"]
        self.assertEqual(rows, [columns, ["Idle", "0.00045", "0", "-12.375", "9007199254740993"]])

    def test_table_fields_are_literal_even_when_they_look_like_markup(self) -> None:
        cells = ["**text**", "https://example.invalid/report", "[copy](doc)", "x_y_z / `literal`"]
        spec = told_spec({"title": "Transcription", "sections": [
            {"title": "Archive", "blocks": [
                {"type": "table", "columns": cells, "rows": [cells]},
                {"type": "table", "rowHeader": False, "columns": ["Result"], "rows": [[cells[0]]]},
            ]}
        ]})
        result = self.drive(self.build("--spec", self.trial_file(spec)), width=998, script="""
const [a,b] = document.querySelectorAll('[data-av-block="table"] table');
return {
  rows:[...a.rows].map(r => [...r.cells].map(c => c.innerText.trim())),
  links:a.querySelectorAll("a").length,
  defaultHeading:a.tBodies[0].rows[0].cells[0].scope,
  value:b.tBodies[0].rows[0].cells[0].tagName
};
""")["result"]
        self.assertEqual(result, {"rows": [cells, cells], "links": 0, "defaultHeading": "row", "value": "TD"})

    def test_a_record_can_quote_a_link_or_an_image_without_requesting_it(self) -> None:
        source = "See [the terms](https://example.invalid/terms).\n\n![Receipt](https://example.invalid/photo)\n\n`https://example.invalid/code`"
        spec = told_spec({"title": "Evidence", "sections": [
            {"title": "Receipts", "blocks": [{"type": "excerpts", "items": [{"text": source}]}]}
        ]})
        seen = self.drive(self.build("--spec", self.trial_file(spec)), width=998, script="""
const message = document.querySelector("[data-av-msg]");
const visible = message.innerText;
const external = message.querySelectorAll('img, iframe, a[href]:not([href^="#"])').length;
message.querySelector('[data-av-msg-view=source]').click();
return {visible, external, original:message.querySelector('pre code').textContent};
""")["result"]
        self.assertEqual(seen["external"], 0)
        self.assertEqual(seen["original"], source)
        for word in ("the terms", "Receipt", "https://example.invalid/terms", "https://example.invalid/code"):
            self.assertIn(word, seen["visible"])

    def test_formatted_record_and_literal_answer_remain_distinct(self) -> None:
        message = """**First entry:** `BBA`

| Depot | Quantity | Cost |
|---|---:|---:|
| North | 03 | 1.50 |
| West | 14 | 0.00 |

- **Count:** zero is a recorded price.
- **Correction:** `BAB` is the final entry."""
        items = [
            {"text": message, "source": "Clerk"},
            {"text": "42|71|26|10:20", "source": "Import line"},
            {"text": "| Stop | Count |\n|---|---|\n| East | 01 |\n17|88|73|08:15", "source": "Next import"},
        ]
        spec = told_spec({"title": "Dispatch", "sections": [
            {"title": "Record", "blocks": [{"type": "excerpts", "items": items}]}
        ]})
        page = self.build("--spec", self.trial_file(spec))
        script = """
const visible = el => el.getClientRects().length > 0 && getComputedStyle(el).visibility === 'visible';
const text = el => el.innerText.trim();
const tables = [...document.querySelectorAll('table')].filter(visible);
const lines = document.body.innerText;
const result = {
  rows: tables.map(t => [...t.rows].map(r => [...r.cells].map(text))),
  codes: [...document.querySelectorAll('code')].filter(visible).map(text),
  notes: [...document.querySelectorAll('li')].filter(visible).map(text),
  literal: lines.includes("42|71|26|10:20"),
  adjacent: lines.includes("17|88|73|08:15"),
  raw: lines.includes("**First entry:**") || lines.includes("|---|---:"),
  overflow: document.documentElement.scrollWidth > innerWidth + 1
};
const depot = tables.find(table => table.innerText.includes("Depot"));
if (!depot) return result;
const record = depot.closest("[data-av-msg]");
const source = record.querySelector('pre code');
const other = [...document.querySelectorAll("[data-av-msg]")].find(el => el.innerText.includes("42|71"));
const top = () => other.getBoundingClientRect().top + scrollY;
const before = top();
const show = async mode => {
  record.querySelector('[data-av-msg-view="' + mode + '"]').click();
  await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
};
await show('source');
result.source = visible(source) ? source.textContent : null;
result.shift = top() - before;
await show('rendered');
result.restored = !visible(source) && visible(depot);
return result;
"""
        for width in (998, 360):
            with self.subTest(width=width):
                actual = self.drive(page, width=width, height=905, script=script)["result"]
                self.assertIn([["Depot", "Quantity", "Cost"], ["North", "03", "1.50"], ["West", "14", "0.00"]], actual["rows"])
                self.assertIn("BBA", actual["codes"])
                self.assertIn("BAB", actual["codes"])
                self.assertIn("Count: zero is a recorded price.", actual["notes"])
                self.assertIn("Correction: BAB is the final entry.", actual["notes"])
                self.assertTrue(actual["literal"])
                self.assertTrue(actual["adjacent"])
                self.assertFalse(actual["raw"])
                self.assertFalse(actual["overflow"])
                self.assertEqual(actual["source"], message)
                self.assertLessEqual(abs(actual["shift"]), 1)
                self.assertTrue(actual["restored"])

    def test_one_message_can_use_the_available_width_for_a_table(self) -> None:
        header = ["Site", "Opening count", "Correction", "Dispatch", "Gross mass", "Container"]
        rows = [["A", "23 + 11 = 34", "+3", "5", "42 kg", "Small"],
                ["B", "12 + 36 = 48", "+2", "1", "51 kg", "Large"]]
        source = "**Revised counts**\n\n" + "\n".join("| " + " | ".join(r) + " |" for r in [header, ["---"] * len(header), *rows])
        items = [{"source": "Auditor · full calculation", "text": source}, {"source": "Order desk · final answer", "text": "SL"}]
        spec = told_spec({"title": "Counter check", "sections": [
            {"title": "Orders", "blocks": [{"type": "excerpts", "items": items}]}
        ]})
        page = self.build("--spec", self.trial_file(spec))
        script = """
await document.fonts.ready;
const table = document.querySelector('[data-av-msg] table');
let container = table.parentElement;
while (container !== document.body && !/auto|scroll/.test(getComputedStyle(container).overflowX))
  container = container.parentElement;
const data = [...table.rows].map(row => [...row.cells].map(cell => cell.innerText.trim()));
const last = table.rows[1].cells[5];
const first = table.rows[1].cells[0];
const fits = last.getBoundingClientRect().right <= container.getBoundingClientRect().right + 1 &&
             first.getBoundingClientRect().left >= container.getBoundingClientRect().left - 1;
container.scrollLeft = container.scrollWidth;
const right = last.getBoundingClientRect().right;
return {data, fits, last:right <= innerWidth && right <= container.getBoundingClientRect().right+1,
        local:document.documentElement.scrollWidth <= innerWidth+1, keyboard:fits || container.tabIndex>=0};
"""
        for width in (983, 1392, 360):
            with self.subTest(width=width):
                state = self.drive(page, width=width, script=script)["result"]
                self.assertEqual(state["data"], [header, *rows])
                self.assertTrue(state["last"] and state["local"] and state["keyboard"], state)
                if width >= 983:
                    self.assertTrue(state["fits"], "usable space next to a short answer must not be lost to horizontal scrolling")
