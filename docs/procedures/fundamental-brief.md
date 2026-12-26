# Judge an economy's fundamentals

How strong an economy's public finances and external accounts are, from QuFin's own numbers. It is a
view, so it stays in `private/research/` and is never committed. Commands run in `services/api`.

## 1. Build the pack

`uv run python -m app.cli analyst-pack --fundamental JPN` writes growth, prices, public finances,
external balance and reserves to `private/research/packs/`. Build it on the day of the brief.

## 2. Give the pack to the worker

The Fundamental Analyst ([roles.md](../roles.md)) sees only files. Step 2 of
[country-brief.md](country-brief.md) holds here too. What is special here:

- **Coverage first.** The pack says how many indicators of each part are held. For many economies most
  of public finances is missing: then there is no verdict on them (rule 11).
- **Counts have ids.** A count such as 2 of 7 names its part, `HELD_PUBLIC_FINANCES`, so step 3 can
  check it. A shortened amount says its scale: 1.31 trillion.
- **Same period.** The ten-year lines give the same month or quarter of each year. They show a trend
  without mixing seasons, and miss what happened between.
- **Currency.** An amount in dollars also moves with the exchange rate. A ratio to GDP also moves with
  prices and growth: a falling debt ratio does not show that debt was repaid.
- **Two debt measures** can both be present. They differ in scope and valuation, so they are not mixed.
- **Places** are only among economies with the same publisher, unit, frequency and adjustment (rule
  23). The euro area is not ranked, because its members are in the groups.
- **Reserves in months of imports** counts goods and services over four quarters. Reserves can exclude
  gold: the last table says so.

## 3. Check the numbers

1. Save the brief in `private/research/` as `DATE-CODE-fundamental-brief.md`.
2. `uv run python -m app.cli analyst-pack --check BRIEF.md --pack PACK.md` must find 0 numbers without
   support.
3. Read each sentence against its number, and each verdict against how much of that part is held.

A number without support is a defect (rule 44): the worker is not used again until the cause is fixed
and a test holds it.

## Done when

The check finds nothing, every sentence has been read against its number, and the brief is in
`private/research/`.
