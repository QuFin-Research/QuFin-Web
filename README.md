# QuFin-Web

Web platform for **QuFin**, an AI trading-intelligence companion for FX, metals, energy and crypto.

## Ownership

The rules (`RULEBOOK.md`), the documentation, the processes they describe and QuFin's own code are
the property of QuFin. Third-party components keep their own licences: `apps/web` was started from
an open-source dashboard template under the MIT licence (`apps/web/LICENSE`), whose copyright and
licence notice must stay with it, and data from each source is used under that source's terms
(`docs/licence-register.md`). This repository has no licence file of its own yet; before it is shared
or opened, have a lawyer settle the licence for QuFin's own code.

## Repository layout

| Path | What it is |
|---|---|
| `apps/web` | Next.js 16 web app: public landing page and the research dashboard |
| `services/api` | FastAPI backend: point-in-time macro and positioning data, scorecard, backtests, accounts |
| `apps/mobile` | *(Phase 5)* Expo React Native app sharing the same API |
| `data` | Data platform notes; connectors move here with orchestration |
| `ml` | Models and validation (Phase 3-4) |
| `infra/terraform` | AWS foundation skeleton, not applied yet |
| `docs` | ADRs, licence register, coverage universe, validation standard, release calendars, data provenance, data connections, ingestion and retrieval |

CI (`.github/workflows`) runs lint, types and tests for both apps, a gitleaks secret scan and
CodeQL on every pull request; Dependabot keeps dependencies current. Turn on the commit
checks once in each copy of the repository (rules 20, 25 and 26):

```bash
git config core.hooksPath .githooks
```

`sh scripts/check.sh` runs the lint, type and test checks side by side in about a minute. The steps
for loading a series, auditing coverage and reviewing a change are in `docs/procedures`.

The formatting and secret checks can be run by hand with `uvx pre-commit run --all-files`. The roles
used when working on QuFin are in [docs/roles.md](docs/roles.md).

## Run the web app

Requires Node.js 22 or newer.

```bash
cd apps/web
npm install
npm run dev
```

Open http://localhost:3000.

## What is in `apps/web` today

- **Landing page** (`/`): hero, features, how it works, pricing tiers (placeholder prices).
- **Overview** (`/dashboard/overview`): KPIs, today's signals ranked by conviction, macro scorecard.
- **Asset workspace** (`/dashboard/markets/[symbol]`): candlestick chart with signal markers,
  signal drivers, and the **decision panel**: plan entry/stop/target/size, **backtest that decision**
  on history, and log it.
- **Backtest lab** (`/dashboard/backtest`): follow-signals / high-conviction / buy-and-hold strategies
  with costs, equity curve, drawdown, Sharpe, hit rate.
- **Decision journal** (`/dashboard/journal`): every logged decision marked to the latest close, with
  the backtest seen at entry.

All data is **deterministic sample data** (`src/features/market/lib/mock-data.ts`). Each feature's
`api/service.ts` is the only file to change when the FastAPI endpoints exist. The journal is stored in
the browser until the decisions API and auth are in place.

## Built on

- [next-shadcn-dashboard-starter](https://github.com/Kiranism/next-shadcn-dashboard-starter) (MIT): app shell,
  shadcn/ui components, data-table, theming. Clerk, Sentry and demo pages removed with its cleanup script.
- [Tremor](https://tremor.so) patterns: KPI cards, diverging bar list, Recharts-based charts.
- [TradingView Lightweight Charts](https://github.com/tradingview/lightweight-charts) (Apache-2.0): price chart.
  The TradingView attribution logo must stay visible.
- [Next.js SaaS Starter](https://github.com/nextjs/saas-starter): reference for the landing/pricing structure;
  Stripe checkout and auth are Phase 1 work.

## Not investment advice

QuFin provides research and decision-support tools. Backtested results do not guarantee future returns.
