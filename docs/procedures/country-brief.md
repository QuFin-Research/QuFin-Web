# Write a country brief

What QuFin's data says about one economy, with every number traceable. The brief is a market view, so
it stays in `private/research/` and is never committed. Commands run in `services/api`.

## 1. Build the pack

`uv run python -m app.cli analyst-pack --country JPN` writes the economy's numbers to
`private/research/packs/`. It opens the database for reading only. Build it on the day of the brief:
an old pack makes an old brief.

## 2. Give the pack to the Macro worker

Pass the pack's path and one question: a country brief (Macro Analyst), or which indicators matter and
which are missing (Macro Economist). Both roles are in [roles.md](../roles.md). The worker sees only
files, so what is not in the pack does not exist for it.

What the worker follows:

- Every number is copied from the pack and stands on one line with its series id, period and unit. It
  may be rounded, never recalculated.
- A series marked `LATE` is called late where it is used. One marked `DO NOT USE` is left out.
- For anything under "Not held", the answer is "QuFin does not hold this", with no figure.
- A caution (a close proxy, a different definition) is said beside the number it touches (rule 39).
- Countries are compared only on the same definition and frequency (rule 23).
- A forecast is never stated as a fact, and nothing is said about what a person should buy or sell.
- The brief has the shape at the end of `docs/roles.md`.

## 3. Check the numbers

1. Save the brief in `private/research/` as `DATE-CODE-brief.md`.
2. `uv run python -m app.cli analyst-pack --check BRIEF.md --pack PACK.md` must find 0 numbers without
   support. It catches a number that is not in the pack or belongs to another series on that line. It
   does not judge the words.
3. Read each sentence against its number: is "rose" true, over the period it claims?

A number without support is a defect (rule 44): the worker is not used again until the cause is fixed
and a test holds it.

## 4. Hand over

Give the owner the conclusion first, then what is missing or late. A judgement about the data itself,
such as a doubtful definition, goes in the assumptions register (rule 12); the view does not.

## Done when

The check finds nothing, every sentence has been read against its number, and the brief is in
`private/research/`.
