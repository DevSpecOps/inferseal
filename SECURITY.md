# Security Policy

## Supported versions

Security support applies to the latest published stable release. The project is currently in specification and architecture development and has no released package yet.

## Reporting a vulnerability

Please do not report exploitable vulnerabilities in public issues. Use GitHub's private vulnerability reporting for this repository when enabled, or contact the maintainers through the security contact listed in the repository profile.

Include the affected revision/version, impact, prerequisites and a minimal safe reproduction. Do not include real credentials, customer data or unredacted production inference payloads.

## Security design commitments

- TLS verification is enabled by default for HTTPS.
- Credentials are not stored in reports or logs.
- Model artifacts and user-provided code are never executed by the verification client.
- Network requests, responses, files and replay archives are bounded.
- Required verification failures do not produce a PASS.
- PyPI release publishing uses GitHub OIDC Trusted Publishing; no long-lived PyPI API token is stored in repository secrets.

Security reports are triaged by maintainers. Fixes and advisories will be published when a supported release process is in place.
