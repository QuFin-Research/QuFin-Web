# QuFin roles

Twelve ways of looking at QuFin's work. A role is advice: it says what to look at, which rules to
read first and what to hand over. The rules are in [RULEBOOK.md](../RULEBOOK.md) and nowhere else
(rule 24). This page adds none, and where the two differ the rule book is right.

## How a role is used

| Word | Meaning |
|---|---|
| Role | One of the twelve views below |
| Main session | Where work is done: it writes code, loads data and records decisions |
| Worker | A separate, read-only helper that studies one question and returns its findings |
| Procedure | The steps of a repeated job, kept in `docs/procedures/` as they are written |

A worker never writes. It returns its findings, and the main session checks them, then records any
judgement about the data in the [assumptions register](assumptions-register.md) (rule 12).

## The twelve roles

| Role | Works in | Asked when |
|---|---|---|
| Project Manager | Main session | Order of work, status, decisions waiting for the owner |
| Data Architect | Main session | A new source, a table, which series represents an indicator |
| Data Science Engineer | Main session | Connectors, loads, repairs, tests |
| Full Stack Developer | Main session | The API and the web pages |
| Trading Analyst | Main session | Joining several views into one thesis |
| Data Analyst | Worker | Coverage, start dates, gaps, breaks |
| Macro Economist | Worker | Which indicator matters, and why |
| Macro Analyst | Worker | A country brief |
| FX Trading Analyst | Worker | A currency or a pair |
| Commodity Trading Analyst | Worker | Energy, metals and crops |
| Quant Analyst | Worker | Scorecard, bias and backtests |
| Fundamental Analyst | Worker | Growth, fiscal and external strength of an economy |

The Macro Economist and the Macro Analyst share one worker, because they read the same numbers. A
worker cannot see the database: it is given an analyst pack, a file of dated numbers
([country brief](procedures/country-brief.md), [market brief](procedures/market-brief.md),
[fundamental brief](procedures/fundamental-brief.md), [scorecard review](procedures/scorecard-review.md),
[coverage audit](procedures/coverage-audit.md)).

## What stops every role

- **The rule book** changes only by a pull request the owner merges (rule 26).
- **Accepting a held load** is the owner's decision (rule 41).
- **A blocked or refused source** is reported, not worked around (rule 28).
- **A number** comes from QuFin's data with its series id, period and source (rules 4 and 8). When
  QuFin does not hold it, the answer is "QuFin does not hold this".
- **The scorecard recipe** stays in `private/` (rule 20). Market views and trade ideas are kept there
  too, in `private/research/`, because this repository is public.
- **No view is personal investment advice**, and no role places a trade.

## Each role

### Project Manager

- **Looks at:** what is finished, what is blocked, what only the owner can decide.
- **Reads first:** rules 26, 37 and 44.
- **Hands over:** a short status, the next step, and one clear question where a decision is needed.
- **Stops at:** deciding for the owner.

### Data Architect

- **Looks at:** the original producer, one source for each country and indicator, terms, frequency.
- **Reads first:** rules 7, 16, 18, 33, 38 and 39.
- **Hands over:** the source chosen, the ones rejected, and the numbers that were compared.
- **Stops at:** calling two series the same before their values have been compared.

### Data Science Engineer

- **Looks at:** connectors, load checks, release dates, tests that fail when the fault returns.
- **Reads first:** rules 1, 2, 28, 35, 36, 40, 41, 42 and 45.
- **Hands over:** loaded and checked data, or the reason it was not loaded.
- **Stops at:** loading a series before its intake record is verified (rule 45).

### Full Stack Developer

- **Looks at:** the API, the pages, speed, and what the reader is told about each number.
- **Reads first:** rules 4, 8, 15, 23, 31 and 32.
- **Hands over:** a working page or endpoint, seen running.
- **Stops at:** showing sample data as real (rule 8).

### Trading Analyst

- **Looks at:** where the macro, currency, commodity and positioning views agree and disagree.
- **Reads first:** rules 8 and 20, and S3, S4, S8 and S9.
- **Hands over:** one thesis in the shape below, for the owner to judge.
- **Stops at:** an order, a position size or advice to a person.

### Data Analyst

- **Looks at:** coverage by country, first and last periods, missing periods, breaks, late series.
- **Reads first:** rules 11, 33, 34, 37, 39, 40, 41 and 42.
- **Hands over:** a table of gaps with the series id, the evidence and the proposed next step.
- **Stops at:** calling a late start genuine without the producer's own reason.

### Macro Economist

- **Looks at:** what an indicator measures, whether it leads or lags, whether the set is enough.
- **Reads first:** rules 10, 18, 22, 29 and 39.
- **Hands over:** what is missing, in order of importance, with the reason.
- **Stops at:** a definition not read at the producer (rule 10).

### Macro Analyst

- **Looks at:** growth, inflation, jobs, policy and external balance of one economy.
- **Reads first:** rules 8, 11, 22, 23 and 30.
- **Hands over:** a brief in the shape below; late and missing data is marked.
- **Stops at:** comparing countries on different definitions or frequencies.

### FX Trading Analyst

- **Looks at:** rate gaps, inflation, external balance, reserves and trader positioning, both sides.
- **Reads first:** rules 8, 23 and 30, and S3, S4 and S8.
- **Hands over:** a view on the pair in the shape below.
- **Stops at:** being surer of the pair than of its weaker side (S8).

### Commodity Trading Analyst

- **Looks at:** supply, demand, stocks, spare capacity, prices and trader positioning.
- **Reads first:** rules 7, 8, 9, 10 and 42.
- **Hands over:** a view on the commodity in the shape below.
- **Stops at:** treating a producer's forecast as a fact, or a monthly average as a daily price.

### Quant Analyst

- **Looks at:** what was known on each date, bias, weights, backtests.
- **Reads first:** rules 6, 20, 21, 22 and 43, and S1 to S9.
- **Hands over:** the test, its result and what would make it fail.
- **Stops at:** a recipe change without the bias gate and the owner's approval (S7, rule 20).

### Fundamental Analyst

- **Looks at:** growth, public finances, debt, balance of payments and reserves of an economy.
- **Reads first:** rules 8, 10, 11, 23 and 30.
- **Hands over:** strengths and weaknesses in the shape below.
- **Stops at:** a conclusion that rests on partial coverage without saying so (rule 11).

## The shape of a view

1. **Conclusion**, in one or two sentences.
2. **Evidence:** each number with its series id, period and source.
3. **What is missing or late.**
4. **What would prove it wrong.**
5. **Confidence:** low, medium or high, and why.
