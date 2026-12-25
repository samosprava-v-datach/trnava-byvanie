# Byty a obyvatelia Trnavy

A static page about new flats and registered residents of Trnava, made from the
[city's open data](https://egov.trnava.sk/default.aspx?NavigationState=1100:0:) (CC BY).

You need Python 3.11 or newer. The two scripts that run about once a year also
need [uv](https://docs.astral.sh/uv/).

```bash
python scripts/update.py          # download the exports, write data/housing.json
python scripts/build.py           # write site/index.html
python -m unittest discover tests
python -m http.server -d site
```

`update.py` stops when an export is incomplete or its totals do not agree, and
keeps the last good data. Use `--stored` to repeat the calculation without a
download.

A push to `main` runs the tests, builds the page and publishes `site/` to
<https://samosprava-v-datach.github.io/trnava-byvanie/>.

## Design

`site/samosprava.css`, `site/theme.js`, `site/report.js`, `site/logo/` and the fonts are copies
from the shared [design repository](https://github.com/samosprava-v-datach/design).
Change them there and copy them here. `site/style.css` has only what this page adds.

## Schools and the map

```bash
uv run scripts/schools.py 2026    # December: new files of the state education centre (CVTI)
uv run scripts/map.py             # new streets or schools, from OpenStreetMap (ODbL)
```

## Data kept by hand

- `data/places.json` has the approximate position of large new buildings and the
  source of each position. `update.py` stops when a new large building has none.

- `data/permits.json` joins building permits for at least 20 flats with approvals
  for use, because the names in the export differ. `update.py` stops when it finds
  a decision that is not in the file. Read it, then add it to a project or to
  `reviewed`. Without this check a finished building could be shown as unfinished.
- `data/rentals.json` is copied from the monthly PDF of the city. `build.py` checks
  that the rows add up to the city's totals.
- A permit of 2017 for 114 flats (Trnavské automobilové závody, Zelenečská) is older
  than the list and could not be matched with certainty.

## Privacy

The building office export contains names of investors. The raw files stay in
`data/raw/`, which git ignores. Only yearly totals and the names of apartment
buildings, and of the
companies behind them, are published. Persons are never named. Streets with fewer than 50
residents are not listed.

## Limits of the data

- The building office serves Trnava and the village of Zavar. Most family houses
  have no location in the export, so their number is for both. Flats of 2006 and
  2007 are left out, because large buildings in Zavar were finished then.
- Refused kindergarten applications are not children: one child can have several.
- Residents are people with a permanent address in the city, not everyone who
  lives there.
