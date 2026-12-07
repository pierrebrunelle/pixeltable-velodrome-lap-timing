<!-- pixeltable-example-app: 20261207-velodrome-lap-timing -->
# track cycling velodrome timing dashboard built with Pixeltable

![track cycling velodrome timing dashboard built with Pixeltable](.github/social-preview.png)

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/pierrebrunelle/pixeltable-velodrome-lap-timing?quickstart=1)
[![Built with Pixeltable](https://img.shields.io/badge/built%20with-Pixeltable-5b4bff)](https://pixeltable.com)
[![PyPI - pixeltable](https://img.shields.io/pypi/v/pixeltable?label=pixeltable)](https://pypi.org/project/pixeltable/)
[![GitHub stars](https://img.shields.io/github/stars/pixeltable/pixeltable?style=social)](https://github.com/pixeltable/pixeltable)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

A 250 m velodrome's timing loop reports one row per rider crossing, stamped to the microsecond. Pixeltable stores the crossings in a table whose computed columns keep the whole second and the milliseconds the timing board prints (Timestamp.second and Timestamp.microsecond). Each completed lap is a row in a second table whose computed columns look up the two crossings that bound it with a @pxt.query, then derive the lap time (seconds_since), the speed in km/h and the board display (a small UDF). The dashboard is plain group_by() queries over the current rows, run each time you build it: a leaderboard (min, mean, max, count), a team table that coalesces riders without a team into 'independent', a personal-best progression (a running min window function), crossings per minute, and photo finishes: riders on the same lap who share a whole second in SQL and are told apart by the milliseconds. A missed transponder read shows up as a lap without a time instead of a wrong one. The same app.py and run.py run against a local database and a Pixeltable Cloud database, and pixeltable.toml pins the track's time zone so both print the same wall-clock times.

[Pixeltable](https://pixeltable.com) is open-source, Python-native **multimodal AI data infrastructure**: tables, incremental computed columns, UDFs, indexes and serving in one library, running locally or on Pixeltable Cloud.

> ⭐ **Like this example?** Star [pixeltable/pixeltable](https://github.com/pixeltable/pixeltable) on GitHub. It helps other developers find it.

## What this example shows

- **Incremental computed columns** powered by plain Python UDFs (`@pxt.udf`)
- **Importable UDF module**: UDFs live in `udfs.py`; tables and queries live in `app.py` (Pixeltable resolves UDFs by module path)
- **`pixeltable.toml`** declares a local database and a **Pixeltable Cloud** database, so the same code deploys with `pxt db update`



## What's inside

| File | What it is |
|------|------------|
| `.devcontainer/devcontainer.json` | GitHub Codespaces / Dev Container config: Python 3.12, installs `requirements.txt` |
| `.github/social-preview.png` | Social preview image (1280x640) |
| `CITATION.cff` | Citation metadata (authors, license, release date, keywords) |
| `app.py` | Tables declared as Python classes and `@pxt.query` functions |
| `data/passes.csv` | Sample data |
| `data/riders.csv` | Sample data |
| `data/sessions.csv` | Sample data |
| `pixeltable.toml` | Project config: the local database plus a Pixeltable Cloud database (sizing, deploy excludes) |
| `run.py` | velodrome: load the timing feed and build the race dashboard |
| `udfs.py` | Pixeltable UDFs (`@pxt.udf`) in their own importable module, imported by `app.py` |
| `requirements.txt` / `pyproject.toml` | Dependencies (`pixeltable>=0.7.27`) |

**Tables**

| Table | Stored columns | Computed columns |
|-------|---------|------------------|
| `riders` | `rider_id`, `name`, `team`, `nation` | - |
| `sessions` | `session_id`, `name`, `track_m`, `gun_at` | - |
| `passes` | `pass_id`, `session_id`, `rider_id`, `lap`, `crossed_at` | `clock` |
| `laps` | `lap_id`, `session_id`, `rider_id`, `lap` | `end_at`, `start_at`, `lap_s`, `track_m`, `board`, `team` |

## Run in your browser (GitHub Codespaces)

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/pierrebrunelle/pixeltable-velodrome-lap-timing?quickstart=1)

1. Click **Open in GitHub Codespaces** above (or [this link](https://codespaces.new/pierrebrunelle/pixeltable-velodrome-lap-timing?quickstart=1)). The dev container installs Python 3.12 and `pixeltable>=0.7.27` from `requirements.txt`.
2. In the codespace terminal, create the tables, seed them and run the app:

   ```bash
   pxt schema update app.py velodrome
   python run.py seed        # riders, sessions and 111 transponder crossings; the laps and their times are computed on insert
   python run.py report      # print the dashboard and write report/index.html + report/report.md
   python run.py second 55   # crossings in whole second 55 (Timestamp.second in a SQL filter), with their milliseconds
   pxt errors velodrome/laps # failed cells, if any
   pxt dashboard             # browse the tables in Pixeltable's own dashboard
   ```


## Quickstart

Requires Python 3.11+ and `pixeltable>=0.7.27`.

```bash
git clone https://github.com/pierrebrunelle/pixeltable-velodrome-lap-timing.git
cd pixeltable-velodrome-lap-timing
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Create the tables in a local catalog directory named `velodrome`
pxt schema update app.py velodrome

python run.py seed        # riders, sessions and 111 transponder crossings; the laps and their times are computed on insert
python run.py report      # print the dashboard and write report/index.html + report/report.md
python run.py second 55   # crossings in whole second 55 (Timestamp.second in a SQL filter), with their milliseconds
pxt errors velodrome/laps # failed cells, if any
pxt dashboard             # browse the tables in Pixeltable's own dashboard
```

## Deploy to Pixeltable Cloud

The same `app.py` runs on [Pixeltable Cloud](https://pixeltable.com). Sign in (or get a free trial database with `pxt new`), point the second database entry in `pixeltable.toml` at your own database, then deploy:

```bash
pxt login                       # or: export PIXELTABLE_API_KEY=<your-api-key>
# edit pixeltable.toml: name = 'pxt://<your-org>:<your-db>'
pxt db update pxt://<your-org>:<your-db>                 # build the image and upload the project
pxt schema update app.py pxt://<your-org>:<your-db>       # create the tables at the database root (no per-app folder)
```

Keep keys in environment variables or `pxt secret set`, never in code.

## Code walkthrough

**1. Business logic is plain Python, in `udfs.py`.** A `@pxt.udf` function can be used as a column expression. Pixeltable records UDFs by module path (`udfs.lap_clock`), so they live in their own importable module rather than inline in the app: the daemon, serving workers and Pixeltable Cloud import it again by that path.

```python
# udfs.py
@pxt.udf
def lap_clock(seconds: float) -> str:
    """Format a lap time the way a timing board shows it: `m:ss.fff`, or `ss.fff` under a minute."""
    millis = round(seconds * 1000)
    minutes, rest = divmod(millis, 60_000)
    secs, ms = divmod(rest, 1000)
    return f'{minutes}:{secs:02d}.{ms:03d}' if minutes else f'{secs}.{ms:03d}'
```

**2. Tables are Python classes (`app.py`).** Annotated attributes are stored columns; attributes assigned an expression are **computed columns** (`end_at`, `start_at`, `lap_s`, `track_m`, `board`, `team`), evaluated incrementally on every insert or update and recomputed when their inputs change.

```python
# app.py
class Laps(TableModel, name='laps'):
    """One completed lap: from the crossing of lap N-1 to the crossing of lap N."""

    lap_id = pxt.Column(type=pxt.String, primary_key=True)
    session_id: pxt.String
    rider_id: pxt.String
    lap: pxt.Int
    end_at = crossing_at(session_id, rider_id, lap)
    start_at = crossing_at(session_id, rider_id, lap - 1)
    lap_s = end_at.seconds_since(start_at)
    track_m = track_length(session_id)
    kmh = 3.6 * track_m / lap_s
    board = lap_clock(lap_s)
    team = pxtf.coalesce(rider_team(rider_id), 'independent')
```

**3. Queries are functions (`app.py`).** `@pxt.query` wraps a Pixeltable query so it can be called from Python or exposed as a route:

```python
# app.py
@pxt.query
def crossing_at(session_id: str, rider_id: str, lap: int) -> pxt.Query:
    return (
        Passes.where((Passes.session_id == session_id) & (Passes.rider_id == rider_id) & (Passes.lap == lap))
        .select(Passes.crossed_at)
        .limit(1)
    )
```

## Learn more

- 🌐 Website: https://pixeltable.com
- 📚 Docs: https://docs.pixeltable.com
- 💻 Source: https://github.com/pixeltable/pixeltable (⭐ star it if Pixeltable is useful to you)
- 📦 PyPI: https://pypi.org/project/pixeltable/
- 🧩 More example apps: https://pierrebrunelle.github.io/awesome-pixeltable-apps/

**[More Pixeltable example apps →](https://pierrebrunelle.github.io/awesome-pixeltable-apps/)**

---

<sub>Built as part of a daily series of Pixeltable example apps · Pixeltable 0.7.27 · Python, incremental computed columns · Licensed under Apache-2.0.</sub>
