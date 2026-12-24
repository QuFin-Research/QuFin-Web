# Proposal: intake gate, doctor redesign and pre-push checklist

Status: APPROVED by the owner on 23 Dec 2026 and built as rule 45 (rulebook v3.16). Open questions
were settled by default: probe after each ingest and on demand, records written per country as each
is revisited (the existing series are listed in `docs/intake-legacy-series.txt`), and an `OPEN` item
shows a flag and does not block.

## 1. The failure (rule 44 record)

- **What happened.** Series were loaded from the first row of the source table and described as
  "the source has nothing earlier" without the rule 40.1 search (earlier tables, retired files,
  the producer's other products). Holes inside a series (Hong Kong unemployment before 1993) were
  not detected. The held-versus-offered record (rule 40.3) was a paragraph, not a per-series
  record. The owner had to point this out each time (Switzerland, then Hong Kong).
- **Root cause.** The rules are prose. Nothing stops a load that skips them. The doctor (rule 36
  g) compares the stored series with the coverage declaration, but the declaration is typed by
  the analyst, so a short or wrong declaration passes. The doctor never reads the source.
- **Closing the loop (rule 44 c).** A gate before the load, and a doctor that reads the source
  itself, so the same class fails loudly.

## 2. Proposed rule 45: the intake gate

**Text (draft).** No series is first loaded, or reloaded after a source change, until its intake
record exists and `intake-check` passes. The record is one row per series in
`docs/intake-records.csv`, filled from what the tool read at the source on the date stated, not
from memory:

| Field | Content |
|---|---|
| `offered_first`, `offered_last`, `offered_frequency` | first and last non-empty period the source offers, read by the connector's probe |
| `held_first`, `held_last` | what is stored (target 1990-01-01, rule 33) |
| `holes` | count of missing periods between first and last, and the reason found at the source, or `UNEXPLAINED` |
| `older_search` | the list of places searched for older data (tables, retired ids, historical files, the producer's other products), each with its result; at least three for any series whose offered first is after 1990-01-01, or `OPEN` with what remains to be found |
| `late_reason` | why it starts late, quoting the source page or table note, or `OPEN` |
| `latest_check` | latest period against the producer's latest release on the day of loading (rule 40.2) |
| `terms` | URL, date read, licence class (open, attribution, non-commercial, unknown) |
| `one_source` | the other series for the same country and concept, and which one stays (rules 16, 38) |
| `breaks` | discontinuities found, each registered (rule 42), or `none found` with how checked |

**Wording rule.** A note may say "the source has nothing earlier" only if the `older_search` field
lists what was searched. Otherwise it says "this table has nothing earlier".

**Open items.** `OPEN` is allowed, but the series shows an "incomplete: older data not located"
flag beside the indicator (rule 40.4), and the item is listed in the assumptions register until
closed.

## 3. Doctor redesign (rule 36)

1. **Doctor reads the source.** A new `verify-coverage` check calls each connector's probe and
   compares the offered first, last, frequency and hole count with the stored series and with the
   declaration. A mismatch fails. It runs on a schedule and after each ingest of that source, at
   the supplier's request pace (rule 28), not on every doctor run.
2. **Declarations are generated, not typed.** `declared_first`, `declared_last` and
   `declared_frequency` are written by the tool from the probe. A hand-edited declaration that
   differs from the probe fails.
3. **Holes are checked.** The doctor counts missing periods for the series' frequency between
   first and last. A hole with no explanation in `HISTORY_NOTES` and the intake record fails.
4. **Late start needs its search.** A stored first after 1990-01-01 with no `older_search` entries
   in the intake record, or a note claiming "nothing earlier" that the record does not support,
   fails.
5. **New series are enforced from day one.** Appendix D keeps the legacy population (about 960
   series without declarations) in phase one, but any series added after the approval date is in
   phase two immediately: a defect fails the run.
6. **The report is not filtered.** After each ingest the run prints a per-source summary: series
   loaded, defects by check, open items. A per-series line is printed for a new series.

## 4. Pre-push checklist (for every new or changed series; also the pull request template)

1. Probe the source: offered first, last, frequency, holes. Write the intake record.
2. Offered first after 1990? Search for older data in at least three places, log each, state the
   reason from the source or mark `OPEN`.
3. Holes? Find why at the source, record, do not fill.
4. Latest period equals the producer's latest release today? Replace stopped tables.
5. Terms read, URL and date recorded, licence class set (tag if not open).
6. One source per country and concept; remove the superseded series with `prune-stale --yes`.
7. Breaks registered (rule 42).
8. Wire the catalog, units, concept, variant name (rule 18), cycle, release clock, notes.
9. Load, then run `doctor` and read all of its lines for the new series; run `verify-coverage`.
10. `ruff format`, `ruff check`, `mypy`, full `pytest`.
11. Register, declarations, connections and licence documents updated; no tool or assistant names
    (rule 25); one commit; check the message; push the branch.

## 5. What the owner would approve

- New rule 45 (Mandatory), with cross-references from rules 33, 36, 40, 41 and 44, and an Appendix B
  index row.
- Rule 36 (g) extended by points 1 to 6 of section 3; Appendix D gains the new-series clause.
- A rule 26 change-log row.
- Implementation (separate pull request, tests first): `docs/intake-records.csv`, an `intake-check`
  command, connector probes (`probe()` on each client), the `verify-coverage` doctor check, a pull
  request template, and `tests/test_rulebook.py` and `tests/test_doctor.py` additions.

## 6. Open questions

1. Probe frequency: after each ingest and weekly, or only after each ingest?
2. Backfill: should the intake records for the existing series be generated by the probe in one
   pass (about 2,200 series, a long run at one request a second per host), or per country as each
   is revisited?
3. Should an `OPEN` older-data item block publication, or show a flag only (as proposed)?
