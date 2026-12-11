# Contributing

Contributions are welcome. Issues and pull requests should describe the change, its motivation, and any user-visible behavior.

## Development setup

Requirements are listed in the [README](README.md). From a fresh checkout:

```bash
make setup
docker compose up -d
make dev
```

`make setup` installs the locked Python and JavaScript dependencies, creates an ignored `.env` with a unique local database password, and downloads the official Synthea and HL7 Validator tools when they are missing. Generated populations, validator output, and database volumes are local artifacts.

## Changes

- Keep all generated healthcare data synthetic. Do not add real patient records, credentials, or private data to issues, pull requests, fixtures, or commits.
- Preserve the configured FHIR R4 4.0.1 and US Core 6.1.0 targets unless a change explicitly updates the documented standards baseline.
- Keep reported conformance and readiness results tied to recorded evidence. Represent skipped, unavailable, and inconclusive checks distinctly.
- Add or update documentation when behavior, setup, supported standards, or limitations change.

## Before opening a pull request

```bash
make test
pnpm --dir apps/web build
docker compose config --quiet
```

Pull requests should summarize the change, list verification performed, and link related issues when applicable. Include migration or compatibility notes for breaking changes.

## Security reports

Do not publish vulnerability details or credentials in an issue. Follow the private reporting process in [SECURITY.md](.github/SECURITY.md).
