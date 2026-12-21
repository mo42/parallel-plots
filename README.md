# parallel-plots

[![test](https://github.com/mo42/parallel-plots/actions/workflows/test.yml/badge.svg)](https://github.com/mo42/parallel-plots/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Parallel sets and parallel coordinates in one view: categories, sets,
numbers, dates and maps, as a dependency-free d3 library.

## Why

Real tables mix column types: categories, tags (several per row), numbers,
dates and locations. Most tools show them one or two columns at a time, so
relationships across columns stay hidden. Parallel coordinates handle
numbers, parallel sets handle categories, and neither handles rows with
several values in one column.

parallel-plots shows every column at once as a stack of linked bands. Click,
brush or draw a box in any band, and the selection lights up in all the
others. You see where the selected rows are, what they are worth and when
they happened. It is meant for a first look at a new dataset, and for
explaining one.

<table>
  <tr>
    <td><img src="images/household.png" alt="Household inventory: categories, rooms and containers as coloured ribbons, values and purchase dates connected by grey lines"></td>
    <td><img src="images/nobel.png" alt="Nobel laureates: the 69 women, by category, award year and age"></td>
  </tr>
  <tr>
    <td>A household inventory (325 items): categories are sets; coloured ribbons between categories, grey lines to numbers and dates.</td>
    <td>The 69 women among 1,028 Nobel laureates, by category, award year and age.</td>
  </tr>
  <tr>
    <td><img src="images/movielens.png" alt="MovieLens: horror films by mean rating, release year and the stars they received"></td>
    <td><img src="images/maps.png" alt="Physics laureates: birthplaces and affiliations on two equal-area maps"></td>
  </tr>
  <tr>
    <td>9,742 MovieLens films with horror selected. At this size, grey ribbons replace lines.</td>
    <td>Physics laureates: where they were born and where they worked, on Equal Earth maps.</td>
  </tr>
</table>

## What it does

- **One band per column.** Categories become segments; numbers and dates
  become histograms, or plain axes while values are few and distinct;
  locations become a world map that scrolls around the earth.
- **Sets everywhere.** A row can be a *book* and a *toy*, have the ratings
  `[3, 4.5]`, or two affiliations. It counts in each, and its lines split.
- **Colour where it helps.** Ribbons between categories are coloured, as in
  parallel sets. Connections to numbers, dates and maps are grey, as in
  parallel coordinates, so correlations and clusters show instead of a
  tangle of colours. The bands keep the colours (stacked histograms, pies
  on maps), and dense lines get lighter so overlaps read as density.
- **Filtering.** Click segments or ribbons, brush histograms, draw boxes on
  maps. Filters on different columns combine with AND. Clicking *Other*
  opens the categories it merges in an indented band below, coloured, with
  everything else grey.
- **Readable at any size.** Lines for a few hundred rows; bundles and
  ribbons for thousands. The `adaptive` design picks per pair of bands.
- **Fewer crossings.** Categories are ordered to minimise crossings. Next to
  a number or map band, the order is exact, so categories run from low to
  high values.
- **No setup.** Column types are inferred, and it works with any array of
  plain objects. One script, one stylesheet, d3 v7, no build step.

## Quick start

Copy `parallel-plots.js` and `parallel-plots.css` (and optionally
`parallel-plots-world.js`, the land for maps) into your page, next to d3 v7,
or install from GitHub with `npm install github:mo42/parallel-plots`.

```html
<link rel="stylesheet" href="parallel-plots.css">
<div id="plots"></div>

<script src="vendor/d3.min.js"></script>
<script src="parallel-plots.js"></script>
<script src="parallel-plots-world.js"></script> <!-- optional: land on maps -->
<script>
  const items = [
    { name: 'Hammer', category: 'tool', room: 'Garage', value: 12, purchased: '2019-04-02' },
    { name: 'Atlas', category: ['book', 'travel'], room: 'Study', value: 30 },
    // …
  ]
  const view = createParallelPlots(document.getElementById('plots'), items, {
    onChange: selected => console.log(`${selected.length} selected`),
  })
</script>
```

From pandas, export the rows as records and paste or load them as `items`:

```python
df.to_json('items.json', orient='records', date_format='iso')
```

To try it, open [`examples/nobel.html`](examples/nobel.html),
[`movielens.html`](examples/movielens.html) or
[`minimal.html`](examples/minimal.html) directly in a browser. The others
load their data with `fetch`, so serve the folder first:

```sh
python3 -m http.server 8000 --bind 127.0.0.1   # then open http://127.0.0.1:8000/examples/
```

### Streamlit

`streamlit_parallel_plots` shows a pandas DataFrame and returns the rows the
viewer selected:

```python
import streamlit as st
from streamlit_parallel_plots import parallel_plots

selected = parallel_plots(df, color_by='category', noun=('item', 'items'))
st.dataframe(selected)
```

Install it with
`pip install git+https://github.com/mo42/parallel-plots.git` (or
`pip install -e .` in a clone, while developing), and try
`streamlit run examples/streamlit_app.py`. Columns of lists are sets,
dicts with `lat` and `lon` are locations, and datetime columns become dates.
The keyword arguments mirror the options below in snake case (`dimensions`,
`active`, `color_by`, `design`, `design_selector`, `max_categories`,
`segment_order`, `projection`, `noun`); `describe` names the column for
tooltip headings, and `use_theme=False` ignores the app's theme. The result
is a slice of `df` with its original index, all rows while nothing is
filtered. Filters survive reruns and changes to the data or options.

## API

### `createParallelPlots(container, items, options)`

Renders into `container` and returns a view. Without `dimensions`, types are
inferred: numbers, ISO dates, `{ lat, lon }` locations, and strings or arrays
of strings as categories. Ids and nearly unique fields (names) are skipped.

| Option | Default | |
| --- | --- | --- |
| `dimensions` | inferred | Column definitions, see below. |
| `active` | all | Keys of the bands shown at first, top to bottom. |
| `colorBy` | first category | Key of the column that colours the rows (segments, histograms, map points and ribbons between categories), or `null`. |
| `design` | `'hybrid'` | `'hybrid'`, `'lines'`, `'ribbons'`, `'bundled'` or `'adaptive'`. |
| `designSelector` | `false` | Show a menu to switch designs. |
| `maxCategories` | `10` | Rarer categories are merged into *Other*. Selecting *Other* opens an indented band below it with the categories it merges (nested for further *Other*s), which takes over the colours if its parent had them. |
| `segmentOrder` | `'crossings'` | Or `'size'` (most frequent first). |
| `projection` | `'equirectangular'` | Or `'equalEarth'` (equal-area) for maps. |
| `id`, `describe` | index, `name` | `(item, i) =>` a stable id, and a tooltip heading. |
| `noun` | `['item', 'items']` | Used in texts (“Showing 12 of 30 plants”). |
| `state` | none | A saved state from `getState()`. |
| `onChange` | none | `(selected, { filtered, hasFilters }) => {}`, after every change. |

Dimension definitions:

```js
{ key: 'value', label: 'Value (€)', type: 'number', scale: 'symlog' }
```

- `type`: `'categorical'`, `'number'`, `'date'` or `'geo'`.
- `value`: `item => value`, to compute a column.
- `separator`: split strings, so `'book, toy'` is two categories.
- `scale`: `'linear'` or `'symlog'` (numbers).
- `display`: `'histogram'` or `'axis'` (numbers and dates).
- `projection`: `'equirectangular'` or `'equalEarth'` (maps).

`ParallelPlots.inferDimensions(items)` returns the inferred definitions, to adjust
before passing them in.

Values can be arrays (sets). Locations are `{ lat, lon }`, GeoJSON points,
or `[lon, lat]`. `null`, `''` and `[]` count as missing and go to an *n/a*
box.

### View methods

| Method | |
| --- | --- |
| `selected()`, `filtered()` | Rows passing all filters, or only the view's own. |
| `setItems(items)` | Replace the data, keeping bands and filters where possible. |
| `setActive(keys)`, `setColorBy(key)`, `setDesign(d)` | Change the view. |
| `setSegmentOrder(o)`, `setProjection(key, p)` | Change orders and maps. |
| `getState()`, `setState(s)` | Bands, colours, filters and maps as JSON. |
| `clearFilters()`, `hasFilters()` | |
| `setContext(predicate)` | Show filters from outside the view (a search box, other charts) as context. |
| `metrics()` | Marks, crossings and render time of the last render. |
| `destroy()` | Remove the view. |

Colours are CSS custom properties on `.parallel-plots`
(`--parallel-plots-accent`, `--parallel-plots-band`, `--parallel-plots-land`,
`--parallel-plots-line` for the grey connections, …); see `parallel-plots.css`.

## Development

Edit `parallel-plots.js` and `parallel-plots.css`, then reload an example. Browser tests:

```sh
pip install playwright && playwright install chromium
python3 test/check.py
python3 images/screenshots.py   # regenerate the images above
```

The checks also run on GitHub Actions for every push and pull request.

## Data sources

The land outlines in `parallel-plots-world.js` are from
[Natural Earth](https://www.naturalearthdata.com) (public domain). The Nobel
data is from the
[Nobel Prize API](https://www.nobelprize.org/about/developer-zone-2/) (CC0).
The household inventory is made up. The
films in `examples/data/movielens.js` are from
[MovieLens](https://grouplens.org/datasets/movielens/) ml-latest-small
(GroupLens Research), for research use only; publications must cite F. M.
Harper and J. A. Konstan, *The MovieLens Datasets: History and Context*, ACM
TiiS 5(4), 2015 (see
[`examples/data/MOVIELENS-LICENSE.txt`](examples/data/MOVIELENS-LICENSE.txt)).

## License

The code is under the [MIT License](LICENSE). The vendored d3
(`vendor/d3.min.js`, also bundled into the Streamlit component) is under the
ISC License, see [`vendor/d3-LICENSE`](vendor/d3-LICENSE). The example data
keeps its own terms (see Data sources): in particular, the MovieLens data is
not MIT-licensed and may not be used commercially.
