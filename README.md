# PFIN — Personal Financial Planning & Simulation Platform

PFIN is a personal financial planning and case-management application. Its financial planning dashboard and calculation engines remain browser-local, Python-based and reproducible. An optional same-origin FastAPI service adds named-user access, role-based permissions and PostgreSQL-backed investigation case records with audit history.

> **Important:** PFIN is an educational scenario-analysis tool. It is not a forecast, investment recommendation or financial advice. Simulated outcomes depend on simplified assumptions and may differ materially from real results.

## Features

- **Browser dashboard:** edit income, expenses, starting investments, monthly contributions, target amount and time horizon.
- **Responsive calculation workers:** Monte Carlo scenarios and retirement drawdown run in a Web Worker so long simulations do not block page interactions.
- **Installable application shell:** a web app manifest and versioned service worker cache static assets. Authentication and case records require the live API and are not available offline.
- **Monte Carlo analysis:** model uncertain monthly returns and inspect 10th, median and 90th percentile outcomes.
- **Goal probability:** estimate the share of simulated paths that finish at or above the entered nominal target.
- **Inflation-aware view:** compare the median ending balance with its purchasing-power equivalent in today's money.
- **Private financial calculations:** projections continue to run in the browser and optional assumptions remain in browser local storage.
- **Named-user authentication:** administrator-provisioned accounts, Argon2 password hashes, revocable server-side sessions, CSRF checks and forced first-use password changes.
- **Role-based permissions:** administrators manage users and all cases; investigators manage cases they create or are assigned; viewers have read-only access.
- **PostgreSQL case register:** searchable and paginated investigation cases with owner/assignee scoping, status and priority, change history and health checks.
- **Portable Python CLI:** run savings simulations from JSON and write machine-readable reports.
- **Goal contribution benchmark:** solve for a level month-end contribution under user-specified growth and fee assumptions.
- **Emergency reserve runway:** calculate a target reserve, current expense coverage and contribution months to target.
- **Debt payoff comparison:** compare avalanche and snowball strategies using the same monthly payment budget; minimums are paid before priority payments.
- **Retirement drawdown stress test:** estimate portfolio survival and depletion timing under simulated monthly returns and inflation-stepped withdrawals.
- **Return sensitivity lab:** compare conservative, base and higher-return cases using the same seed and other assumptions.
- **C++17 reference calculator:** evaluate a deterministic contribution-and-growth scenario.
- **Automated quality checks:** Python unit/CLI tests, JavaScript tests and CMake/CTest checks run in GitHub Actions.

## Project structure

```text
.
├── .github/
│   ├── dependabot.yml
│   └── workflows/
│       ├── ci.yml
│       └── pages.yml
├── examples/
│   ├── advanced_plan.json
│   └── sample_plan.json
├── pfin/
│   ├── __init__.py
│   ├── __main__.py
│   ├── cli.py
│   ├── models.py
│   ├── planning.py
│   ├── planning_cli.py
│   └── simulator.py
├── tests/
│   ├── test_planning.py
│   ├── test_planning_cli.py
│   └── test_simulation.py
├── web/
│   ├── app.js
│   ├── icons/
│   │   └── pfin-icon.svg
│   ├── index.html
│   ├── manifest.webmanifest
│   ├── planning.js
│   ├── planning.test.js
│   ├── pwa.test.js
│   ├── service-worker.js
│   ├── simulation.js
│   ├── simulation.test.js
│   ├── simulation.worker.js
│   ├── styles.css
│   ├── worker-runtime.js
│   └── worker-runtime.test.js
├── .env.example
├── CHANGELOG.md
├── CMakeLists.txt
├── main.cpp
├── main.py
├── PLAN.md
├── PROGRESS.md
├── SECURITY.md
└── package.json
```

## Requirements

- Python 3.10 or newer for the financial CLI (standard library only); Python 3.12 is used by the authenticated server container.
- Node.js 20 or newer for JavaScript tests (Node's built-in test runner; no npm packages).
- CMake 3.20+ and a C++17 compiler for the C++ calculator.
- A modern browser with ES module and Web Worker support for the full dashboard.
- HTTPS (or localhost) is required for service-worker installation and PWA capabilities. Case data and identity sessions require a live API/database connection; only static shell resources are cached.

No third-party Python or JavaScript runtime dependencies are required. No `.env` values or API keys are needed.

## Quick start

### Full authenticated application

Create a local environment file and set a strong PostgreSQL password:

```bash
cp .env.example .env
openssl rand -hex 32
```

Paste the generated value into `POSTGRES_PASSWORD` in `.env`. The supplied local configuration binds the API to `127.0.0.1:8000` and disables the Secure cookie flag only for localhost HTTP.

Start PostgreSQL and the API. The API container applies the Alembic migration before starting FastAPI:

```bash
docker compose up --build -d
docker compose ps
docker compose logs -f api
```

Create the first administrator interactively. Bootstrap refuses to create an account if any user already exists:

```bash
docker compose exec api python -m pfin_server.bootstrap --email admin@example.com --name "PFIN Administrator"
```

Open `http://localhost:8000`, sign in with the administrator account and provision named investigators or viewers from **Investigation cases → Named users and roles**. New accounts must change their temporary password at first sign-in.

For a production deployment, terminate HTTPS at a trusted reverse proxy, set `PFIN_COOKIE_SECURE=true`, expose the API only through that proxy, restrict PostgreSQL to the private container network and configure database backups.

### Python simulation

Run the included example from the repository root:

```bash
python -m pfin --plan examples/sample_plan.json
```

Write a JSON report:

```bash
python -m pfin --plan examples/sample_plan.json --format json --output report.json
```

The `main.py` file remains as a compatible entry point:

```bash
python main.py --plan examples/sample_plan.json
```

### Advanced planning calculators

Run the goal, emergency-reserve, debt payoff and retirement tools from one JSON file:

```bash
python -m pfin.planning_cli --input examples/advanced_plan.json
```

Write the combined advanced report to a file:

```bash
python -m pfin.planning_cli --input examples/advanced_plan.json --output advanced-report.json
```

The advanced plan accepts optional `goal`, `emergency_fund`, `debts` and `retirement` objects. See [`examples/advanced_plan.json`](examples/advanced_plan.json) for a complete example. Each calculator can also be used directly from Python:

```python
from pfin import (
    calculate_emergency_fund,
    compare_debt_payoff,
    required_monthly_contribution,
    simulate_retirement_drawdown,
)
```

### C++17 deterministic calculator

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release
./build/pfin-cpp --initial 25000 --monthly 500 --annual-return 0.06 --years 10 --inflation 0.03
```

On Windows, run `build\Release\pfin-cpp.exe` when using a multi-configuration generator. See `pfin-cpp --help` for all options.

## Identity and investigation case management

The authenticated service is a same-origin FastAPI application mounted alongside the browser workspace. Its OpenAPI reference is available at `/api/docs` after the service starts.

| Role | Case access | Case changes | User administration |
|---|---|---|---|
| Administrator | All cases | Create, update and reassign all cases | Create users, update roles/activation and reset passwords |
| Investigator | Cases created by or assigned to that user | Create and update authorized cases; new cases are assigned to the creator | None |
| Viewer | All cases | Read only | None |

All write operations require the session-bound CSRF token. Session tokens are opaque, random, stored only as SHA-256 digests in PostgreSQL and delivered in an HttpOnly SameSite=Strict cookie. Passwords are hashed with Argon2. Accounts are provisioned by an administrator; no public registration endpoint exists. Temporary passwords must be changed before accessing cases.

The initial Alembic migration creates `users`, `user_sessions`, `investigation_cases` and `audit_events`. Case list endpoints support query, status, priority, assignment, page/page-size and a fixed sort-field allowlist. Each case change records the actor, action, timestamp and changed-field names. The audit record intentionally does not duplicate case descriptions or other free-text contents.

### API endpoints

- `POST /api/v1/auth/login`, `GET /api/v1/auth/me`, `POST /api/v1/auth/logout`, `POST /api/v1/auth/password`
- `GET /api/v1/users`, `POST /api/v1/users`, `PATCH /api/v1/users/{user_id}`, `POST /api/v1/users/{user_id}/reset-password`
- `GET /api/v1/cases`, `POST /api/v1/cases`, `GET /api/v1/cases/{case_id}`, `PATCH /api/v1/cases/{case_id}`, `GET /api/v1/cases/{case_id}/events`
- `GET /health/live` and `GET /health/ready`

### Migrations and server tests

```bash
alembic upgrade head
python -m unittest tests.test_server_api -v
python -m unittest discover -s tests -v
```

A PostgreSQL integration test runs automatically when `PFIN_DATABASE_URL` is configured. See [Identity and case management operations](docs/IDENTITY_AND_CASES.md) for the schema, role rules, deployment and backup guidance.

## Configuration

The Python CLI reads a JSON object. See [`examples/sample_plan.json`](examples/sample_plan.json) for a complete example.

| Field | Meaning | Validation |
|---|---|---|
| `monthly_income` | Monthly take-home income | 0 to 1e15 |
| `monthly_expenses` | Monthly living expenses | 0 to 1e15 |
| `initial_balance` | Current invested balance | 0 to 1e15 |
| `monthly_contribution` | Contribution added at each month-end | 0 to 1e15 |
| `target_amount` | Nominal target at the end of the horizon | 0 to 1e15 |
| `years` | Simulation horizon | Integer, 1 to 60 |
| `annual_return` | Expected annual effective return | Greater than -95%, at most 100% |
| `annual_volatility` | Annual return standard deviation assumption | 0% to 100% |
| `annual_inflation` | Annual inflation assumption | 0% to 50% |
| `annual_fee` | Annual fee assumption | 0% to 10% |
| `simulations` | Number of Monte Carlo paths | Integer, 100 to 50,000 |
| `seed` | Random seed for reproducibility | Integer, 0 to 4,294,967,295 |

All monetary amounts must use the same currency. The browser currently labels amounts as INR; the Python and C++ engines are currency-agnostic.

## Model and interpretation

- The annual effective return is converted to an equivalent monthly effective rate.
- Annual volatility is scaled by `sqrt(12)` to obtain a monthly standard-deviation assumption.
- Monthly returns are sampled from a normal distribution and floored at -95% per month to avoid invalid negative balances.
- Fees are applied monthly using an equivalent monthly fee factor.
- Contributions are added at month-end.
- Annual output reports the 10th, median and 90th percentile balance across paths.
- Goal probability is the proportion of final simulated paths at or above the nominal target amount.
- The inflation-adjusted median divides the nominal median by `(1 + annual_inflation) ** years`.
- The cash-flow surplus rate is `(monthly_income - monthly_expenses) / monthly_income`; a zero income input displays as unavailable.

A normal-return model is a simplification. It does not capture fat tails, volatility clustering, changing interest rates, taxes, contribution changes, sequence-of-returns behavior in full detail, asset allocation, liquidity needs or individual constraints. The goal probability is conditional on the assumptions, not an objective likelihood of achieving a real-world outcome.

The Python CLI and browser app use different seeded pseudo-random number generators; same-input results are reproducible within each implementation but are not expected to match each other path-for-path.

### Advanced calculator assumptions

- **Goal contribution:** uses a level month-end contribution, an annual effective return converted to a monthly factor and an annual fee factor. It excludes return volatility and is a deterministic benchmark only.
- **Emergency reserve:** multiplies essential monthly expenses by the chosen coverage months. The time-to-target estimate assumes a constant monthly allocation and no reserve withdrawals or interest.
- **Debt payoff:** accrues monthly interest, pays each active debt's minimum first, then applies the remaining fixed monthly budget by the selected priority. Avalanche sorts by highest APR; snowball sorts by lowest current balance. The modeled minimum must exceed first-month interest to avoid negative amortization. Actual lender fees, changing rates and contractual minimum rules are not modeled.
- **Retirement drawdown:** applies a sampled monthly return and fee factor before taking the month-end withdrawal. The first-year withdrawal grows once each year by the entered inflation assumption. A path is depleted when it cannot fund a full scheduled withdrawal. Survival means all withdrawals across the selected horizon were fully funded in that path.
- **Scenario lab:** changes only annual return by -2 or +2 percentage points (bounded to the supported rate range); volatility, fees, contributions and random seed remain unchanged.

## Testing

Run all available local checks:

```bash
python -m unittest discover -s tests -v
npm test
cmake -S . -B build
cmake --build build --config Release
ctest --test-dir build --output-on-failure
```

GitHub Actions runs these checks on pushes to `main`, pull requests targeting `main`, and manual workflow dispatches.

## Architecture

- `pfin/models.py` validates the user-provided financial plan and rejects unknown fields, booleans-as-numbers, non-finite values and out-of-range assumptions.
- `pfin/simulator.py` runs seeded monthly Monte Carlo paths and builds annual percentile summaries.
- `pfin/planning.py` provides the goal contribution, emergency reserve, debt repayment and retirement drawdown calculators.
- `pfin/cli.py` runs the savings simulator; `pfin/planning_cli.py` exposes the advanced planning calculators through JSON.
- `web/` is a static browser application with no framework or build step. Calculation logic is isolated in `web/simulation.js` and `web/planning.js` for direct tests.
- `main.cpp` is an independently usable C++17 deterministic calculator, not a binding to the Python engine.

## Privacy and security

- The financial-planning calculators do not connect to banks, brokerages or third-party APIs and do not send financial inputs to the server.
- Signed-in case records are sent to the same-origin API and persisted in PostgreSQL.
- The service worker caches static assets only. It does not cache API responses, login results, session credentials or case records.
- The optional browser save feature uses `localStorage` on the current device. Do not save sensitive information on a shared browser profile.
- The CLI reads the selected JSON file and writes output only to the path requested.
- No bank connection or brokerage integration is included. Named accounts and case records are stored in PostgreSQL when the server mode is enabled.
- `.env.example` documents the PostgreSQL password, cookie security and session-lifetime settings. Real secrets must never be committed.
- See [`SECURITY.md`](SECURITY.md) for vulnerability reporting and handling guidance.

## Deployment

The full 1.2.0 application requires the FastAPI service and PostgreSQL database to be reachable from the same origin as the browser workspace. Use the Docker Compose deployment in **Quick start** for a complete local installation.

For production, run the API and database on private infrastructure behind a trusted HTTPS reverse proxy. Set `PFIN_COOKIE_SECURE=true`, use a deployment secret manager, add gateway-level rate limiting, restrict database access and configure encrypted backups. The included Compose file binds the API to localhost and does not publish the PostgreSQL port.

### GitHub Pages

GitHub Pages is a static-file host and cannot run the FastAPI API or PostgreSQL database. Publishing only `web/` produces a static shell; the login gate and case-management functions will not work without a separately deployed same-origin API. The manual Pages workflow is retained only for static-shell previews and is **not** a complete PFIN 1.2.0 deployment.

### Static asset preview

A static server can still be used to inspect styling and client assets, but authentication and data endpoints will not be available:

```bash
python -m http.server 8080 --directory web
```

Open `http://localhost:8080`. The page will report that its API is unavailable until served by the authenticated application service.

## Troubleshooting

- **`ModuleNotFoundError: pfin`:** run the CLI from the repository root, or use `python main.py`.
- **Sign-in does not load:** run `docker compose ps`, inspect `docker compose logs api db`, and confirm the database readiness endpoint returns HTTP 200. The static file server alone does not provide the authenticated API.
- **Invalid plan error:** check the field bounds in the configuration table. Rates are decimal values in JSON (for example, `0.07` means 7%).
- **Projection takes time:** calculations run in a Web Worker where supported, keeping the interface interactive. Reduce `simulations` or `years` for a faster result; the engine intentionally exposes compute cost rather than hiding it.
- **Signed-in case data is unavailable offline:** the service worker caches only the static shell. Authentication and case records require the live API and PostgreSQL service.
- **C++ executable is missing:** complete the CMake build and check the generator-specific output directory (`build/` or `build/Release/`).

## License

No license has been added or changed. All rights remain as they were in the repository's original state.
