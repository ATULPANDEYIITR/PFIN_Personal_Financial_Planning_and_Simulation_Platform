# Security Policy

## Supported versions

Security fixes are intended for the latest 1.x release on the default branch.

## Reporting a vulnerability

Use GitHub's **Report a vulnerability** option in the repository's **Security** tab when private vulnerability reporting is available. Do not publish credentials, account details, bank information or personal financial data in a public issue.

## Data handling and privacy

- PFIN does not connect to banks, brokerages or external financial APIs.
- Browser calculations run on the user's device. The application does not transmit entered financial assumptions to a PFIN server.
- The calculation Web Worker runs locally in the same browser origin.
- The service worker caches static application assets only. It does not cache saved plans, financial inputs or exported reports.
- The optional **Save on this device** feature uses the current browser profile's local storage. Anyone with access to that browser profile may be able to access the saved assumptions.
- Exported JSON reports contain the assumptions and modeled results. Store and share them with the same care as personal financial information.
- GitHub Pages is a public static website when enabled. Do not enter sensitive account credentials, bank identifiers or other secrets into PFIN.

## Browser security controls

The static entry page applies a Content Security Policy that limits scripts, styles, workers, manifests and fonts to the same origin, disables plugin objects and restricts base URLs and form destinations. Same-origin connections are allowed for the service worker's static asset caching. This policy is a defense-in-depth measure, not a substitute for HTTPS or secure hosting.

## Input and repository security

- Treat all plan JSON files as untrusted input; the application validates numeric types, ranges and supported fields.
- Do not commit `.env` files, credentials, private keys, personal financial records or generated reports containing sensitive data.
- The CLI reads only the selected input file and writes output only to the path requested.
- Keep GitHub Actions permissions limited to the jobs that need them.
- Review dependency and GitHub Actions updates before merging. PFIN has no third-party Python or JavaScript runtime dependencies.
