# Ingestion and retrieval

How data gets into QuFin (ingestion) and how it gets out to the dashboard, the API and the backtests
(retrieval). This is QuFin's own description of its processes and is the property of QuFin
(rule 24 in `RULEBOOK.md`). It describes what exists today and marks what is still planned. Source
by source connection details are in `docs/data-connections.md`; where each number on a page comes
from is in `docs/data-provenance.md`. A change to either process updates this file (rule 27).

## 1. The path of one number

```
publisher's API
  -> connector      (fetch, retries, raw copy saved)
  -> parser         (series, periods, units as published)
  -> validation     (complete, units declared, no duplicates, schedule)
  -> point-in-time store   (every value with the dates it was known)
  -> API            (as published on any date, changes, freshness, names)
  -> dashboard, scorecard, backtests
```

Example: the US unemployment rate (`UNRATE`). FRED serves every published value of every month with
the dates each was current. The connector saves that response untouched in the raw zone, the parser
turns it into dated values, the store keeps each revision as its own row, and
`GET /v1/macro/series/UNRATE?asOf=2026-09-10` returns the series exactly as the public knew it that
day. The same call without `asOf` returns the latest values. The dashboard draws the chart from it.

## 1b. Layers (ADR 0007)

| Layer | What it is here |
|---|---|
| Bronze | The raw zone: every source response, immutable, with a checksum (`data/raw`, `QUFIN_RAW_DIR`) |
| Silver | The point-in-time tables: `macro_series`, `macro_observations`, `dim_country_taxonomy` |
| Gold | Tables derived at ingest: `fact_economic_calendar` (release date, previous, first print; consensus and surprise stay empty until licensed). The scorecard's change rates and z-scores are still computed on read |

Commands: `python -m app.cli sync-taxonomy` (codes, pillars, countries), `build-calendar`,
`seed-benchmarks` (the 15 benchmark G20 and GCC indicators with their latest real values).

## 2. Ingestion

**Trigger.** A command per source (`python -m app.cli ingest-fred`, `ingest-eia`, `ingest-cftc`,
`ingest-ecb`, `ingest-oecd`, `ingest-treasury`), run by hand today. *Planned:* a scheduler (Dagster,
backlog P1-07 to P1-10) running each source on its release calendar, with alerts when a load fails
or a series is late.

**Steps, in order**

1. **Fetch** through the shared connector base: official API only, HTTPS, retries with backoff,
   rate-limit pauses where the source needs them, errors that never reveal a key.
2. **Keep the raw response** in the raw zone before anything reads it. It is written once, never
   overwritten, and listed with its checksum in `manifest.jsonl`, so any stored number can be traced
   to the exact bytes it came from.
3. **Parse** into dated values plus the units, frequency and adjustment as the publisher states
   them. SDMX sources (ECB, OECD, IMF, BIS) share one parser.
4. **Validate** before storing: the series must be complete over its range, the source's units must
   match the unit kind and currency QuFin declared (rule 23), and the data must not duplicate
   another stored series (rule 16).
   Then the store compares the load with what it holds (rule 41, `app/domain/load_checks.py`): a load
   that is cut short, in another unit, rebased, wrongly spaced or dated in the future is **held**,
   not written, until the owner decides (`held-loads --accept` or `--reject`).
   A new series needs a valid intake record or the load is refused; its first load is **staged** and
   `publish` makes it live once every check passes (rule 45).
5. **Store point in time.** A row is one value of one period together with `realtime_start` and
   `realtime_end`, the first and last day that value was the published one. A revision closes the
   old row and opens a new one. Sources that serve their whole revision history (FRED/ALFRED) are
   stored as served. Sources that serve only current values (EIA, ECB, OECD, Treasury, BLS, BIS) are stored by
   comparing with what QuFin already holds: a new period is dated by its release, a changed value
   becomes a new row from the day QuFin sees it. Nothing is ever overwritten.
6. **Store the description** of each series: source and publisher, official title, units, unit kind
   and currency, frequency, seasonal adjustment, country, pillar, business-cycle tag, the release it
   belongs to and any delay notice, plus its first period, last period and row count, so no page has
   to count a table to show them (rule 15).
   Each series is also given its canonical code, pillar and unit scale (ADR 0007), so it can be
   found by `ISO3.PILLAR.INDICATOR.FREQ.ADJ` and read by indicator or by country.
7. **Finish with the release check** (`check-data`): every series against its release schedule,
   the duplicate check and the unit declarations. A load that leaves any series overdue,
   discontinued or needing review exits with a failure. Bulk loads also refresh the database
   statistics so the planner keeps using the indexes.

**Where it is stored.** Local SQLite today (`services/api/qufin.db`), with versioned migrations
(`migrations/versions`) so the schema is reproducible. *Planned:* Postgres with TimescaleDB, and an
object-store raw zone with versioning (backlog P1-03, P1-05).

### 2b. The scheduled refresh

`app/cli.py refresh` (`uv run python -m app.cli refresh`) runs the same plan as the admin panel's
button, in its own process: a server restart or a sleeping machine does not interrupt it. A
scheduler runs it **every 15 minutes**; it fetches only what is due, so a quiet tick costs one
database read and starts no run (nothing is written to the panel's history).

- **What is due.** A series whose next release has arrived, or that is overdue (rule 35).
- **Release moments.** Where the publisher's own schedule gives the hour
  (`app/data/release_times.py`: the EIA weekly report, Wednesday 10:30 ET and Thursday 12:00 ET
  after a holiday; Treasury's monthly datasets, 3 pm ET), the economic calendar
  (`fact_economic_calendar.release_at`) holds the moment in UTC. A series with a scheduled moment
  is not asked at all before it, then every 2 minutes for 30 minutes, then the tiers below. A
  series with no recorded hour keeps the date-only behaviour. The BLS iCal file refuses automated
  requests, so BLS hours are not fetched.
- **Watching.** `refresh --watch` keeps running and sleeps until the next release moment (never
  more than 15 minutes), so no scheduler tick is needed for releases that have a recorded hour. A
  run that loaded data rebuilds the calendar, which turns the release into a released event and
  schedules the next.
- **Lanes.** The watcher asks each supplier on its own (`app/jobs/lanes.py`): a release lane for
  series at their release moment and a routine lane for the rest, each in its own thread with its
  own retry waits and its own run record. A supplier that hangs or is retrying delays no other. A
  release step is stopped after 5 minutes. The release check and the calendar rebuild run when the
  lanes are quiet, or every 30 minutes. A one-off `refresh` and the panel's button still run one
  after another.
- **Arrivals.** `arrivals` notes, to the second, when a new or changed figure was first seen. It
  is appended and never changed. A series' first load is not noted.
- **Watchdog.** `app/jobs/watchdog.py` reads only the calendar and the stored data. A release with
  a confirmed time that has not arrived is late after 2 minutes (tier A: US jobs, CPI and producer
  prices), 15 minutes (tier B: other headline reports, told by the release name) or 60 (tier C).
  The watcher shows a Windows notification once per late release, and the admin alerts list them.
  These are alert limits, not a promise of delivery within them.
- **Live feed.** A newly arrived figure marks its calendar event released at once.
  `GET /v1/macro/calendar/stream` sends it to open pages as a server-sent event, reading the
  arrivals once a second; the browser resumes from the last one it saw. The calendar page
  (`/dashboard/calendar`) puts it in its row without reloading. A calendar event carries
  `firstObservedAt` and `delaySeconds`: the publisher's own lateness and QuFin's look for the
  figure, together.
- **The race.** From the minute of a US labour or price release with a confirmed time, the
  watcher asks the BLS API and FRED every 20 seconds for the new period of the same series
  (`app/jobs/race.py`) and keeps the seconds each took. `python -m app.cli race` prints them. No
  figure is stored or shown, and no series changes its source without rule 38. BLS release pages
  are not read: rule 28 bars scraping where an API exists.
- **Supplier notices.** `python -m app.cli pause abs --until 2027-01-04 --reason "..."` records
  an outage, a holiday or a postponement: no program asks that supplier before the date, the
  calendar and the refresh page show the reason, and `--end` lifts it. The owner records it; no
  notice is read automatically.
- **Rescheduled releases.** Where a publisher's own calendar (BEA, Census, ONS, Eurostat, or FRED
  for the BLS reports) no longer lists a typed-in release day and lists another close by, the
  calendar's day is used and the row says it moved. Every other disagreement, and a day with
  nothing close by, keeps the typed day and `build-calendar` warns. Statistics Canada's typed days
  have no calendar to check them against.
- **The button's lanes.** The panel's Refresh asks each supplier in its own lane: three tries
  within 30 seconds, then that supplier is recorded as failed and the run ends without it. A
  supplier resting after failures, one that refused, and one the background refresh is asking are
  skipped, each with the reason. The run says how many suppliers refreshed and when each failed one
  last loaded.
- **What a day means.** `scheduleStatus` is confirmed, estimated, not_scheduled or unavailable
  (`app/data/schedule_status.py`). No day is shown for the last two; `scheduleNote` says why.
- **Undated major releases.** A tier A or B release expected within 48 hours on an estimated day
  only raises an operations alert and is paged once by the watcher.
- **One Eurostat date, many countries.** A series takes a Eurostat release day only if it falls no
  earlier than its usual lag less half a period; a country already ahead of the release waits for
  the next one.
- **Time zones.** Moments are stored in UTC with the publisher's zone. `GET /v1/macro/calendar`
  takes `tz` (an IANA name such as `Europe/Berlin` or `America/Toronto`) and returns
  `releaseAtLocal` with that zone's offset, so each user sees the release on their own clock and
  daylight saving is handled by the zone database.
- **Back-off (rules 28 and 35).** `refresh_attempts` records when each series was last asked. From
  the first time it was asked for a release it is asked every 15 minutes for 2 hours, then hourly
  until 6 hours, then every 3 hours. Once it is overdue (past its grace) it is asked once a day.
  Every wait ends on the clock (each quarter of an hour, the hour, 00, 03, 06 ... UTC, and 06:00
  UTC for the daily ask), and the looks fall on :00, :15, :30 and :45, so waiting series are asked
  together and not at a different minute each. A
  series the release check calls discontinued or in need of review is never asked automatically. A
  new period starts a new back-off. `--force`, and the panel's button, ignore the wait.
- **Refusals (rules 28 and 35).** A 403 blocks the supplier at once. A 429 is retried on the ladder
  and blocks the supplier only if it outlasts it. A block is stored (`supplier_blocks`) and lasts
  for every later run, including the panel's button and the `ingest-*` commands, until the owner
  runs `uv run python -m app.cli clear-block <source>` (`blocks` lists them).
- **One at a time.** A lock file (`services/api/.refresh.lock`, not tracked) and the running-run
  check in `job_runs` stop two ticks from running at once. A lock older than the run budget
  belongs to a dead process and is replaced.
- **Budget.** The retry ladder (rule 35) may use at most 90% of `refresh_run_timeout_seconds`; the
  release check runs last (rule 2). An overdue series is a finished run, not a failure.

- **Staging.** Each staged candidate is asked once a day, whether it loads or not, by the
  scheduler or the button, and again only at the release moment of the series it is timed against.
  While the BIS service is down, its candidates are read from the BIS download files, as
  `ingest-bis` does; a file older than the last load changes nothing.
- **An estimated day.** Where no publisher or supplier gives the coming day, the calendar holds an
  estimate from the usual lag, marked `estimated`, without an hour and never on a weekend. The
  refresh still asks at the publisher's usual hour on that day. Days read by hand from a
  publisher's schedule are in `app/data/official_dates.py`.
- **A known day without an hour.** A series is asked from the day the calendar gives for its
  release, not only from its usual lag, which errs late. If a day of asking does not bring it, it
  is asked once a day until the usual lag has passed. A day before the period has ended is not
  used: it belongs to an earlier period or another table of the same release.
- **An estimated day.** It comes from release dates that are themselves partly assumed and err late,
  so the publisher is asked once a day from seven days before it, never before the period has ended.
  OECD is left out: its hourly limit is tight. A release more than seven days ahead of its estimate
  is still found late.
- **Shown on its own page (Admin, Refresh timetable).** `GET /v1/admin/timetable`
  (`app/jobs/timetable.py`) gives the waits, the next look, each supplier's next ask and what the
  last runs did; `GET /v1/admin/timetable/checks` lists every series and every staged candidate
  with its next check, the reason and its next release. Both use the functions and constants the
  plan runs on, so the page cannot differ from the refresh.
- **What counts as a contact.** Each command a refresh runs reports the requests it sent, by
  supplier, and the run's step keeps them with its start and end time. A step that sent none (a
  spent request budget) is not a contact. Steps from before 29 Dec 2026 have no count: they prove
  a contact only by the series they loaded. Loads by hand and the daily check are not run records.
- **The daily check reads a day's share.** After the doctor, `daily-check` reads a thirtieth of the
  recorded series at their sources (`app/jobs/source_check.py`, `READ_EVERY`), those read longest
  ago first, so the whole list is compared with its sources in 30 days. A series that differed is
  read again once a day, at most another thirtieth of them, so a day never passes two shares. The
  comparison is of the series' shape (first and last period, frequency, missing periods, how far
  behind), not of its values: a revised value is picked up when the series is next fetched. A change at a source that brings no release (a longer history, a changed
  frequency) can therefore take up to 30 days to be seen. A run lasts at most 90 minutes (the
  Windows task is stopped at two hours). It asks the OECD within the same hourly
  request budget as the loads. It reports apart: a
  source that differs, a source that did not answer or refused, and a series not read for 45 days.
- **A running scheduler keeps the series list it started with.** It leaves a mark of that list with
  its heartbeat, and the page warns when the list or the timetable has changed since: restart the scheduled task
  "QuFin data refresh" so that new series are asked for. Stopping the task can leave its program
  running, so end any `refresh --watch` process that is left before starting the task again.
  The task runs without a window (`scripts/schedule-tasks.ps1`): closing the terminal window it
  used to open ended the refresh half way.

### 2c. Release clocks and the calendar by release

A publisher releases a report at the same local clock time on every date it schedules, so
`app/data/release_clocks.py` keeps one clock per release (source and the release name the source
gives the series: the BLS job openings report is 10:00 New York, its other reports 08:30). The
clock and a day give a UTC moment through `zoneinfo`, so daylight saving follows each publisher's
own zone and a user sees the moment on their own clock (`tz`). A release with no verified clock has
no hour. `GET /v1/macro/calendar/releases` returns the calendar by release: one row for a bloc
release (several countries together) or for the indicators of one report, with the events inside.

The day comes from the supplier where it publishes one: `fetch-release-dates` reads FRED's release
dates (taken from the agencies' own calendars) and Eurostat's euro indicators calendar into
`published_release_dates`, and `build-calendar` takes the first date after a series' last release.
Where none is stored, the day is estimated from the usual lag and the time source says so.

A user sees the calendar on their own days: `tz` moves each moment to their clock, `localDate` is the
day there (a 08:30 Tokyo release is the evening of the day before in Toronto), and `from` and `to`
filter by those days. An event with no recorded hour keeps the publisher's date.

## 3. Retrieval

**The API** (FastAPI, `/v1`), organised by what it serves:

| Endpoint | What it returns |
|---|---|
| `GET /macro/series` | every macro series: names, units, cycle, source, release status, timeliness, latest changes |
| `GET /macro/series/{id}` | one series; `asOf` gives it as published on that date, `start` and `end` limit the range |
| `GET /macro/series/{id}/revisions` | every value a period has had and when each was published |
| `GET /macro/calendar`, `/macro/calendar/releases`, `/macro/calendar/stream` | releases on the user's clock, and each figure as it arrives |
| `GET /positioning`, `/positioning/{symbol}` | CFTC positioning with the COT index; `asOf` respects release dates |
| `GET /scorecards/countries` | country scores with confidence and pending releases; `asOf` for any past date |
| `GET /scorecards/methodology` | what QuFin tells users about the scorecard (shown or hidden, rule 20) |
| `GET /assets`, `/assets/{symbol}` | market snapshots and detail (sample data until a licensed price feed exists) |
| `POST /backtests` | runs a backtest through the API |
| `/decisions`, `/auth/...` | the user's decision journal, sign-up, sign-in, sign-out |

**Point-in-time reads.** Every read of data that gets revised takes an `asOf` date. The store answers
it with a range filter on `realtime_start` and `realtime_end`, so a backtest or scorecard sees only
what had been published by then, never a later revision (rule 6).

**What is computed when asked, not stored.** Changes over one, three and twelve months, taken within
a single vintage, so a revision never appears as a move; percent for quantities, points for rates,
none for series already published as a change (rules 13, 22). Daily and weekly series are compared as
28-day averages. Freshness and timeliness weight per series (rules 3, 5). Display names,
acronyms, explanations and cycle tags come from the catalog, not the database, so a rename or re-tag
needs no reload. The scorecard is computed from the store at the requested date.

**Every response states its origin.** Each data endpoint returns `data` (`live` or `sample`) or
`freshness`; a test fails if a new endpoint does not (rule 8). Whether the scorecard recipe is
included is QuFin's choice, a setting; origin, freshness, confidence and pending releases are always
included.

**Speed.** Each read a page relies on is served by an index and listed in a test that fails if the
planner scans a data table (rule 15).

**Access.** Accounts use a server-side session cookie (`SameSite=Lax`), an explicit list of allowed
origins, and an origin check on every request that changes data.

**The dashboard** (`apps/web`, Next.js) reads only this API, through one client and TanStack Query.
Without the API it shows sample data, labelled as sample on every page. The Macro page can show a
series as actual values or as its change over a year (rule 22).

## 4. Not built yet

- Alerting and a production scheduler (the 15-minute tick is a command; the host that runs it, such as cron or a platform job, is not set up), Postgres/TimescaleDB, the object-store raw zone.
- Release *times* for most sources: only the EIA weekly report and Treasury's monthly datasets have a recorded hour. The BLS (iCal refuses automated requests), BIS (RSS, 10:00 GMT), ECB, ONS and Eurostat calendars are still to be read; OECD, IMF and CFTC do not publish a machine-readable calendar. FRED mirrors an agency later than the agency publishes, so a series taken from FRED is asked at the agency's moment but may appear later.
- A multi-series chart endpoint that puts series on a common basis (rule 23) and converts currencies
  at a stated rate and date.
- Per-person or per-organisation disclosure of the scorecard recipe (today one setting for all).
- Connectors for the World Bank and central banks (backlog P1-23 and P1-24).

## Holes

The daily check (`doctor`) looks for a missing period inside every live series, daily and weekly
ones included. `docs/known-holes.csv` lists the ones already there on 1 January 2027 in series with
a history note or an intake record; any other hole is an error. The list is not a reason: the reason
stays in the note or the record. It was made from what was stored that day, so whether each note
explains each of its periods has not been checked one by one.

Every row in `docs/known-holes.csv` carries a `review_after` date. Past that date it no longer
counts and the hole is raised again. The rows of 1 January 2027 have no `reason` yet; their dates
are spread from 1 April to 29 June 2027 so that they come back a few series at a time.

## Jumps

The doctor also judges the three newest figures of every live series with at least 36 earlier
changes (`app/domain/jumps.py`). The change is the percent change, or the difference where a value
is zero or negative. A figure is a jump when its change is more than 8 robust standard deviations
(median absolute deviation) from the usual change and larger than every earlier one but the
largest, so one old outlier does not hide a later break of the same size; a large change taken
straight back (one wrong figure) counts once. A series far calmer now than in its early years can
still hide a break behind them. A move made twice or more
before is not raised, and the threshold is set for few false alarms: smaller breaks are missed. How
many is not measured, as there is no list of known breaks to test it on. It is a
warning to check the figure, never a reason to change it; no supplier is asked. Once checked, it is
listed in `docs/known-jumps.csv` with its `reason` and `review_after`.

## Runs, requests and alarms

Every request passes the shared gate (`app/connectors/throttle.py`), which records it for 30 days:
the supplier, what was asked (method, path, parameters, and the series of a POST body), the answer,
the time taken, the command and the refresh run. Keys and tokens are never written: parameters that
name one and path parts shaped like one are left out, and headers are not recorded.

- The admin panel's Refresh timetable page, tab Past runs, lists the runs (trigger, time taken,
  outcome, requests, series, failed, tried again) and opens one by supplier.
- `python -m app.cli request-log --hours 24 --repeats 20` gives the same from the command line,
  including loads made by hand and the daily check.
- Alarms on the last 24 hours (`app/jobs/run_log.py`): a run failed or was interrupted; a run took
  over 15 minutes; more than 10% of a run's requests (10 or more) were asks that had already failed.
  They show in the app, and the watcher raises a Windows notification once for each.

FRED is asked for a series' release and producers once in 7 days (`macro_series.release_checked`).
A refresh's steps do not run `ANALYZE`: it holds the database for seconds, and many loads queued on
it until some failed with "database is locked". The daily check runs it.

The scheduler records each supplier it asks as its own run; the refresh timetable joins those it
started together into one round for its "Last run". A run's "New or revised" counts the figures of
served series that arrived in it (`arrivals.run`, migration 0025). It is not the number of series
asked, and a run from before it was counted shows a dash. Opening a run lists the series it asked
for with the newest figure now held, and each figure it changed with the value before
(`arrivals.before`, migration 0026).
