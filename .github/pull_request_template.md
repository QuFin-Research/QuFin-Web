## What changed

## Checklist for every new or changed series (rules 33, 40, 45)

- [ ] Probed the source (`uv run python -m app.cli intake-draft <series>`): offered first, last, frequency and missing periods are in `docs/intake-records.csv`, not typed from memory
- [ ] Offered first after 1990-01-01: searched at least three places for older data (earlier or retired tables, the producer's historical files, its other products), each logged as `place => result`, or marked `OPEN` with what is left
- [ ] Missing periods: the reason found at the source is recorded; nothing is filled or estimated
- [ ] Latest period equals the producer's latest release today; a stopped table is replaced
- [ ] Terms read (address, date, licence class); the licence tag is set if the class is not open
- [ ] One source per country and concept; a superseded series is removed with `prune-stale --yes`
- [ ] Breaks registered (rule 42)
- [ ] Catalog, units, concept and variant name, cycle, release clock, `HISTORY_NOTES` and the coverage declaration are in place
- [ ] Loaded into staging, then `publish` made it live (it fills in what is held); `verify-coverage` agrees
- [ ] No load of it is waiting in `held-loads`
- [ ] `ruff format`, `ruff check`, `mypy`, full `pytest` and `intake-check` pass
- [ ] Register, declarations, connections and licence documents updated; no tool or assistant names (rule 25)
