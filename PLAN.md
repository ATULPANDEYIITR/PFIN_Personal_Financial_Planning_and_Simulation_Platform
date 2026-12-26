# PFIN Delivery Plan

## Definition of done

- [x] Preserve the original repository state and history.
- [x] Provide strict, bounded financial-plan validation.
- [x] Implement reproducible Monte Carlo savings projections and percentile summaries.
- [x] Provide a responsive browser workspace with accessible form controls and result states.
- [x] Keep financial calculations local to the browser.
- [x] Provide JSON CLI input/output and working sample plans.
- [x] Retain and improve the C++17 deterministic reference calculator.
- [x] Add Python, JavaScript and C++ automated tests.
- [x] Add GitHub Actions CI for all implemented runtimes.
- [x] Add goal contribution, emergency reserve, debt payoff and retirement calculators.
- [x] Add worker-based execution for long-running browser calculations.
- [x] Add install manifest, application icon and offline static-shell cache.
- [x] Add browser security policy and document local-storage/export boundaries.
- [x] Gate Pages deployment on successful default-branch CI and revalidate assets before publish.
- [x] Update README, security policy, changelog, progress record and version metadata for 1.1.2.
- [x] Confirm all GitHub Actions jobs pass for the current candidate: Python 42/42, JavaScript 31/31, C++ 2/2.
- [ ] Enable GitHub Pages in repository settings and verify a successful live deployment.
- [ ] Perform real-browser end-to-end checks for mobile layout, worker interaction, installation and offline reload.

## Prioritized milestones

1. **Safe baseline:** preserve repository history and avoid overwriting existing user changes.
2. **Simulation core:** strict input validation, deterministic random seed, bounded Monte Carlo model, inflation-adjusted reporting and CLI.
3. **User experience:** responsive local-first dashboard, chart, annual table, optional local save and JSON export.
4. **Portable tools:** Python CLI, advanced planning CLI and C++17 deterministic reference calculator.
5. **Quality and security:** Python, JavaScript and CTest coverage; CI; CSP; local-data boundaries; security guidance.
6. **Advanced planning:** goal contribution solver, emergency reserve, debt payoff comparison, return sensitivity and retirement drawdown.
7. **Application readiness:** Web Worker execution, installable web-app metadata, offline application-shell cache and CI-gated Pages workflow.
8. **Publication:** enable GitHub Pages in repository settings, merge validated code to `main`, then verify the deployment URL and real-browser behavior.

## Model and product boundaries

- Keep the runtime dependency-free: Python standard library, browser-native JavaScript and C++17.
- Treat return, volatility, inflation and fee values as user-entered assumptions; do not present simulated output as a forecast or advice.
- Add contributions at month-end. Convert annual effective return to a monthly effective rate and scale annual volatility by the square root of 12.
- Use seeded pseudo-random generators so the same inputs are reproducible within each implementation.
- Keep browser data on the device. No account, analytics, bank connection, external API or server-side data store is introduced.
- Avoid unrelated account aggregation, jurisdiction-specific tax calculations or brokerage integrations.
- Disclose simplifications in debt and retirement models and keep advanced calculations reproducible for the same inputs.
