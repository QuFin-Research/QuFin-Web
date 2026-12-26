# Public finance: sources to fill the gaps

Checked 26 December 2026. Nothing here is loaded yet. 87 economies are covered.

| Indicator | Held now | After step 1 (Eurostat) | After step 2 (IMF outlook) |
|---|---|---|---|
| Budget balance | 4 | 35 | 81 |
| Government debt, % of GDP | 2 | 31 | 81 |
| Interest paid by government | 3 | 34 | 34, and about 9 more in step 3 |

Left without either: Faroe Islands, Isle of Man, Kosovo, Monaco, North Korea and Venezuela. Venezuela
has a balance as % of GDP to 2017 only; Serbia has the amount but not the % of GDP.

## Step 1: Eurostat, quarterly

- **Series:** `gov_10q_ggnfa` (balance `B9`, interest `D41PAY`) and `gov_10q_ggdebt` (gross debt),
  general government, latest 2026 Q2.
- **Economies:** the 27 EU members and the euro area for all three; Norway for all three; Iceland and
  Switzerland for balance and interest only.
- **Start:** balance and interest 1995 to 2002, debt 1995 to 2000, by economy. The annual tables
  (`gov_10dd_edpt1`) begin in 1995, so quarterly data before that are not published here.
- **Holes:** Denmark's quarterly balance has no 2024 and 2025. Debt of Bulgaria and Slovenia has only
  the fourth quarter before 2000.
- **Check:** each year's fourth-quarter debt is within 0.8 points of the annual figure everywhere.
- **Terms:** as in the licence register: reuse allowed with the source named. robots.txt, read
  26 December 2026, does not bar the data service.

## Step 2: IMF World Economic Outlook, annual, other economies

- **Series:** `GGXCNL` and `GGXCNL_NGDP` (balance), `GGXWDG` and `GGXWDG_NGDP` (gross debt). Edition of
  13 October 2026.
- **Forecasts must be cut.** The file runs to 2031. The IMF names the last actual year of each
  series (`LATEST_ACTUAL_ANNUAL_DATA`), given only in the XML reply. Of the 81 economies with a
  balance as % of GDP, it is 2025 for 67. Serbia's has no mark, so it is not used.
- **Only where Eurostat has nothing.** On the annual figures the two agree for many EU members and
  differ for others: up to 10.9 points (balance, Lithuania 1997) and 15.6 (debt, Malta 1998). They are
  not one series and are not joined.
- **Definitions differ by economy.** Some cover central government only (Kenya); China includes part of
  local financing vehicles' debt; India's year runs April to March. Each note is stored with its series.
- **Starts:** 1990 or before for about half; later for the others, for example Korea 2012, Brazil's
  debt 2000. Each needs its reason checked before loading (rule 41).
- **Terms:** all rights reserved; the owner's request of 1 December 2026 has no recorded reply. Red
  "License" tag. The API answers no robots.txt (gateway error); it is already a QuFin source.

## Step 3: interest and quarterly balance outside Europe

- IMF quarterly government finance (`QGFS`): general government for the United Kingdom, Brazil, Turkey,
  Colombia, Indonesia and Uzbekistan; central government only for Mexico, Chile and Israel.
- National producers come first where they publish it (rule 38). Not yet checked: the ONS for the
  United Kingdom, the finance ministries of Japan, Korea, Brazil and Mexico.

## Not the same as what is held

- **BIS credit to government** is at market value. It is on average above Eurostat's debt ratio for 17
  of 18 economies, and up to 73 points away (Greece). Both stay, under separate names.
- **United Kingdom and Japan:** the IMF ratio is about 102 (2025) and 214 (2024); the BIS market value is
  87.5 and 172.2 (2026 Q2). Years and valuation differ.
- **Australia:** the held series cover the Commonwealth only, and net debt; the IMF covers all levels.
- **Average interest rate on debt:** no source publishes it alike for many countries. It stays US-only.

## Decision for the owner

A balance in national currency cannot be compared between economies. A new indicator, "Government
Budget Balance (% of GDP)", is proposed beside the existing amount. Both sources publish it.
