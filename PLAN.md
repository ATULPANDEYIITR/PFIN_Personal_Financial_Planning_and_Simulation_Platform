# PFIN Delivery Plan

## Release 1.2.0: Named-user authentication and investigation cases

- [x] Preserve the original repository history and keep development on a dedicated branch.
- [x] Retain the financial planning, Monte Carlo, retirement, CLI and C++17 capabilities.
- [x] Add administrator-provisioned named accounts; no public self-registration.
- [x] Hash passwords with Argon2 and issue opaque, revocable server-side sessions.
- [x] Require CSRF validation for mutating authenticated API requests.
- [x] Force a password change for newly provisioned and reset accounts.
- [x] Enforce administrator, investigator and viewer permissions in the API.
- [x] Add PostgreSQL users, sessions, investigation cases and audit-event tables.
- [x] Add case creation, detail, assignment, lifecycle, filters, pagination and audit history.
- [x] Add administrator user provisioning, activation/role changes and password reset.
- [x] Integrate sign-in, password change, case register and user administration into the browser app.
- [x] Add Docker Compose, PostgreSQL health checks, Alembic migration and first-admin bootstrap.
- [x] Add API authorization tests and a live PostgreSQL persistence integration test.
- [x] Document role boundaries, deployment, backups, security limitations and troubleshooting.
- [x] Verify GitHub Actions on the implementation commit: Python 50/50, JavaScript 31/31, C++17/CTest 2/2, including a successful PostgreSQL 18 migration and persistence test.
- [ ] Review and merge PR #2 after reviewing the final branch diff.
- [ ] Deploy the complete API and PostgreSQL service behind HTTPS on private infrastructure.
- [ ] Run browser-based end-to-end tests for sign-in, account switching, case workflows and responsive layouts.

## Next prioritized milestones

1. **Operational controls:** add gateway/API rate limits, MFA and a documented account recovery process.
2. **Case data governance:** agree retention, archival, deletion and data-classification policy before adding attachments or evidence files.
3. **Sensitive data protection:** evaluate field-level encryption and key management if case descriptions may contain regulated or restricted data.
4. **Audit integrity:** define a privileged audit-export and external retention approach; current application audit rows are not tamper-proof.
5. **Production operations:** set up monitoring, backup automation, restore drills, secret management and release/migration rollback procedures.
6. **Quality:** add real-browser end-to-end tests and run independent security review before production use.

## Architecture and product boundaries

- Financial planning assumptions and calculations remain local to the browser or the Python CLI. PFIN does not connect to banks, brokerages or financial-data providers.
- Identity, sessions, investigation cases and audit events are persisted by the optional same-origin FastAPI/PostgreSQL service.
- Keep the browser native and lightweight; the API uses explicit Python dependencies from `requirements-server.txt`.
- Treat return, volatility, inflation and fee values as user-entered assumptions; do not present simulation output as a forecast or investment advice.
- Keep role checks on the API. Browser visibility is not an authorization boundary.
- Treat investigation content as sensitive. Do not claim compliance or suitability for regulated/classified use without independent assessment.
- GitHub Pages can publish only the static shell; it cannot host FastAPI or PostgreSQL. The complete authenticated application requires the API/database deployment.
