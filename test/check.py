#!/usr/bin/env python3
"""Browser checks for parallel-plots (headless Chromium via Playwright).

    pip install playwright && playwright install chromium
    python3 test/check.py            # exits 1 on failure

Serves the repository on a free local port and checks, on the examples:

- no JavaScript errors;
- dimension inference (the minimal example);
- continuity: in every band with ribbons of the same kind (coloured or
  grey) on both sides, each colour covers the same x ranges on the band's
  top and bottom edge (flows run straight through a band);
- alignment: every selected coloured ribbon or line end lies inside a fill
  of its colour (or the neutral fill), and the ribbons of a segment fill it
  exactly;
- grey connections: only connections between categorical bands are
  coloured; lines to numbers are grey, one per item and value;
- no horizontal overflow at phone width;
- saving and restoring the state;
- the breakdown band below a selected "Other", nested and restored;
- the API: setColorBy, setSegmentOrder, setActive, setContext, selected,
  filtered, clearFilters, and hiding the view;
- the designs (hybrid, lines, ribbons, bundled, adaptive), their metrics,
  and the colour split of multi-valued items between categorical bands;
- histograms for whole numbers, plain axes for other numbers, and sets of
  numbers (lines split and go through every value);
- maps: inferred locations, land, a point per location, lines ending at
  their points, scrolling around the earth (drag and wheel), box filters
  (also across 180°), and their state;
- real data (Nobel laureates): inferred bands, sets, formatting, and a
  histogram for distinct values that crowd on the axis;
- real data at scale (MovieLens): ribbons stay whole where sets meet.
"""

import functools
import http.server
import pathlib
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent

CONTINUITY = """() => {
  const nums = d => d.match(/-?\\d+(\\.\\d+)?(e-?\\d+)?/g).map(Number)
  const ribs = [...document.querySelectorAll('path.parallel-plots-ribbon')].map(e => e.__data__)
  const rows = [...document.querySelectorAll('g.parallel-plots-row')].map(e => e.__data__)
  const merge = ivs => {
    ivs.sort((a, b) => a[0] - b[0])
    const o = []
    for (const iv of ivs) {
      const l = o[o.length - 1]
      if (l && iv[0] - l[1] < 1e-3) l[1] = Math.max(l[1], iv[1]); else o.push(iv.slice())
    }
    return o
  }
  let bad = 0
  for (const row of rows) {
    const top = ribs.filter(r => r.info.lower === row)
    const bot = ribs.filter(r => r.info.upper === row)
    // A categorical band between coloured and grey ribbons changes colours.
    if (!top.length || !bot.length || top[0].neutral !== bot[0].neutral) continue
    const cov = (list, f) => {
      const m = new Map()
      for (const r of list) {
        const k = r.selected + ':' + r.color
        if (!m.has(k)) m.set(k, [])
        m.get(k).push(f(nums(r.d)))
      }
      return new Map([...m].map(([k, v]) => [k, merge(v)]))
    }
    const T = cov(top, m => [m[6], m[8]])
    const B = cov(bot, m => [m[0], m[14]])
    for (const k of new Set([...T.keys(), ...B.keys()])) {
      const a = JSON.stringify((T.get(k) || []).map(v => v.map(x => x.toFixed(2))))
      const b = JSON.stringify((B.get(k) || []).map(v => v.map(x => x.toFixed(2))))
      if (a !== b) bad++
    }
  }
  return bad
}"""

ALIGNMENT = """() => {
  const palette = new Map()
  document.querySelectorAll('.parallel-plots-connections path').forEach(e => {
    const d = e.__data__
    if (d.selected) palette.set(d.color, e.getAttribute(d.kind === 'ribbon' ? 'fill' : 'stroke'))
  })
  const nums = d => d.match(/-?\\d+(\\.\\d+)?(e-?\\d+)?/g).map(Number)
  const fillsOf = el => [...el.querySelectorAll('rect.parallel-plots-segment-fill')].map(r => ({
    c: r.getAttribute('fill'), neutral: r.classList.contains('parallel-plots-selected-fill'),
    x0: +r.getAttribute('x'), x1: +r.getAttribute('x') + +r.getAttribute('width'),
  }))
  const shapes = [...document.querySelectorAll('.parallel-plots-connections path')].map(e => e.__data__)
  let checked = 0, bad = 0, widthBad = 0
  for (const el of document.querySelectorAll('g.parallel-plots-row')) {
    const row = el.__data__
    const boxes = []
    if (row.dim.type === 'categorical') {
      const gs = [...el.querySelectorAll('g.parallel-plots-segment')]
      row.segments.forEach((s, k) => boxes.push({ x0: s.x0, x1: s.x1, seg: s.seg, fills: fillsOf(gs[k]) }))
    } else if (row.dim.hasMissing) {
      boxes.push({ x0: row.naX0, x1: row.naX1, fills: fillsOf(el.querySelector('.parallel-plots-na')) })
    }
    for (const side of ['upper', 'lower']) {
      const ends = shapes.filter(sh => sh.info[side] === row).map(sh => {
        const m = nums(sh.d)
        const iv = sh.kind === 'ribbon'
          ? (side === 'upper' ? [m[0], m[14]] : [m[6], m[8]])
          : (side === 'upper' ? [m[0], m[0]] : [m[m.length - 2], m[m.length - 2]])
        const seg = sh.kind === 'ribbon' ? (side === 'upper' ? sh.info.segA : sh.info.segB) : undefined
        return { iv, seg, sel: sh.selected, color: sh.color, kind: sh.kind, neutral: sh.neutral }
      })
      for (const b of boxes) {
        const inBox = ends.filter(e => e.iv[0] >= b.x0 - 0.01 && e.iv[1] <= b.x1 + 0.01)
        if (b.seg !== undefined && inBox.some(e => e.kind === 'ribbon')) {
          const w = inBox.filter(e => e.seg === b.seg).reduce((a, e) => a + e.iv[1] - e.iv[0], 0)
          if (Math.abs(w - (b.x1 - b.x0)) > 0.05) widthBad++
        }
        for (const e of inBox.filter(e => e.sel)) {
          checked++
          if (e.neutral) continue // grey: any part of the box
          const pal = palette.get(e.color)
          if (!b.fills.some(f => (f.neutral || f.c === pal) && e.iv[0] >= f.x0 - 0.01 && e.iv[1] <= f.x1 + 0.01)) bad++
        }
      }
    }
  }
  return { checked, bad, widthBad }
}"""

failures = []


def expect(cond, message):
    print(("ok    " if cond else "FAIL  ") + message)
    if not cond:
        failures.append(message)


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    handler = functools.partial(Quiet, directory=str(ROOT))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def open_page(browser, url, width=1200):
    page = browser.new_page(viewport={"width": width, "height": 1000})
    page.errors = []
    page.on("pageerror", lambda e: page.errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and page.errors.append(m.text))
    page.goto(url)
    page.wait_for_selector("g.parallel-plots-row")
    page.wait_for_timeout(800)
    return page


def check_geometry(page, label):
    page.wait_for_timeout(700)  # transitions
    expect(page.evaluate(CONTINUITY) == 0, f"{label}: flows continue through bands")
    a = page.evaluate(ALIGNMENT)
    expect(a["checked"] > 0 and a["bad"] == 0 and a["widthBad"] == 0,
           f"{label}: connection ends line up with fills ({a})")


def row(page, label):
    return page.locator("g.parallel-plots-row").filter(has=page.locator(f"text={label}")).first


def click_other(page, key):
    page.evaluate("""key => {
      const el = [...document.querySelectorAll('g.parallel-plots-row')].find(e => e.__data__.key === key)
      const k = el.__data__.segments.findIndex(s => s.seg === '\\u0000other')
      el.querySelectorAll('g.parallel-plots-segment')[k].dispatchEvent(new MouseEvent('click'))
    }""", key)


def main():
    server = serve()
    base = f"http://127.0.0.1:{server.server_address[1]}/examples"
    with sync_playwright() as p:
        browser = p.chromium.launch()

        page = open_page(browser, f"{base}/index.html")
        check_geometry(page, "household")
        row(page, "Room").locator("g.parallel-plots-segment").nth(1).dispatch_event("click")
        check_geometry(page, "household, room filter")
        expect(page.evaluate("plots.selected().length") < 325, "room filter selects fewer items")
        row(page, "Container").locator(".parallel-plots-color-toggle").click()
        check_geometry(page, "household, coloured by container")
        row(page, "Container").locator(".parallel-plots-color-toggle").click()
        check_geometry(page, "household, no colours")
        expect(page.locator(".parallel-plots-legend-entry").count() == 0, "second click turns colours off")
        page.evaluate("plots.setColorBy('value')")
        check_geometry(page, "household, coloured by value")
        page.evaluate("plots.setSegmentOrder('size')")
        check_geometry(page, "household, size order")
        page.evaluate("plots.setActive(['room', 'category', 'quantity', 'age'])")
        page.wait_for_timeout(700)
        keys = page.evaluate("[...document.querySelectorAll('g.parallel-plots-row')].map(e => e.__data__.key)")
        expect(keys == ["room", "category", "quantity", "age"], f"setActive sets the bands ({keys})")
        check_geometry(page, "household, other bands")
        # A redraw while bands fade in must not leave them (half) transparent.
        page.evaluate("plots.setActive(['room', 'category', 'container']); setTimeout(() => plots.setColorBy('room'), 60)")
        page.wait_for_timeout(1000)
        faint = page.evaluate("""[...document.querySelectorAll('g.parallel-plots-row, .parallel-plots-connections path')]
          .filter(e => getComputedStyle(e).opacity !== '1').length""")
        expect(faint == 0, f"redraw during fade in: everything opaque ({faint} faint)")
        page.evaluate("plots.clearFilters()")
        page.wait_for_timeout(300)
        expect(page.evaluate("plots.selected().length") == 325, "clearFilters selects all items")
        # Save the state, recreate the view from it, compare.
        row(page, "Room").locator("g.parallel-plots-segment").nth(0).dispatch_event("click")
        page.evaluate("plots.setColorBy('container')")
        before = page.evaluate("[plots.selected().length, JSON.stringify(plots.getState())]")
        restored = page.evaluate("""async () => {
          const saved = plots.getState()
          const items = await (await fetch('data/household.json')).json()
          plots.destroy()
          window.plots = createParallelPlots(document.getElementById('plots'), items, {
            dimensions, id: item => item.id, state: JSON.parse(JSON.stringify(saved)),
          })
          return [plots.selected().length, JSON.stringify(plots.getState())]
        }""")
        expect(restored == before, f"state restored ({restored[0]} == {before[0]} selected)")
        page.evaluate("""plots.setState({ active: ['nope', 'room', 'value'], filters: [
          { key: 'room', values: ['No such room'] }, { key: 'nope', values: ['x'] }, { key: 'value', range: [10, 20] }] })""")
        st = page.evaluate("plots.getState()")
        expect(st["active"] == ["room", "value"] and [f["key"] for f in st["filters"]] == ["value"],
               f"setState drops what does not fit ({st})")
        check_geometry(page, "household, restored state")
        page.evaluate("plots.setState({ active: ['category', 'room', 'container', 'value'], filters: [] })")
        page.evaluate("plots.clearFilters()")
        page.evaluate("plots.setContext(item => item.id % 2 === 0)")
        check_geometry(page, "household, context")
        counts = page.evaluate("[plots.selected().length, plots.filtered().length, plots.hasFilters()]")
        expect(counts == [162, 325, False], f"context: selected, filtered, hasFilters ({counts})")
        page.evaluate("document.getElementById('plots').style.display = 'none'")
        page.wait_for_timeout(200)
        page.evaluate("plots.setContext(null)")
        hidden = page.evaluate("[plots.selected().length, document.querySelector('.parallel-plots-status span').textContent]")
        expect(hidden[0] == 325 and "162" in hidden[1], f"hidden: selection updates without drawing ({hidden})")
        page.evaluate("document.getElementById('plots').style.display = ''")
        page.wait_for_timeout(700)
        expect("325 of 325" in page.locator(".parallel-plots-status").inner_text(), "visible again: drawn")
        expect(not page.errors, f"household: no errors {page.errors}")
        page.close()

        # Selecting "Other" adds a breakdown band below it (with its own
        # "Other" when needed), kept in the saved state.
        page = open_page(browser, f"{base}/index.html")
        page.evaluate("""async () => {
          const items = await (await fetch('data/household.json')).json()
          plots.destroy()
          window.plots = createParallelPlots(document.getElementById('plots'), items, {
            dimensions, id: item => item.id, maxCategories: 3, active: ['category', 'room', 'value'],
          })
        }""")
        keys_js = "[...document.querySelectorAll('g.parallel-plots-row')].map(e => e.__data__.key)"
        click_other(page, "category")
        page.wait_for_timeout(700)
        keys = page.evaluate(keys_js)
        expect(keys == ["category", "category\0other", "room", "value"], f"Other: breakdown band below ({keys})")
        band = page.evaluate("""(() => {
          const r = [...document.querySelectorAll('g.parallel-plots-row')].map(e => e.__data__)[1]
          return [r.dim.label, r.dim.segments.map(s => [s, r.dim.segmentCount.get(s)])]
        })()""")
        rare = page.evaluate("plots.selected().length")
        expect(band[0] == "Other" and [s for s, _ in band[1]][3:] == ["\0other", "\0missing"] and
               band[1][-1][1] == 325 - rare and band[1][0][1] >= band[1][2][1],
               f"Other: breakdown shows the largest rare categories ({band})")
        check_geometry(page, "Other breakdown")
        # The breakdown takes over the colours of its parent: its largest
        # categories are coloured, the rest of the items grey.
        handover = page.evaluate("""(() => {
          const rows = [...document.querySelectorAll('g.parallel-plots-row')]
          const swatches = [...document.querySelectorAll('.parallel-plots-legend-entry')].map(e => [
            e.textContent, getComputedStyle(e.querySelector('.parallel-plots-swatch')).backgroundColor])
          const grey = c => { const [r, g, b] = c.match(/\\d+/g).map(Number); return Math.max(r, g, b) - Math.min(r, g, b) < 30 }
          // Items in a rare category and another one keep their colour there.
          const legend = new Set(swatches.map(([, c]) => c))
          const parentFills = [...rows[0].querySelectorAll('g.parallel-plots-segment')].slice(0, 3)
            .flatMap(g => [...g.querySelectorAll('rect.parallel-plots-segment-fill')]
              .map(r => [getComputedStyle(r).fill, +r.getAttribute('width')]))
          const greyWidth = parentFills.filter(([c]) => grey(c)).reduce((a, [, w]) => a + w, 0)
          const allWidth = parentFills.reduce((a, [, w]) => a + w, 0)
          const legendTitle = document.querySelector('.parallel-plots-legend-title').textContent
          return { colorBy: plots.getState().colorBy, title: legendTitle,
                   coloured: swatches.slice(0, 3).every(([, c]) => !grey(c)), rest: swatches.slice(3).every(([, c]) => grey(c)),
                   parentGrey: parentFills.length > 0 && parentFills.every(([c]) => grey(c) || legend.has(c)) && greyWidth > allWidth / 2 }
        })()""")
        expect(handover["colorBy"] == "category\0other" and handover["title"].startswith("Colour: Category › Other") and
               handover["coloured"] and handover["rest"] and handover["parentGrey"],
               f"Other: the breakdown takes over the colours, the rest grey ({handover})")
        click_other(page, "category\0other")
        page.wait_for_timeout(700)
        keys = page.evaluate(keys_js)
        expect(keys[:3] == ["category", "category\0other", "category\0other\0other"], f"Other: nested breakdown ({keys})")
        indent = page.evaluate("""(() => {
          const rows = [...document.querySelectorAll('g.parallel-plots-row')].map(e => e.__data__)
          return { x0: rows.slice(0, 4).map(r => r.x0), label: [...document.querySelectorAll('g.parallel-plots-row')].slice(0, 3)
            .map(e => +e.querySelector('.parallel-plots-label-text').getAttribute('x')), colorBy: plots.getState().colorBy }
        })()""")
        x0, lx = indent["x0"], indent["label"]
        expect(x0[1] - x0[0] == 24 and x0[2] - x0[1] == 24 and x0[3] == x0[0] and lx[0] < lx[1] < lx[2] and
               indent["colorBy"] == "category\0other\0other",
               f"Other: breakdowns indented per level, colours passed down ({indent})")
        check_geometry(page, "nested Other breakdown")
        page.locator("g.parallel-plots-row").nth(2).locator("g.parallel-plots-segment").nth(0).dispatch_event("click")
        page.evaluate("plots.setSegmentOrder('size')")
        before = page.evaluate("[plots.selected().length, JSON.stringify(plots.getState())]")
        page.evaluate("plots.setState({ active: ['category', 'room', 'value'], filters: [] })")
        expect(page.evaluate("plots.getState().active") == ["category", "room", "value"], "Other: breakdowns gone without the filter")
        page.evaluate("s => plots.setState(JSON.parse(s))", before[1])
        after = page.evaluate("[plots.selected().length, JSON.stringify(plots.getState())]")
        expect(after == before and 0 < before[0] < rare, f"Other: breakdowns and filters restored ({after} == {before})")
        click_other(page, "category")
        page.wait_for_timeout(700)
        st = page.evaluate("plots.getState()")
        expect(st["active"] == ["category", "room", "value"] and not st["filters"] and st["colorBy"] == "category",
               f"Other deselected: breakdowns and their filters gone, colours back ({st})")
        expect(not page.errors, f"Other breakdown: no errors {page.errors}")
        page.close()

        # Designs: geometry, marks, and the colour split of multi-valued items.
        page = open_page(browser, f"{base}/index.html")
        marks = {}
        for design in ["hybrid", "lines", "ribbons", "bundled"]:
            page.evaluate(f"plots.setDesign('{design}')")
            check_geometry(page, f"design {design}")
            marks[design] = page.evaluate("plots.metrics()")
        expect(marks["ribbons"]["marks"] < marks["hybrid"]["marks"] < marks["lines"]["marks"] and
               marks["ribbons"]["lines"] == 0 and marks["lines"]["ribbons"] == 0,
               f"designs: ribbons < hybrid < lines ({[(d, m['marks']) for d, m in marks.items()]})")
        expect(marks["bundled"]["bundles"] > 0 and marks["bundled"]["lines"] == marks["hybrid"]["lines"],
               f"bundled: same lines as hybrid, in bundles ({marks['bundled']})")
        expect(page.evaluate("plots.getState().design") == "bundled", "design is in the saved state")
        page.evaluate("plots.setDesign('lines'); plots.setActive(['room', 'category', 'value']); plots.setColorBy('category')")
        page.wait_for_timeout(700)
        split = page.evaluate("""(() => {
          const colours = new Map()
          const toValue = []
          for (const e of document.querySelectorAll('path.parallel-plots-line')) {
            const s = e.__data__
            if (s.info.upper.key === 'category') toValue.push([s, e])
            if (s.info.upper.key !== 'room') continue
            if (!colours.has(s.info.item)) colours.set(s.info.item, new Set())
            colours.get(s.info.item).add(s.color)
          }
          const rows = [...document.querySelectorAll('g.parallel-plots-row')].map(e => e.__data__)
          const cat = rows.find(r => r.key === 'category').dim
          const val = rows.find(r => r.key === 'value').dim
          const expected = cat.setsOf.reduce((a, s, i) => a + s.length * Math.max(1, val.valuesOf[i].length), 0)
          const grey = toValue.every(([s, e]) => s.neutral && e.classList.contains('neutral') &&
            getComputedStyle(e).stroke === getComputedStyle(e.closest('.parallel-plots')).getPropertyValue('--parallel-plots-line').trim().replace(/^#(..)(..)(..)$/, (_, r, g, b) => `rgb(${parseInt(r, 16)}, ${parseInt(g, 16)}, ${parseInt(b, 16)})`))
          return {
            split: [[...colours.values()].filter(c => c.size > 1).length, cat.setsOf.filter(s => s.length > 1).length],
            lines: [toValue.length, expected], grey,
          }
        })()""")
        expect(split["split"][0] == split["split"][1] > 0,
               f"multi-valued items are split between their colours between categorical bands ({split['split']})")
        expect(split["lines"][0] == split["lines"][1] and split["grey"],
               f"lines to numbers: grey, one per item, category and value ({split})")
        check_geometry(page, "colour split")
        page.evaluate("plots.setDesign('ribbons'); plots.setActive(['room', 'value'])")
        page.wait_for_timeout(700)
        page.evaluate("""(() => {
          const e = [...document.querySelectorAll('path.parallel-plots-ribbon')]
            .find(e => e.__data__.info.segB !== '\\u0000missing')
          e.dispatchEvent(new MouseEvent('click'))
        })()""")
        st = page.evaluate("plots.getState().filters")
        expect(len(st) == 2 and "range" in st[1], f"ribbon click on a value range filters both ({st})")
        expect(not page.errors, f"designs: no errors {page.errors}")
        page.close()

        # A plain axis for decimal numbers, with sets of values.
        page = open_page(browser, f"{base}/minimal.html")
        res = page.evaluate("""(() => {
          const el = document.createElement('div')
          document.querySelector('main').appendChild(el)
          const items = [
            { kind: 'a', x: [1.2, 3.3], n: 2 }, { kind: 'b', x: 2.5, n: 3 }, { kind: 'a', x: [0.5], n: 1 },
            { kind: 'b', x: null, n: 2 }, { kind: 'a', x: 4.75, n: 5 },
          ]
          const dims = ParallelPlots.inferDimensions(items)
          const v = createParallelPlots(el, items, { active: ['kind', 'x', 'n'] })
          const rows = [...el.querySelectorAll('g.parallel-plots-row')].map(e => e.__data__)
          const x = rows.find(r => r.key === 'x')
          const ends = [...el.querySelectorAll('path.parallel-plots-line')].map(e => e.__data__)
            .filter(s => s.info.lower === x && s.info.item === 0).map(s => +(x.scale.invert(s.ends[1])).toFixed(3)).sort()
          const below = [...el.querySelectorAll('path.parallel-plots-line')].map(e => e.__data__)
            .filter(s => s.info.upper === x && s.info.item === 0).length
          v.setState({ filters: [{ key: 'x', range: [3, 4] }] })
          const sel = v.selected().map(it => it.n)
          const types = dims.map(d => d.type).join()
          v.destroy()
          return { display: x.dim.display, ends, below, sel, types }
        })()""")
        expect(res == {"display": "axis", "ends": [1.2, 3.3], "below": 2, "sel": [2], "types": "categorical,number,number"},
               f"decimal sets: plain axis, exact positions, split lines, range filter ({res})")
        expect(not page.errors, f"decimal sets: no errors {page.errors}")
        page.close()

        # Adaptive: lines when sparse, bundles in between, ribbons when dense.
        page = open_page(browser, f"{base}/index.html")
        drawn = {}
        for size, thresholds in [("sparse", "{ bundle: 9, aggregate: 99 }"), ("medium", "{ bundle: 0.1, aggregate: 99 }"),
                                 ("dense", "{ bundle: 0.1, aggregate: 0.2 }")]:
            drawn[size] = page.evaluate(f"""async () => {{
              const items = await (await fetch('data/household.json')).json()
              plots.destroy()
              window.plots = createParallelPlots(document.getElementById('plots'), items, {{
                dimensions, id: item => item.id, design: 'adaptive', adaptive: {thresholds},
                active: ['category', 'room', 'value', 'container', 'purchased'],
              }})
              return plots.metrics().pairs.map(p => p.drawn)
            }}""")
            check_geometry(page, f"adaptive, {size}")
        expect(drawn == {"sparse": ["ribbons", "lines", "lines", "lines"], "medium": ["ribbons", "bundles", "bundles", "bundles"],
                         "dense": ["ribbons"] * 4}, f"adaptive: modes follow the density ({drawn})")
        # Mixed: ribbons above a band, lines below it.
        # Category has several values per item, so its pair is denser: a
        # threshold between the densities aggregates only that pair.
        mixed = page.evaluate("""async () => {
          const items = await (await fetch('data/household.json')).json()
          const make = adaptive => {
            plots.destroy()
            window.plots = createParallelPlots(document.getElementById('plots'), items, {
              dimensions, id: item => item.id, design: 'adaptive', adaptive,
              active: ['category', 'value', 'room', 'purchased'],
            })
            return plots.metrics().pairs
          }
          const d = make({}).map(p => p.density)
          return make({ bundle: 99, aggregate: (Math.max(...d) + Math.min(...d)) / 2 }).map(p => p.drawn)
        }""")
        expect(len(set(mixed)) > 1, f"adaptive: modes can differ per pair ({mixed})")
        check_geometry(page, "adaptive, mixed")
        expect(not page.errors, f"adaptive: no errors {page.errors}")
        page.close()

        page = open_page(browser, f"{base}/compare.html")
        page.wait_for_timeout(500)
        designs = page.evaluate("views.map(v => v.view.getState().design)")
        expect(designs == ["hybrid", "lines", "ribbons", "bundled", "adaptive"], f"compare: five designs ({designs})")
        page.locator(".grid .card").nth(1).locator("g.parallel-plots-row").first.locator("g.parallel-plots-segment").first.dispatch_event("click")
        page.wait_for_timeout(700)
        counts = page.evaluate("views.map(v => v.view.selected().length)")
        expect(len(set(counts)) == 1 and counts[0] < 325, f"compare: filters are shared ({counts})")
        expect(not page.errors, f"compare: no errors {page.errors}")
        page.close()

        page = open_page(browser, f"{base}/index.html", width=375)
        expect(not page.evaluate("document.documentElement.scrollWidth > innerWidth"),
               "phone width: no horizontal overflow")
        check_geometry(page, "phone width")
        page.close()

        page = open_page(browser, f"{base}/minimal.html")
        keys = page.evaluate("[...document.querySelectorAll('g.parallel-plots-row')].map(e => [e.__data__.key, e.__data__.dim.type])")
        expect(keys == [["light", "categorical"], ["season", "categorical"], ["uses", "categorical"],
                        ["height", "number"], ["planted", "date"], ["harvest", "number"], ["origin", "geo"]],
               f"minimal: inferred dimensions ({keys})")
        # Sets of numbers: one line per value, so lines split.
        split = page.evaluate("""(() => {
          const rows = [...document.querySelectorAll('g.parallel-plots-row')].map(e => e.__data__)
          const h = rows.find(r => r.key === 'harvest')
          const lines = [...document.querySelectorAll('path.parallel-plots-line')].map(e => e.__data__).filter(s => s.info.lower === h)
          const expected = h.dim.valuesOf.reduce((a, vs) => a + Math.max(1, vs.length), 0)
          return [lines.length, expected, h.dim.display, h.dim.integer, h.bins]
        })()""")
        expect(split[0] == split[1] and split[2:] == ["histogram", True, 7],
               f"minimal: harvest months split lines, one bar per month ({split})")
        displays = page.evaluate("Object.fromEntries([...document.querySelectorAll('g.parallel-plots-row')].map(e => [e.__data__.key, e.__data__.dim.display]).filter(d => d[1]))")
        expect(displays == {"height": "axis", "planted": "histogram", "harvest": "histogram"},
               f"minimal: distinct heights get an axis, repeated months a histogram ({displays})")
        heuristic = page.evaluate("""(() => {
          const el = document.createElement('div'); document.body.appendChild(el)
          const items = [
            { rating: 2.5, id: 3, half: 1 }, { rating: 2.5, id: 7, half: 1 }, { rating: 3.5, id: 12, half: 2 },
            { rating: 3.5, id: 40, half: 2 }, { rating: 4, id: 41, half: 3 }, { rating: 4, id: 99, half: 3 },
          ]
          const v = createParallelPlots(el, items, { dimensions: ['rating', 'id', 'half'].map(key => ({ key, type: 'number' })) })
          const out = Object.fromEntries([...el.querySelectorAll('g.parallel-plots-row')].map(e => [e.__data__.key, e.__data__.dim.display]))
          v.destroy(); el.remove()
          return out
        })()""")
        expect(heuristic == {"rating": "histogram", "id": "axis", "half": "histogram"},
               f"display: histogram when at least half the values repeat ({heuristic})")
        expect("12 plants" in page.locator(".parallel-plots-status").inner_text(), "minimal: custom noun")
        check_geometry(page, "minimal")

        # Maps: a point per location, and every line into the map ends at one.
        geo = page.evaluate("""(() => {
          const g = [...document.querySelectorAll('g.parallel-plots-row')].find(e => e.__data__.key === 'origin')
          const r = g.__data__
          const locs = r.dim.valuesOf.flat()
          const dots = d3.sum(g.plotsGeo.cells, c => c.count) // points, merged into circles
          const xs = locs.map(l => r.posOf(l))
          const ends = [...document.querySelectorAll('path.parallel-plots-line')].map(e => e.__data__).filter(s => s.info.lower === r)
            .map(s => { const m = s.d.match(/-?[0-9.]+/g).map(Number); return m[m.length - 2] })
          const off = ends.filter(x => !xs.some(p => Math.abs(p - x) < 0.5)).length
          return [locs.length, dots, ends.length, off, g.querySelectorAll('path.parallel-plots-geo-land').length, r.dim.multi]
        })()""")
        expect(geo[0] == geo[1] == 17 and geo[2] > 0 and geo[3] == 0 and geo[4] == 1 and geo[5],
               f"map: a point per location, lines end at points, land drawn ({geo})")
        labels = lambda: page.eval_on_selector_all('.parallel-plots-geo-lon', 'ns => ns.map(n => n.textContent + "@" + Math.round(+n.getAttribute("x")))')
        pan = page.locator('.parallel-plots-geo-pan')
        pan.scroll_into_view_if_needed()
        before = labels()
        box = pan.bounding_box()
        y = box["y"] + box["height"] / 2
        page.mouse.move(box["x"] + 600, y)
        page.mouse.down()
        for k in range(1, 11):
            page.mouse.move(box["x"] + 600 - 30 * k, y)
        page.mouse.up()
        page.wait_for_timeout(300)
        dragged = labels()
        sea = page.locator('.parallel-plots-geo-sea').bounding_box()
        page.mouse.move(sea["x"] + 300, sea["y"] + 40)
        page.mouse.wheel(200, 0)
        page.wait_for_timeout(500)
        wheeled = labels()
        expect(before != dragged != wheeled, f"map: drag and wheel scroll it ({before[:2]} {dragged[:2]} {wheeled[:2]})")
        # Box around Europe: lon 0..30, lat 34..56.
        x0, x1, ya, yb, sl, st = page.evaluate("""(() => {
          const r = [...document.querySelectorAll('g.parallel-plots-row')].find(e => e.__data__.key === 'origin').__data__
          const b = document.querySelector('svg.parallel-plots-svg').getBoundingClientRect()
          return [r.posOf([0, 0]), r.posOf([30, 0]), r.latY(56), r.latY(34), b.left, b.top]
        })()""")
        page.mouse.move(sl + x0, st + ya)
        page.mouse.down()
        page.mouse.move(sl + (x0 + x1) / 2, st + (ya + yb) / 2)
        page.mouse.move(sl + x1, st + yb)
        page.mouse.up()
        page.wait_for_timeout(500)
        expect("7 of 12" in page.locator(".parallel-plots-status").inner_text(), "map: a box filters the plants native to Europe")
        # Equal Earth, switched on in the band's label: points on the lens, a
        # full drop ending at every point (17 locations: few enough), and the
        # same Europe box drawn on the projected map.
        origin = page.locator("g.parallel-plots-row").filter(has=page.locator("text.parallel-plots-label-text", has_text="Origin"))
        origin.locator(".parallel-plots-clear").click()
        origin.locator(".parallel-plots-projection-toggle").click()
        page.wait_for_timeout(600)
        ee = page.evaluate("""(() => {
          const g = [...document.querySelectorAll('g.parallel-plots-row')].find(e => e.__data__.key === 'origin')
          const r = g.__data__
          const pts = r.dim.valuesOf.flat().map(l => r.pointOf(l)).map(([x, y]) => [x, y - r.top])
          const vertices = [...g.querySelectorAll('path.parallel-plots-geo-drop')].flatMap(e => e.getAttribute('d').split(/[ML]/).filter(Boolean)
            .map(p => p.split(',').map(Number)))
          const ended = pts.filter(([x, y]) => vertices.some(([vx, vy]) => Math.abs(vx - x) < 0.2 && Math.abs(vy - y) < 0.2)).length
          const lens = g.querySelector('path.parallel-plots-geo-sea').tagName
          const toggle = g.querySelector('.parallel-plots-projection-toggle').firstChild.nodeValue
          // Europe: the box spans lon 0..30 at its middle latitude.
          const b = document.querySelector('svg.parallel-plots-svg').getBoundingClientRect()
          return { projection: r.projection, points: pts.length, ended, lens, toggle,
                   box: [r.pointOf([0, 45])[0], r.pointOf([30, 45])[0], r.latY(56), r.latY(34), b.left, b.top],
                   narrower: (() => { const cx = (r.x0 + r.x1) / 2, l = [r.center + 150, 60]
                     return Math.abs(r.pointOf(l)[0] - cx) < Math.abs(r.posOf(l) - cx) - 10 })() }
        })()""")
        expect(ee["projection"] == "equalEarth" and ee["points"] == ee["ended"] == 17 and ee["lens"] == "path"
               and ee["toggle"] == "● equal area" and ee["narrower"],
               f"map: Equal Earth with drops along meridians to every point ({ {k: v for k, v in ee.items() if k != 'box'} })")
        x0, x1, ya, yb, sl, st = ee["box"]
        page.mouse.move(sl + x0, st + ya)
        page.mouse.down()
        page.mouse.move(sl + (x0 + x1) / 2, st + (ya + yb) / 2)
        page.mouse.move(sl + x1, st + yb)
        page.mouse.up()
        page.wait_for_timeout(500)
        expect("7 of 12" in page.locator(".parallel-plots-status").inner_text(), "map: the Europe box on the Equal Earth map")
        origin.locator(".parallel-plots-clear").click()
        origin.locator(".parallel-plots-projection-toggle").click()
        page.wait_for_timeout(500)
        expect(not page.errors, f"minimal: no errors {page.errors}")
        # A box across 180°, a scrolled map and every design, restored from a state.
        res = page.evaluate("""(() => {
          const v = createParallelPlots(document.getElementById('plots'), plants, { design: 'ribbons',
            state: { active: ['uses', 'origin', 'height'], filters: [{ key: 'origin', box: { lon: [120, -60], lat: [-60, 60] } }], geo: { origin: -150 } } })
          const out = [v.selected().map(p => p.name).join(','), JSON.stringify(v.getState().geo)]
          for (const d of ['ribbons', 'adaptive', 'bundled', 'lines', 'hybrid']) {
            v.setDesign(d)
            out.push(v.metrics().pairs.map(p => p.drawn).join('/'))
          }
          return out
        })()""")
        expect(res[:2] == ["Fern,Tomato,Chives,Hosta,Strawberry", '{"origin":-150}'] and res[2] == "ribbons/ribbons",
               f"map: box across 180° and scrolled map restored ({res})")
        expect(not page.errors, f"map: no errors in any design {page.errors}")
        page.close()

        # Real data: Nobel laureates, with sets of categories, years and places.
        page = open_page(browser, f"{base}/nobel.html", width=1300)
        nobel = page.evaluate("""(() => {
          const rows = [...document.querySelectorAll('g.parallel-plots-row')].map(e => e.__data__)
          const items = plots.filtered()
          const curie = items.find(it => it.name === 'Marie Curie')
          const ticks = [...document.querySelectorAll('.parallel-plots-axis text')].map(t => t.textContent)
          return {
            bands: rows.map(r => `${r.key}:${r.dim.type}:${r.dim.display || ''}`),
            items: items.length,
            curie: curie && curie.category.join('+') + ' ' + curie.awarded.join('+'),
            years: ticks.includes('1950') && !ticks.some(t => /^1,9/.test(t)),
            pairs: plots.metrics().pairs.map(p => p.drawn),
            age: (d => [d.repeated < 0.5, d.crowding.crowded >= 0.5])(rows.find(r => r.key === 'age').dim),
          }
        })()""")
        expect(nobel["bands"] == ["category:categorical:", "laureate:categorical:", "awarded:number:histogram",
                                  "age:number:histogram", "born:geo:", "affiliation:geo:"],
               f"nobel: inferred bands ({nobel['bands']})")
        expect(nobel["items"] == 1028 and nobel["curie"] == "Physics+Chemistry 1903+1911",
               f"nobel: all laureates, Marie Curie in two categories and years ({nobel['items']}, {nobel['curie']})")
        expect(nobel["years"], "nobel: years without thousands separators")
        expect(nobel["age"] == [True, True],
               f"nobel: distinct but crowded ages get a histogram ({nobel['age']})")
        expect(len(nobel["pairs"]) == 5, f"nobel: adaptive pairs ({nobel['pairs']})")
        order = page.evaluate("""(() => {
          const shapes = [...document.querySelectorAll('.parallel-plots-connections path, path.parallel-plots-ribbon, path.parallel-plots-line')]
            .map(e => e.__data__).filter((s, k, a) => s && a.indexOf(s) === k)
          const ribbons = shapes.filter(s => s.kind === 'ribbon')
          const wrong = ribbons.filter((s, k) => k > 0 && s.selected === ribbons[k - 1].selected && s.width > ribbons[k - 1].width + 1e-9).length
          const nan = shapes.filter(s => /NaN/.test(s.d)).length
          return [ribbons.length, wrong, nan]
        })()""")
        expect(order[0] > 0 and order[1] == 0 and order[2] == 0,
               f"nobel: wide ribbons drawn first, no NaN in paths ({order})")
        page.evaluate("plots.setDesign('bundled')")
        page.wait_for_timeout(600)
        nan = page.evaluate("[...document.querySelectorAll('path.parallel-plots-line')].filter(e => /NaN/.test(e.getAttribute('d'))).length")
        expect(nan == 0, f"nobel: bundled lines without NaN ({nan})")
        check_geometry(page, "nobel")
        # Decluttered maps: with many selected locations, drops are stubs
        # masked to the edges; unselected items get no drops; points merge into
        # pies whose area counts every location at the place and whose coloured
        # slices are the selected share; hovering shows full drops.
        page.evaluate("""plots.setState({ active: ['category', 'born', 'affiliation'], colorBy: 'category', design: 'hybrid',
          filters: [{ key: 'category', values: ['Physics'] }], geo: {} })""")
        page.wait_for_timeout(700)
        dec = page.evaluate("""(() => {
          const g = [...document.querySelectorAll('g.parallel-plots-row')].find(e => e.__data__.key === 'born')
          const r = g.__data__
          const drops = [...g.querySelectorAll('path.parallel-plots-geo-drop')]
          return { stubs: g.querySelectorAll('g.parallel-plots-geo-stubs[mask] path.parallel-plots-geo-drop').length, drops: drops.length,
                   grey: drops.filter(e => !e.classList.contains('selected')).length,
                   points: d3.sum(g.plotsGeo.cells, c => c.count), locations: r.dim.valuesOf.flat().length,
                   circles: g.plotsGeo.cells.length,
                   paris: g.plotsGeo.cells.reduce((a, c) => Math.max(a, c.count), 0),
                   // Areas count: the largest disc's pie against the disc, and slices per colour.
                   areas: (() => {
                     const c = g.plotsGeo.cells.reduce((a, c) => (c.count > a.count ? c : a))
                     const pie = [...g.querySelectorAll('g.parallel-plots-geo-pie')].find(e => {
                       const m = e.getAttribute('transform').match(/-?[0-9.]+/g).map(Number)
                       return Math.abs(m[0] - c.x) < 0.01 && Math.abs(m[1] - c.y) < 0.01 })
                     const r = +pie.querySelector('.parallel-plots-geo-outline').getAttribute('r')
                     const angle = d3.sum([...pie.querySelectorAll('path.parallel-plots-geo-slice:not(.context)')],
                       e => e.__data__.endAngle - e.__data__.startAngle)
                     return [Math.round(100 * angle / (2 * Math.PI)), Math.round(100 * c.selected / c.count),
                             pie.querySelectorAll('.parallel-plots-geo-slice:not(.context)').length, c.byColour.size, r]
                   })() }
        })()""")
        expect(dec["stubs"] > 0 and dec["stubs"] == dec["drops"] and dec["grey"] == 0 and dec["points"] == dec["locations"]
               and dec["circles"] < dec["locations"] and dec["paris"] > 1
               and abs(dec["areas"][0] - dec["areas"][1]) <= 1 and dec["areas"][2] == dec["areas"][3] and abs(dec["areas"][4] - 14) < 0.01,
               f"nobel: maps declutter: stubs, no grey drops, merged circles ({dec})")
        hov = page.evaluate("""(() => {
          const g = [...document.querySelectorAll('g.parallel-plots-row')].find(e => e.__data__.key === 'born')
          const c = g.plotsGeo.cells.reduce((a, c) => (c.count > a.count ? c : a))
          const overlay = g.querySelector('g.parallel-plots-brush .overlay')
          const m = overlay.getScreenCTM()
          const pt = new DOMPoint(c.x, c.y).matrixTransform(m)
          return [pt.x, pt.y, c.items.length]
        })()""")
        page.mouse.move(hov[0], hov[1])
        page.wait_for_timeout(200)
        hovered = page.evaluate("""[document.querySelectorAll('g.parallel-plots-geo-hover path.parallel-plots-geo-drop.hover').length,
          (document.querySelector('.parallel-plots-tooltip') || {}).textContent || '']""")
        expect(hovered[0] == hov[2] and "Birthplace" in hovered[1],
               f"nobel: hovering a merged circle shows its {hov[2]} drops and a tooltip ({hovered[0]}, {hovered[1][:60]!r})")
        page.mouse.move(5, 5)

        # Maps anchor the order by longitude, from the strip's left edge;
        # scrolling moves the cut, and the order follows when it ends.
        def geo_order():
            return page.evaluate("""(() => {
              const rows = [...document.querySelectorAll('g.parallel-plots-row')].map(e => e.__data__)
              const cat = rows.find(r => r.key === 'category'), born = rows.find(r => r.key === 'born')
              const order = cat.segments.map(s => s.seg).filter(s => !s.startsWith('\\u0000'))
              const dims = new Map(rows.map(r => [r.key, r.dim]))
              const conns = []
              dims.get('category').setsOf.forEach((cs, i) => {
                const ls = dims.get('born').valuesOf[i]
                const xs = ls.length ? ls.map(l => born.posOf(l)) : [Infinity]
                for (const c of cs) for (const x of xs) conns.push([c, x, 1 / (cs.length * xs.length)])
              })
              const cost = o => { const rank = new Map(o.map((c, k) => [c, k])); let t = 0
                for (const p of conns) for (const q of conns) if (rank.get(p[0]) < rank.get(q[0]) && p[1] > q[1]) t += p[2] * q[2]
                return t }
              const perms = a => a.length <= 1 ? [a] : a.flatMap((x, k) => perms(a.filter((_, j) => j !== k)).map(p => [x, ...p]))
              return { order, cost: cost(order), best: Math.min(...perms(order).map(cost)) }
            })()""")
        page.evaluate("plots.setState({ active: ['category', 'born'], filters: [], geo: {} })")
        page.wait_for_timeout(600)
        g1 = geo_order()
        page.evaluate("plots.setState({ geo: { born: 100 } })")
        page.wait_for_timeout(600)
        g2 = geo_order()
        expect(abs(g1["cost"] - g1["best"]) < 1e-6 and abs(g2["cost"] - g2["best"]) < 1e-6 and g1["order"] != g2["order"],
               f"order: maps anchor categories by longitude, following the scroll ({', '.join(g1['order'])} / {', '.join(g2['order'])})")
        expect(not page.errors, f"nobel: no errors {page.errors}")
        page.close()

        # MovieLens: 9,742 films with sets of genres and sets of star values.
        # Ribbons must not fall apart into one per connection where sets of
        # values meet (they did: 67,599 marks in 9.5 s).
        page = open_page(browser, f"{base}/movielens.html", width=1300)
        ml = page.evaluate("""(() => {
          const out = { items: plots.filtered().length }
          plots.setActive(['genres', 'stars'])
          plots.setDesign('ribbons')
          out.genresStars = plots.metrics().marks
          plots.setActive(['genres', 'year', 'rating', 'ratings', 'stars'])
          out.ribbons = plots.metrics().marks
          plots.setDesign('adaptive')
          out.adaptive = plots.metrics().pairs.map(p => p.drawn)
          return out
        })()""")
        expect(ml["items"] == 9742 and ml["genresStars"] < 500 and ml["ribbons"] < 5000,
               f"movielens: ribbons stay whole with sets of genres and stars ({ml})")
        expect(ml["adaptive"] == ["ribbons"] * 4, f"movielens: adaptive draws ribbons at this size ({ml['adaptive']})")
        # A number band anchors the order of its categorical neighbour: the
        # crossings are the Mann-Whitney U statistics of the categories, and
        # the order is exact. Checked against every permutation on synthetic
        # data with sets and missing values, and on MovieLens against moving
        # any one genre elsewhere and against sorting by the mean.
        anchored = page.evaluate("""(() => {
          // Crossings of an order towards numbers: pairs (x in a, y in b), a before b, x > y.
          function cost (order, items, cats, vals) {
            const rank = new Map(order.map((c, k) => [c, k]))
            const conns = []
            for (const it of items) {
              const cs = cats(it).map(c => rank.has(c) ? c : null).filter(c => c !== null)
              const vs = vals(it).length ? vals(it) : [Infinity]
              for (const c of cs) for (const v of vs) conns.push([rank.get(c), v, 1 / (cs.length * vs.length)])
            }
            let total = 0
            for (const p of conns) for (const q of conns) if (p[0] < q[0] && p[1] > q[1]) total += p[2] * q[2]
            return total
          }
          const rowOf = (el, key) => [...el.querySelectorAll('g.parallel-plots-row')].map(e => e.__data__).find(r => r.key === key)
          const order = (el, key) => rowOf(el, key).segments.map(s => s.seg).filter(s => !s.startsWith('\u0000'))
          const perms = a => a.length <= 1 ? [a] : a.flatMap((x, k) => perms(a.filter((_, j) => j !== k)).map(p => [x, ...p]))
          // Synthetic: six categories, some items in two, some without a value.
          const random = d3.randomLcg(7)
          const names = ['a', 'b', 'c', 'd', 'e', 'f']
          const items = d3.range(300).map(i => {
            const c = names[Math.floor(random() * 6)]
            const cats = random() < 0.3 ? [c, names[Math.floor(random() * 6)]] : [c]
            const v = random() < 0.1 ? null : Math.round((names.indexOf(c) % 3 + random() * 3) * 10) / 10
            return { id: i, cats: [...new Set(cats)], v }
          })
          const box = document.createElement('div')
          box.style.width = '900px'
          document.body.appendChild(box)
          const view = createParallelPlots(box, items, { dimensions: [{ key: 'cats', type: 'categorical' }, { key: 'v', type: 'number' }],
                                                  active: ['cats', 'v'], id: it => it.id })
          const cats = it => it.cats
          const vals = it => it.v === null ? [] : [it.v]
          const chosen = cost(order(box, 'cats'), items, cats, vals)
          const best = Math.min(...perms(names).map(p => cost(p, items, cats, vals)))
          // MovieLens: genres above the mean rating.
          plots.setActive(['genres', 'rating'])
          const films = movieLensFilms
          const g = f => f.genres || []
          const r = f => f.rating === undefined ? [] : [f.rating]
          const ml = order(document.getElementById('plots'), 'genres')
          const mlCost = cost(ml, films, g, r)
          let moved = Infinity
          for (let x = 0; x < ml.length; x++) for (let y = 0; y < ml.length; y++) {
            if (x === y) continue
            const o = ml.slice(); o.splice(y, 0, o.splice(x, 1)[0])
            moved = Math.min(moved, cost(o, films, g, r))
          }
          const mean = genre => d3.mean(films.filter(f => g(f).includes(genre) && f.rating !== undefined), f => f.rating)
          const byMean = ml.slice().sort((p, q) => mean(p) - mean(q))
          return { chosen, best, ml, mlCost, moved, meanCost: cost(byMean, films, g, r) }
        })()""")
        expect(abs(anchored["chosen"] - anchored["best"]) < 1e-6,
               f"order: exact next to a number band (synthetic {anchored['chosen']:.1f} vs best of 720 {anchored['best']:.1f})")
        expect(anchored["mlCost"] <= anchored["moved"] + 1e-6 and anchored["mlCost"] <= anchored["meanCost"] + 1e-6,
               f"order: MovieLens genres by rating ({', '.join(anchored['ml'])}; {anchored['mlCost']:.0f} crossings, "
               f"{anchored['moved']:.0f} best single move, {anchored['meanCost']:.0f} by mean)")
        check_geometry(page, "movielens")
        expect(not page.errors, f"movielens: no errors {page.errors}")
        page.close()

        # Pages with inline or script data must also work as files.
        for name in ["nobel.html", "minimal.html", "movielens.html"]:
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto((ROOT / "examples" / name).as_uri())
            page.wait_for_selector("g.parallel-plots-row", timeout=10000)
            expect(not errors and page.locator(".error").count() == 0, f"{name} works as a file:// page {errors}")
            page.close()

        browser.close()
    server.shutdown()
    print(f"\n{len(failures)} failure(s)" if failures else "\nall checks passed")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
