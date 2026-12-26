# Review the scorecard

What moved the score, whether late data tilts it, and whether it has been shown to predict anything.
The pack shows weights and single scores, which are part of the recipe (rule 20): it and the review
stay in `private/`. Commands run in `services/api`.

## 1. Build the pack

`uv run python -m app.cli analyst-pack --scorecard` takes a minute or two. It replays the scorecard on
the first of every month since 2012 from what had been published by then (rule 6), runs the bias gate
(S7) and one fixed test against the broad dollar index.

## 2. Give the pack to the worker

The Quant Analyst ([roles.md](../roles.md)) follows these:

- **The bias gate** shows that late and missing data do not tilt the score. It says nothing about
  whether the score is useful.
- **A hit rate** is read with four things beside it: the number of results that share no month, the
  margin, how often the dollar simply rose, and how well its own trend did. Inside the margin, or no
  better than a baseline by more than chance, the finding is "not shown to predict".
- **The test is fixed.** Its score, horizons and market were chosen before the result. Another test is
  a new experiment: it is written down first, with the result that would make it fail, and every test
  tried is counted ([validation standard](../model-validation-standard.md)).
- **Past scores use today's recipe**, which was written knowing those years. They are not forecasts
  that were made then.
- **"If left out"** shows how much one indicator matters today. It is not a reason to drop it.

## 3. Check the numbers

1. Save the review in `private/research/` as `DATE-scorecard-review.md`.
2. `uv run python -m app.cli analyst-pack --check REVIEW.md --pack PACK.md` must find 0 numbers without
   support, other than the ends of the scale (-3 and +3) and the 50% mark.
3. Look for any claim of accuracy. None may be made to a user before the validation standard is met.

## 4. If a change is proposed

The recipe changes only after the bias gate, a point-in-time backtest and the owner's approval, and is
recorded in [scorecard-versions.md](../scorecard-versions.md) without disclosing the recipe.

## Done when

The check finds nothing, no claim goes further than its test, and the review is in `private/research/`.
