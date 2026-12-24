# PFIN Delivery Plan

## Definition of done

- [x] Preserve the original repository state before implementation.
- [x] Provide a validated financial-plan model with bounded, explicit assumptions.
- [x] Implement reproducible Monte Carlo savings projections and percentile summaries.
- [x] Provide a dependency-free browser workspace for editing assumptions and reviewing results.
- [x] Keep browser calculations local; make local persistence explicit and optional.
- [x] Provide JSON CLI input/output and a working sample plan.
- [x] Retain and improve the C++17 deterministic reference calculator.
- [x] Add unit and CLI tests for Python, JavaScript and C++.
- [x] Add continuous integration for all implemented runtimes.
- [x] Add a manual GitHub Pages deployment workflow for the static browser application.
- [x] Add repository security guidance and automated dependency-update configuration.
- [x] Document setup, architecture, assumptions, privacy, deployment and limitations.
- [x] Add deterministic goal contribution planning and cash-reserve runway tools.
- [x] Add debt avalanche/snowball payoff comparison with minimum-payment validation.
- [x] Add retirement withdrawal survival and sequence-risk simulation.
- [x] Expose the advanced calculators through a JSON CLI and browser dashboard.
- [x] Add Python and JavaScript tests for advanced calculators and edge cases.
- [ ] Confirm all GitHub Actions jobs pass on the final advanced feature commit (run `51502896626`: C++17/CTest passed; Python and browser jobs were queued at the latest inspection).
- [ ] Perform a fresh remote clone and browser-based end-to-end verification (runtime network/browser access is unavailable in this execution environment).
- [ ] Create a release tag (the connected GitHub interface exposes branch-ref writes but not tag creation; an exact backup branch was created instead).

## Prioritized milestones

1. **M1 — Safe baseline:** capture every tracked starter file and preserve the initial commit.
2. **M2 — Simulation core:** strict input validation, deterministic random seed, bounded Monte Carlo model, inflation-adjusted reporting and CLI.
3. **M3 — User experience:** responsive, accessible browser workspace with local-only calculations, chart, annual table and export.
4. **M4 — Portability and quality:** C++17 deterministic reference calculator, tests and CI.
5. **M5 — Operations and documentation:** setup, usage, limitations, security/privacy guidance, changelog and progress record.
6. **M6 — Advanced planning suite:** deterministic goal contribution solver, emergency reserve runway, debt payoff strategies, return sensitivity and retirement drawdown stress testing.

## Key design decisions

- Keep the product dependency-free: Python standard library, browser-native JavaScript and C++17.
- Treat every return, volatility, inflation and fee value as a user-entered assumption; do not present simulated output as a forecast or advice.
- Add contributions at month-end. Convert annual effective return to a monthly effective rate and scale annual volatility by the square root of 12.
- Use seeded pseudo-random generators so the same inputs are reproducible within each implementation.
- Keep browser data on the device. No account, analytics, external API or server-side data store is introduced.
- Avoid adding unrelated account aggregation, bank connectivity, jurisdiction-specific tax calculations or brokerage integrations.
- Keep advanced calculators reproducible for the same inputs and explicitly disclose simplifications and limitations.
