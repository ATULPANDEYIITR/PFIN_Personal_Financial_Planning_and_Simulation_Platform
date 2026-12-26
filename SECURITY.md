# Security Policy

## Supported versions

Security fixes are intended for the latest 1.x release on the default branch. The authenticated case-management service is introduced in version 1.2.0.

## Reporting a vulnerability

Use GitHub's **Report a vulnerability** option in the repository's **Security** tab when private vulnerability reporting is available. Do not publish passwords, session cookies, account details, investigation details or personal financial information in a public issue.

## Identity and session controls

- Accounts are provisioned by an administrator. There is no public self-registration endpoint.
- Passwords are hashed with Argon2 using `pwdlib`; plaintext passwords are never stored or returned by the API.
- Session credentials are generated as opaque random values. Only SHA-256 digests are stored in PostgreSQL; the browser receives the session value in an HttpOnly, SameSite=Strict cookie.
- Mutating API calls require a session-bound CSRF token in the `X-CSRF-Token` header and the matching CSRF cookie.
- Sessions expire after the configured `PFIN_SESSION_TTL_HOURS` (1–168 hours), can be revoked by logout, and are revoked when an account is disabled or its role changes.
- New and administrator-reset passwords are marked temporary. The account must change the password before using case endpoints.
- The last active administrator cannot be demoted or deactivated through the user API.
- Login responses use a generic error for unknown and incorrect credentials. A dummy Argon2 verification is performed for unknown accounts.

## Authorization boundaries

- **Administrator:** may manage named users, roles and activation; view, create, update and assign all cases.
- **Investigator:** may view and update cases that they created or are assigned; new cases are assigned to the creating investigator. Reassignment is administrator-only.
- **Viewer:** may read cases but may not create, update, reassign or manage users.

The API enforces these controls on each request. Hiding a button in the browser is not treated as an authorization boundary. Investigators receive 404 responses for cases outside their permitted scope to avoid confirming that another case exists.

## Case records and audit history

The PostgreSQL schema stores users, sessions, investigation cases and audit events. Case updates write an audit event containing the actor, action, timestamp and changed-field names. Free-text descriptions are not copied into audit event details. Audit history is application-managed and is not a tamper-proof ledger; database administrators can alter the underlying database.

Case descriptions may contain sensitive information. PFIN does not currently provide file attachments, field-level encryption, customer-managed keys, MFA, self-service password recovery or built-in API rate limiting. Do not store classified, highly restricted or regulated records until the deployment has been independently assessed and the required controls are provided.

## Deployment requirements

- Use HTTPS in production and set `PFIN_COOKIE_SECURE=true`. The sample `.env.example` sets it to false only for localhost development.
- Keep PostgreSQL on a private network. The included Compose file does not publish the database port and binds the API to loopback by default.
- Place the API behind a trusted reverse proxy or gateway with request-size limits, login/API rate limiting, TLS termination and access logging configured to avoid recording credentials or session cookies.
- Store `POSTGRES_PASSWORD` in a deployment secret manager; never commit `.env` files or paste secrets into logs or tickets.
- Encrypt database storage and backups using the infrastructure provider's supported controls. Restrict backup access and test restoration.
- Apply database migrations as part of a controlled release. Back up the database before schema changes.
- Review account provisioning, administrator role changes and case-retention requirements periodically.

## Browser and repository security

- The static page applies a same-origin Content Security Policy and standard response security headers.
- The service worker caches static application files only; API responses, login results, session credentials and case records are not intentionally cached.
- The financial simulation calculations continue to run locally in the browser. The case-management API is a separate same-origin capability.
- Treat all JSON and API input as untrusted. Pydantic request models reject unknown fields and constrain sizes, enumerations and identifiers.
- SQL access uses SQLAlchemy parameterized queries. Sort fields are selected from a server-side allowlist.
- Keep GitHub Actions permissions limited to the jobs that need them, and review dependency and workflow updates before merging.
