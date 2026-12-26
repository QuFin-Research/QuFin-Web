# Write a view on a currency pair or a commodity

What QuFin's data says about one pair or one commodity, with every number traceable. It is a market
view, so it stays in `private/research/` and is never committed. Commands run in `services/api`.

## 1. Build the pack

- A pair: `uv run python -m app.cli analyst-pack --pair USDJPY`
- A commodity: `uv run python -m app.cli analyst-pack --commodity WTI`

A code QuFin does not have is refused with the list of those it has. The pack goes to
`private/research/packs/`. Build it on the day of the view: an old pack makes an old view.

## 2. Give the pack to the worker

The FX Trading Analyst takes a pair, the Commodity Trading Analyst a commodity
([roles.md](../roles.md)). The worker sees only files, so what is not in the pack does not exist for
it. Steps 2 and 3 of [country-brief.md](country-brief.md) hold here too. What is special here:

- **Quotation.** `USDJPY` is yen per dollar: when it rises, the dollar gains. `EURUSD` is dollars per
  euro: when it rises, the euro gains. Futures positions are already turned to the pair's direction.
- **Rate gaps** use the latest period both sides have, which can be a month old. A policy move since
  then is not in them. A three-month gap can set an interbank rate against a Treasury bill.
- **Two sides.** Every pair has two. Late or missing data on one side weakens the whole view (S8).
- **Positions** are of one group of traders, on the report date, public some days later. An extreme
  says a trade is crowded, not when it ends.
- **Monthly prices** of metals, crops and coal are averages. They do not show today's price.
- **The EIA's monthly outlook** gives estimates for its newest months.
- **"Often watched beside it"** is a list of what to look at. Two numbers moving together do not show
  that one caused the other.
- **Low, high and share of values** are of the stored history, not adjusted for inflation.

## 3. Check the numbers

1. Save the view in `private/research/` as `DATE-CODE-view.md`.
2. `uv run python -m app.cli analyst-pack --check VIEW.md --pack PACK.md` must find 0 numbers without
   support.
3. Read each sentence against its number: is the direction right for how the pair is quoted, and is
   "rose" true over the period it claims?

A number without support is a defect (rule 44): the worker is not used again until the cause is fixed
and a test holds it.

## Done when

The check finds nothing, every sentence has been read against its number, and the view is in
`private/research/`.
