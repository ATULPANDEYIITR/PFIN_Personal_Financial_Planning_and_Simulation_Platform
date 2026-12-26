# PFIN — Personal Financial Planning & Simulation Platform

PFIN is a dependency-free planning workspace for exploring long-term savings goals. It combines a private browser dashboard, a reproducible Python Monte Carlo engine and a small C++17 deterministic reference calculator.

> **Important:** PFIN is an educational scenario-analysis tool. It is not a forecast, investment recommendation or financial advice. Simulated outcomes depend on simplified assumptions and may differ materially from real results.

## Features

- **Browser dashboard:** edit income, expenses, starting investments, monthly contributions, target amount and time horizon.
- **Responsive calculation workers:** Monte Carlo scenarios and retirement drawdown run in a Web Worker so long simulations do not block page interactions.
- **Installable offline app:** a web app manifest and versioned service worker cache the static application shell for repeat and offline visits after the first successful load.
- **Monte Carlo analysis:** model uncertain monthly returns and inspect 10th, median and 90th percentile outcomes.
- **Goal probability:** estimate the share of simulated paths that finish at or above the entered nominal target.
- **Inflation-aware view:** compare the median ending balance with its purchasing-power equivalent in today's money.
- **Privacy-first operation:** browser calculations require no account, API or backend. Optional saved assumptions stay in the browser's local storage.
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

- Python 3.10 or newer (standard library only).
- Node.js 20 or newer for JavaScript tests (Node's built-in test runner; no npm packages).
- CMake 3.20+ and a C++17 compiler for the C++ calculator.
- A modern browser with ES module and Web Worker support for the full dashboard.
- HTTPS (or localhost) is required for service-worker installation and offline/PWA capabilities. The app remains usable without service-worker support.

No third-party Python or JavaScript runtime dependencies are required. No `.env` values or API keys are needed.

## Quick start

### Browser dashboard

Serve the `web` directory with a local static server. Opening the HTML file directly may work in some browsers, but ES modules are best served over HTTP:

```bash
python -m http.server 8080 --directory web
```

Open `http://localhost:8080` in your browser. Edit the assumptions and select **Run simulation**. Use **Save on this device** to store a plan in that browser, or **Export report** to download the latest result as JSON.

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

- The application does not connect to banks, brokerages or third-party APIs and does not send financial inputs to a server.
- The service worker uses same-origin requests only to cache the static app shell. It does not cache plan inputs or exported reports.
- The optional browser save feature uses `localStorage` on the current device. Do not save sensitive information on a shared browser profile.
- The CLI reads the selected JSON file and writes output only to the path requested.
- No credentials, personal bank details or production integrations are included.
- `.env.example` documents that no environment variables are required. Real secrets must never be committed.
- See [`SECURITY.md`](SECURITY.md) for vulnerability reporting and handling guidance.

## Deployment

The browser application is static and can be hosted by any HTTPS static-file host. Publish the contents of `web/` as the site root. The application uses relative asset paths and can be hosted at a project subpath (for example, a GitHub Pages project site).

### GitHub Pages

1. In repository **Settings → Pages**, set **Build and deployment → Source** to **GitHub Actions**. This one-time setting is required because the repository currently has GitHub Pages disabled.
2. Merge the validated application changes into `main`.
3. The `CI` workflow runs Python, browser and C++ checks. After the complete workflow succeeds on `main`, `.github/workflows/pages.yml` automatically publishes the `web/` directory.
4. A maintainer can also run **Deploy PFIN to GitHub Pages** manually from the Actions tab. The workflow rechecks the browser tests and static app metadata before publishing.
5. GitHub Actions exposes the published URL in the `github-pages` deployment environment.

The connected GitHub interface can push source changes and inspect Actions, but it cannot enable the repository Pages setting. A live deployment is therefore not claimed until the one-time Pages setting is enabled and the deployment workflow succeeds.

### Local HTTPS-equivalent preview

For development, localhost is treated as a secure context by modern browsers:

```bash
python -m http.server 8080 --directory web
```

Open `http://localhost:8080`. The service worker caches the application shell after its first successful installation. Browser privacy settings or private-browsing modes may restrict persistence and offline storage.

## Troubleshooting

- **`ModuleNotFoundError: pfin`:** run the CLI from the repository root, or use `python main.py`.
- **Browser page loads without styling or calculations:** serve the `web/` directory over HTTP rather than opening the file using an unsupported `file://` module context.
- **Invalid plan error:** check the field bounds in the configuration table. Rates are decimal values in JSON (for example, `0.07` means 7%).
- **Projection takes time:** calculations run in a Web Worker where supported, keeping the interface interactive. Reduce `simulations` or `years` for a faster result; the engine intentionally exposes compute cost rather than hiding it.
- **Offline mode is unavailable:** open the app over HTTPS or localhost, allow service workers for the site, and reload once after the initial cache installation.
- **C++ executable is missing:** complete the CMake build and check the generator-specific output directory (`build/` or `build/Release/`).

## License

No license has been added or changed. All rights remain as they were in the repository's original state.
