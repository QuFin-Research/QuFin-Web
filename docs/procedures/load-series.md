# Load a series

From "we need this indicator" to live data. The rules are in [RULEBOOK.md](../../RULEBOOK.md); this
page only gives the order of the steps and the commands. Commands run in `services/api`.

## 1. Settle the source, before any code

1. Check the pair is really missing: `uv run python -m app.cli coverage-matrix --out FILE.csv`. If
   another series already serves that country and indicator, this is a source change (rules 16, 38).
2. Find the original producer, or the source rule 38 puts first.
3. On a new host, read `robots.txt` first and on its own. If it bars QuFin, stop and tell the owner
   (rule 28).
4. Read the terms and note the address, the date and the class (rule 7).
5. Read the publisher's own definition: what is measured, unit, adjustment, frequency (rule 10).

## 2. Look at the numbers

1. Read the whole history the source offers and find its first and last period (rules 33, 40).
2. Scan every change from one period to the next. Look up each large one: a real event, a new
   definition (a break, rule 42), or an error. **An unexplained jump means the series is not loaded.**
3. If the start is after January 1990, search three other places and write down what each one holds.
4. Compare with a second publisher where there is one. Two series are the same only if their numbers
   say so.

## 3. Declare it

| What | Where, under `services/api/app/data` |
|---|---|
| The series and its source | the source's own list (for example `commodity_ids.py`), read by `macro_catalog.py` |
| Shared name and explanation | `indicator_concepts.py` |
| Unit, currency and kind of change | `series_units.py` |
| Leading, coincident or lagging, with the reason | `cycle_classification.py` |
| Release time | `release_times.py` |
| Breaks | `contract_records.py` |
| Late start, proxy or other difference | `match_quality.py` |
| Terms and credit, for a new source | `licences.py`, `credits.py` |

## 4. Write the intake record

1. `uv run python -m app.cli intake-draft SERIES --write` reads the source and drafts the row.
2. Fill the remaining columns in `docs/intake-records.csv` from what was read in steps 1 and 2. Each
   search is `place => what it holds`, in a full phrase. What was not found is marked `OPEN`.
3. Until step 5 is done, `intake-check` reports only that `held_first` and `held_last` are not dates.

## 5. Load and publish

1. `uv run python -m app.cli ingest-SOURCE SERIES` loads it into staging, where nobody sees it.
2. `uv run python -m app.cli publish SERIES` runs every check and makes it live.
3. `uv run python -m app.cli register-contract`, then `sync-taxonomy`, then `build-calendar`.
4. `uv run python -m app.cli doctor` must show no error that names a series just loaded.

A supplier's request limit means waiting, not trying another way (rule 28). A held load is shown to
the owner with its reasons (rule 41).

## 6. Prove it

1. Compare every stored value with the source file, not only the latest.
2. `uv run python -m app.cli verify-coverage SERIES` reads the source again and must agree.
3. See the series in the API or on its page.
4. Update the source's rows in `docs/licence-register.md` and `docs/data-connections.md`, any judgement
   in `docs/assumptions-register.md` (rule 12), and its line in `docs/gap-notes.csv`.
5. Follow [change-review.md](change-review.md).

## Done when

The series is live, its values equal the source's, `intake-check` finds nothing, and every open
question is written down as `OPEN` or put to the owner.
