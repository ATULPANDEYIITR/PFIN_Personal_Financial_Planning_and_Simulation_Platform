# Security Policy

## Supported versions

Security fixes are intended for the latest `1.x` version on the default branch.

## Reporting a vulnerability

Please use GitHub's **Report a vulnerability** option in the repository's **Security** tab when private vulnerability reporting is available. Do not publish credentials, account details, bank information or personal financial data in a public issue.

PFIN does not connect to banks, brokerages or external financial APIs. Browser calculations run locally, and the optional save feature stores entered assumptions in the browser's local storage. Users should avoid storing sensitive information in shared browser profiles.

## Security boundaries

- Treat all plan JSON files as untrusted input; the application validates numeric types, ranges and supported fields.
- Do not commit `.env` files, credentials, private keys, personal financial records or generated reports containing sensitive data.
- Keep GitHub Actions permissions limited to the jobs that need them.
- Review dependency-update pull requests before merging.
