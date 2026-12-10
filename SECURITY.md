# Security policy

RecallTrace is a **portfolio and research prototype**, not a production
service. Do not deploy the interactive API with real customer data. The public
GitHub Pages artifact is a static, synthetic showcase and makes no API calls.

## Reporting a vulnerability

Please use GitHub's private **Report a vulnerability** flow under the repository
**Security** tab instead of opening a public issue. Include:

- affected commit or release,
- reproduction steps,
- expected and actual behaviour,
- any relevant configuration.

Do not include real credentials or customer data in a report.

## Supported scope

Security fixes target the latest `main` branch and the latest tagged release.
The hardened deployment path, threat model, residual risks, and configuration
guidance are documented in [docs/security.md](docs/security.md).

Known non-goals and production gaps include a real identity provider/OIDC,
live-database encryption at rest, retention/purge tooling, and public
multi-tenant deployment. See the [release audit](docs/release-checklist.md).
