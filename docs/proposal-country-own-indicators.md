# Proposal: a country's own indicators

Status: step 1 approved by the owner and loaded on 28 Dec 2026.
The rest is a DRAFT and is not built. Sections 1 and 2 describe the position before that load.

## 1. The problem

QuFin asks one question of every country: "do you publish this indicator from our list?" The list
grew from US series. It never asks: "what does this country publish that tells us how it is doing?"

Information is lost in two ways.

| Loss | How it happens | Seen today |
|---|---|---|
| A visible gap | A shared indicator has no match, and the country's nearest measure is turned away | Canada's primary household income |
| An invisible gap | An indicator only one country holds is shown grey, "not applicable", for all the others | Canada's jobless claims |

The second is larger. `coverage_matrix.py` says a country-specific indicator "cannot exist for the
others". That is an assumption, and Canada disproves it: Statistics Canada publishes employment
insurance claims every month.

Canada shows how misleading this is. It has 71 shared indicators and one gap, so it looks almost
complete, yet QuFin does not hold its total monthly GDP.

## 2. The size of the loss

**Across all countries**

- 49 indicators are country-specific. The US holds 41, Australia 4, Canada 3 and the euro area 1. The
  other 83 economies hold none.
- 20 of the 41 US ones are tagged leading.
- 4,214 cells are grey for this reason. This is not a count of missing data: many are truly US-only,
  and some can be calculated from yields already held. Nobody has checked which.
- Of 3,672 gaps in shared indicators, 2 name a national measure that stands in.

**Primary against disposable income, Canada, 1990 Q1 to 2026 Q3**

Both are nominal, changed on a year earlier and adjusted by consumer prices (`IMF_CPI_CAN`). Primary
income is before government transfers; disposable income (`STATCAN_HOUSEHOLD_INCOME`) is after
transfers and tax.

| Test | Primary (not held) | Disposable (held) |
|---|---|---|
| 2009 Q2 | -1.0% | +1.8% |
| 2020 Q2 | -5.5% | +13.9% |
| Correlation with real GDP growth, without 2020 Q1 to 2022 Q2 | 0.59 | 0.23 |

In 14 of 147 quarters primary income fell while disposable income rose, including four in 2009 and
three in 2020. In a recession, transfers hide the fall in earned income, so the held series pointed
the wrong way when it mattered most.

**What this does not prove.** The figures are today's revised ones, not those known at the time, and
yearly changes overlap. They show that the two series differ. They do not show that either predicts
anything. In this test primary income moved with GDP and did not lead it.

## 3. What the rules already say

- **Rule 39** says a country's series is collected "whether or not it matches another country's". A
  different measure is a WEAK_PROXY, kept under a country-own indicator.
- **Rule 10** says a nominal series is stored, not rejected, and adjusted for inflation when scored.

So "not adjusted for inflation" is not a reason to leave primary income out. That decision (27 Dec
2026) should be reopened. What is missing is not permission but a step that searches, a test that
admits, and a place to show the result.

## 4. The mechanism

### 4.1 Track signals as well as indicators

A **signal** is an economic question, with no country's format in it. A shared indicator is one way
to answer it, and a national measure is another.

| Signal | US answer | Canada's own answer |
|---|---|---|
| Is earned income growing? | Real income excluding transfers | Primary household income |
| Are layoffs rising? | Initial jobless claims | Employment insurance claims |
| Is output turning this month? | Weekly Economic Index | Monthly GDP, all industries |
| Is labour supply growing? | Not on the list | Population and participation rate |

About 30 signals should be enough, each with one sentence on how it works and a role: leading,
coincident or lagging. They would live in a new file, `app/data/signals.py`.

### 4.2 Show two results, never one

| Result | Question | Used for |
|---|---|---|
| Match coverage (exists) | Does the country hold the shared indicator? | Comparing countries |
| Signal coverage (new) | Can QuFin see this part of the economy at all? | Judging one country |

A national measure fills the signal and **never** closes the shared gap, so the comparison stays
honest. The cell reads "Gap, own measure held". Grey is split in two: "checked, does not exist" with
a date and source, and "not checked yet".

### 4.3 Search from the country's side

For each country, read what its own statistics office and central bank treat as headline: the release
calendar, the main-indicators page and the data behind the monetary policy report. List each headline
series against the signals. Add signals the US list lacks, such as terms of trade, remittances or
rainfall, where the economy depends on them.

### 4.4 Admit by test, not by resemblance

| Test | Passes when |
|---|---|
| Official and live | The producer publishes it on a schedule, and its terms allow use (rules 1 to 3, 7, 28) |
| Meaning | The definition, unit and adjustment are read at the producer (rule 10) |
| Mechanism | One sentence says why it moves with, before or after the economy |
| New information | It is not calculable from held series (rule 16) and differs from the nearest one when it matters |
| Usable history | It covers at least one downturn, or is marked "short" |

"Does it match the US?" is not on the list. It only decides the label: DIRECT, CLOSE_PROXY or
WEAK_PROXY.

A lead or lag role is a claim until tested. It should be recorded as "expected" and changed to
"tested" only on data as first published.

### 4.5 Load and use

1. Load through the normal gate: intake record, declaration, breaks (rules 41, 42, 45).
2. Give it a country-own name, for example `ca_primary_household_income`.
3. Judge it against that country's own history only. It is never drawn or scored against another.
4. Count one signal once. If a shared and a national series answer the same signal, they share one
   vote, so a country gains no weight by publishing more.
5. Keep it out of any score until the bias gate passes and the owner approves (S7, rule 20).

## 5. Canada as the pilot

All are read at Statistics Canada. Series 1 to 6 are now live in QuFin; 7 and 8 are not held.
Claims carry a warning: their jump of January 2007 is unexplained (the owner's exception). "Expected" roles are judgements.

| Order | Series | Table, vector | From | Latest | Expected role | Why |
|---|---|---|---|---|---|---|
| 1 | Real GDP, all industries, monthly | 36-10-0434, v65201210 | 1997 | Oct 2026 | Coincident | Dates a turn inside the quarter. QuFin already reads industrial production from this table |
| 2 | Population 15 and over | 14-10-0287, v2062809 | 1976 | Nov 2026 | Leading | Separates weak hiring from fewer workers. Same table as employment |
| 3 | Participation rate | 14-10-0287, v2062816 | 1976 | Nov 2026 | Coincident | As above |
| 4 | Primary household income | 36-10-0112, v62305963 | 1961 | Q3 2026 | Coincident | Section 2. Same table as disposable income |
| 5 | Employment insurance claims | 14-10-0005, v1992295 | 1997 | Oct 2026 | Leading | Most closely related to the change in unemployment three months later (0.65, against 0.51 in the same month) |
| 6 | Total hours worked | 14-10-0289, v4391505 | 1976 | Nov 2026 | Coincident | Firms can cut hours before jobs |
| 7 | CPI-median and CPI-trim | 18-10-0256, v108785714 and v108785715 | 1990 | Nov 2026 | Lagging | The Bank of Canada's own core measures |
| 8 | Inventory-to-sales ratio, manufacturing | 16-10-0047, v803313 | 1992 | Oct 2026 | Leading | Stocks build up when demand weakens |

"From" is the first value read, except for population, participation and hours, where it is the start
of the table. The intake record confirms each one. The claims comparison leaves out January 2020 to June 2022.

**Turned away or on hold, which shows the test works both ways**

| Series | Result | Reason |
|---|---|---|
| Business openings (33-10-0270) | Not now | Experimental, from 2015, and no relation to GDP growth found |
| Unfilled factory orders (16-10-0047) | Not now | Only a weak relation found (0.28 with GDP growth) |
| Employment rate | Not stored | It is employment divided by population (rule 16) |
| Business Outlook Survey, Bank of Canada | On hold | An earlier check found no single history: each survey is a new series |
| Existing home sales | On hold | The real estate association's terms must be read first |

## 6. Steps

| Step | Work | Needs |
|---|---|---|
| 1 | Load Canada's series 1 to 6 as country-own indicators | Done |
| 2 | Signal list, second coverage figure, grey split in two | A change to rule 39 (rule 26) |
| 3 | Search the next countries from their own side: UK, Japan, Germany, China, India | Step 2 |
| 4 | Test lead and lag on data as first published | Enough stored vintages |

Step 1 needed no rule change.

**Suggested text for rule 39.** "A shared indicator that a country lacks is not the end of the search.
Its own official measures are assessed by signal, and one that passes the admission test is collected
under a country-own indicator. The shared pair stays a GAP and names the measure held. A cell is NOT
APPLICABLE only with a recorded check that the country does not publish the idea."

## 7. Risks

- **Too many series.** The new-information test and one vote per signal limit this.
- **False comfort.** Signal coverage could be read as comparability, so the two figures are never added.
- **Different inflation adjustment.** QuFin holds Canada's consumer prices as a yearly rate, not an
  index, so rule 10's adjustment works on yearly changes only until an index is held.
