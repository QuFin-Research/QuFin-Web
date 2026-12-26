# Audit coverage

What QuFin holds, what is missing and what is wrong with what it holds. The audit reads and reports;
it changes no data. Commands run in `services/api`.

## 1. Collect the evidence

These only read and can run at the same time:

| Command | What it tells |
|---|---|
| `uv run python -m app.cli coverage-matrix --out FILE.csv` | Every country against every indicator |
| `uv run python -m app.cli doctor` | Faults, late publishers, missing declarations |
| `uv run python -m app.cli intake-check` | Problems in the intake records |
| `uv run python -m app.cli held-loads` | Loads waiting for the owner |
| `uv run python -m app.cli source-health` | Suppliers that are failing or blocked |
| `uv run python -m app.cli analyst-pack --coverage` | One file with late series, unexplained starts, missing periods and gaps |

`uv run python -m app.cli verify-coverage SERIES` reads a series at its source. It spends that
supplier's request allowance (rule 28), so use it for the series in question, not for all.

## 2. Judge each finding

The Data Analyst worker can read the coverage pack and return its findings. Check each one against the
pack before using it.

| Finding | Question to answer |
|---|---|
| Gap | Does the indicator exist there? Is a source known, and who must act? |
| Late start | Is the reason the producer's own, or is it marked `OPEN` (rules 33, 40)? |
| Not declared | The start was looked at, but no declaration says what the source offers (rule 41) |
| Overdue | Is the publisher late, or did QuFin's own load fail? Look at the publisher. |
| Proxy | Is it still the closest match (rule 39)? |
| Break | Is it registered (rule 42)? |

Compare the doctor's errors with the last audit: only a new error is a new problem.

## 3. Write the workbook

1. Correct `docs/gap-notes.csv`: who must decide, what blocks an item. The next command names any note
   whose gap has been filled.
2. `uv run python -m app.cli gap-workbook --out "FILE.xlsx" --record` writes the workbook and keeps
   today's totals in `docs/coverage-history.csv`.
3. Open it in Excel and save it once, or run `scripts/recalculate.ps1` on it.
4. `uv run python -m app.cli gap-workbook --check "FILE.xlsx"` must find no difference from the database.

## 4. Report

In this order: what is wrong, what changed since the last audit, the most useful gaps to close next,
and what only the owner can decide. Each finding names its series id and the evidence. A guess is
called a guess.

## Done when

The workbook agrees with the database and every finding has evidence and a next step.
