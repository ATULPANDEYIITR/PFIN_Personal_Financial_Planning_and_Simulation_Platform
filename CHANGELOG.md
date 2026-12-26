# Changelog

## 1.2.0 — 2026-12-26

- Added administrator-provisioned named-user accounts with Argon2 password hashing, opaque server-side sessions, CSRF checks and mandatory first-use password changes.
- Added administrator, investigator and viewer roles with API-enforced case visibility and mutation permissions.
- Added PostgreSQL identity, session, investigation-case and audit-event tables with an Alembic migration and query indexes.
- Added case search, status/priority filters, pagination, assignment, lifecycle metadata and audit history.
- Added administrator user provisioning, activation/role updates and temporary password reset.
- Added a same-origin FastAPI service, PostgreSQL Docker Compose stack, readiness checks and interactive first-administrator bootstrap.
- Added browser sign-in, password-change, case register and user administration interfaces.
- Added SQLite authorization tests and PostgreSQL persistence integration testing in GitHub Actions.

## 1.1.2 — 2026-12-26

- Moved Monte Carlo scenario runs and retirement drawdown simulations into a browser worker to keep the interface responsive.
- Added an installable web app manifest, scalable icon and versioned service-worker cache for offline application-shell access.
- Added worker-runtime and offline asset tests, expanded CI syntax validation, and gated Pages deployment on successful default-branch CI.
- Improved form and table text readability and prevented report exports from presenting stale primary-plan results.


## 1.1.1 — 2026-12-26

- Fixed the browser retirement simulator's year-end checkpoint indexing, which caused the retirement calculation to fail at the first year-end.
- Added regression coverage for multi-year retirement checkpoints and debt-only CLI option validation.
- Tightened static browser resource policy and extended CI syntax checks for the calculation modules and browser tests.


## 1.1.0 — 2026-12-24

- Added goal-based contribution solving with a deterministic month-end contribution benchmark.
- Added emergency-reserve target, coverage and runway calculations.
- Added minimum-payment-first debt repayment schedules comparing avalanche and snowball strategies.
- Added retirement withdrawal survival and depletion simulations with inflation-stepped withdrawals and sequence-of-returns risk.
- Added conservative/base/higher-return sensitivity cases to the browser dashboard.
- Added an advanced JSON CLI, example plan and expanded Python and JavaScript regression tests.

## 1.0.0 — 2026-12-24

- Replaced the initialization scaffold with a personal savings simulation toolkit.
- Added validated financial inputs, seeded Monte Carlo projections, percentile ranges and inflation-adjusted reporting.
- Added a responsive browser workspace with local-only calculations, optional local saving, annual projection table and JSON report export.
- Added a Python CLI with JSON input/output and a sample plan.
- Added a C++17 deterministic reference calculator with input validation.
- Added Python, JavaScript and CTest coverage plus GitHub Actions CI.
- Expanded setup, architecture, model limitations, privacy and deployment documentation.
