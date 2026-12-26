# Public finance: sources to fill the gaps

Checked 27 December 2026. Steps 1 (151 series) and 2 (185 series) are loaded; step 3 is not. 87 economies are
covered.

| Indicator | Held before | After step 1 (Eurostat) | After step 2 (IMF outlook) |
|---|---|---|---|
| Budget balance | 4 | 35 | 80 |
| Government debt, % of GDP | 2 | 31 | 78 |
| Interest paid by government | 3 | 34 | 34, and about 9 more in step 3 |

Left without either: Faroe Islands, Isle of Man, Kosovo, Monaco, North Korea and Venezuela. Venezuela
has a balance as % of GDP to 2017 only; Serbia has the amount but not the % of GDP.

## Step 1: Eurostat, quarterly (loaded 26 December 2026)

- **Series:** `gov_10q_ggnfa` (balance `B9`, interest `D41PAY`) and `gov_10q_ggdebt` (gross debt),
  general government, latest 2026 Q2.
- **Economies:** the 27 EU members and the euro area for all three; Norway for all three; Iceland and
  Switzerland for balance and interest only.
- **Start:** balance and interest 1995 to 2002, debt 1995 to 2000, by economy. The annual tables
  (`gov_10dd_edpt1`) begin in 1995, so quarterly data before that are not published here. The EU
  programme (Regulation 549/2013, list of tables) asks for sector accounts from 1999 Q1 and debt from
  2000 Q1.
- **Norway's debt** starts in 1995 Q4: Statistics Norway's table 11559 equals Eurostat's to 2011 and
  stays within 0.22% after, so its older quarters are joined. Its balance and interest are worked out
  another way (interest about 10% higher in 2002) and are not.
- **Holes:** Denmark's quarterly balance has no 2024 and 2025: Eurostat withholds it because Denmark
  sent no update to match its corrected annual surplus. Debt of Bulgaria and Slovenia has only
  the fourth quarter before 2000.
- **Check:** each year's fourth-quarter debt is within 0.8 points of the annual figure everywhere.
- **Terms:** as in the licence register: reuse allowed with the source named. robots.txt, read
  26 December 2026, does not bar the data service.

## Step 2: IMF World Economic Outlook, annual, other economies (loaded 27 December 2026)

- **Series:** 185 for 50 economies: `GGXCNL` and `GGXCNL_NGDP` (balance), `GGXWDG` and `GGXWDG_NGDP`
  (gross debt). Edition of 13 October 2026.
- **Forecasts are cut.** The file runs to 2031. The IMF names the last actual year of each series
  (`LATEST_ACTUAL_ANNUAL_DATA`, only in the XML reply) and nothing after it is stored. A series
  without that mark is refused: Serbia's balance as % of GDP.
- **Fiscal years** such as FY2024/25 are filed under the year they start in, except Egypt's, filed
  under the year they end in.
- **Not loaded, a jump without a documented cause:** the debt of Iceland (1999), Qatar (1993) and
  Azerbaijan (1999), and Azerbaijan's balance (22% of GDP in 2001; the EBRD reported 1.5%). Eight series.
- **Older years joined** to debt as % of GDP from the IMF's Global Debt Database, where the first five
  shared years agree within 0.2 points: Korea, South Africa, the UAE, Congo and Saudi Arabia from 1990,
  Brunei from 2001. For other late starts the older tables differ or count something else.
- **Late starts:** 117 series. The IMF gives a reason only for the United States; the others are
  marked open in their records.
- **False zeros:** Brunei's and Congo's debt amounts are 0 before the first figure, where the IMF's
  own ratio is blank. They are left out.
- **Only where Eurostat has nothing.** On the annual figures the two agree for many EU members and
  differ for others: up to 10.9 points (balance, Lithuania 1997) and 15.6 (debt, Malta 1998). They are
  not one series and are not joined.
- **Definitions differ by economy.** Each series says what the IMF counts there: 14 economies are
  central government only; China includes part of local financing vehicles' debt from 2010.
- **Check:** all 5,638 stored values equal the IMF's.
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

## Decision of the owner, 26 December 2026

A balance in national currency cannot be compared between economies. A new indicator, "Government
Budget Balance (% of GDP)", stands beside the existing amount. Both sources publish it.
