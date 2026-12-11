# FHIR Workbench

**Synthetic patients. Real integration confidence.**

FHIR Workbench is a local-first developer tool for generating synthetic healthcare populations and inspecting FHIR integration evidence. It is not an EHR, medical tool, or regulatory certification product. Only generated synthetic data is supported; there is no patient-data upload flow.

Core workflows include synthetic population generation, evidence manifests, local HAPI ingestion, resource browsing, and official FHIR validation. Fault scenarios, Bulk Data export and reconciliation, regression gates, and downloadable reports are planned but are not yet available.

![FHIR Workbench Overview](docs/screenshots/overview.png)
_Release readiness dashboard showing verified Synthea population metrics, execution pipeline status, and ingested resource distribution._

## Screenshots

| View                                                         | Description                                                                                                                                                        |
| ------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| ![Populations view](docs/screenshots/populations.png)        | **Populations**: Configure seeded Synthea cohorts (`general`, `diabetes`, or 80+ Synthea modules), inspect SHA-256 manifests, and ingest baselines into HAPI FHIR. |
| ![Conformance view](docs/screenshots/conformance.png)        | **Conformance**: Run the official HL7 FHIR Validator CLI (`4.0.1` / US Core `6.1.0`) against generated populations and inspect OperationOutcome evidence.          |
| ![Light theme overview](docs/screenshots/overview-light.png) | **Light theme**: Full dark/light theme support across all workspace views.                                                                                         |

## Requirements

- Docker with Compose
- Java 17 or newer
- Python 3.12 or newer and `uv`
- Node.js 20.9 or newer and `pnpm`
- Space for the FHIR server database and generated resources

Python and JavaScript dependencies are pinned in `uv.lock` and `apps/web/pnpm-lock.yaml`. Compose pins the HAPI and PostgreSQL images by digest. Synthea and the HL7 Validator are official JAR downloads; their versions and SHA-256 hashes are recorded in `infrastructure/tools/versions.json`.

## Quick start

```bash
make setup
docker compose up -d
make dev
```

`make setup` creates an ignored `.env` containing a unique random database password unless `HAPI_DB_PASSWORD` is already supplied in the environment. It does not print the password. If a local database is already running and `.env` does not contain a password, setup updates the local database role so existing data remains usable.

Open the URL printed by `make dev` (normally [http://localhost:3000](http://localhost:3000)). API documentation is available at the printed `/docs` URL. Compose binds HAPI to `127.0.0.1:8084` and PostgreSQL to `127.0.0.1:5433`; both ports can be changed in `.env`. The API refuses FHIR endpoints outside localhost and loopback addresses.

`make setup` downloads the official Synthea and HL7 Validator releases when their JARs are missing, verifies artifact sizes, and records release metadata and SHA-256 hashes in `infrastructure/tools/versions.json`. The JARs are stored locally and ignored by Git. Use `python3 scripts/install-tools.py --refresh` to resolve and install newer releases. Set `SYNTHEA_JAR` or `FHIR_VALIDATOR_JAR` in the ignored `.env` file to use different local paths.

## Commands

```bash
make doctor
make generate
make validate
make test
make demo
make report
make clean
```

`make generate` runs a 100-patient seeded Synthea cohort with Synthea’s built-in diabetes Keep Module filter. The diabetes preset applies Synthea’s official `keep_diabetes.json` filter to retain generated patients with an active diabetes condition. Other selected disease modules do not guarantee membership; cohort membership is counted from exported resources. Generated files are local and ignored by Git.

`make demo` starts infrastructure and attempts generation. It reports a clear configuration error if the official Synthea JAR is missing. It does not create made-up reports or validation results.

CLI:

```bash
uv run --project . fhir-workbench doctor
uv run --project . fhir-workbench generate --population 100 --seed 42042 --module diabetes
```

## Standards and evidence

- FHIR R4: 4.0.1
- US Core: 6.1.0 (`hl7.fhir.us.core#6.1.0`)
- Validation is delegated to the official HL7 FHIR Validator CLI. A missing JAR is reported as inconclusive.
- HAPI FHIR JPA is backed by PostgreSQL in Compose. The API discovers the server's CapabilityStatement and refuses non-local endpoints.
- SHA-256 hashes cover generated source artifacts. Equal seeds alone are not treated as proof of byte-identical or semantically equivalent output.

## Architecture

```mermaid
flowchart LR
  UI[Next.js dashboard] --> API[FastAPI local API]
  API --> SYN[Synthea JAR]
  API --> VAL[Official HL7 Validator CLI]
  API --> HAPI[HAPI FHIR R4]
  HAPI --> PG[(PostgreSQL volume)]
  API --> ART[Local artifacts with SHA-256 manifests]
```

The API and UI run on the host. The FHIR server and database run in a private Compose network, with only localhost-bound ports exposed. The application does not configure telemetry or automatic publication. Clinical resources remain in the local environment; terminology resolution is disabled by default.

## Development status

See [PLAN.md](PLAN.md) for the project roadmap and [CHANGELOG.md](CHANGELOG.md) for release history. Conformance and release verdicts are shown only when supported by completed checks. Technical validation is not regulatory certification or clinical safety assessment.

## Third-party licenses

Synthea, HAPI FHIR, PostgreSQL, the HL7 Validator, and Java are separate tools; their binaries are downloaded locally and are not included in this repository.

## License & Custom Work

[![Hire me](https://img.shields.io/badge/Open%20to%20work-work%40withrana.com-brightgreen)](mailto:work@withrana.com) [![LinkedIn](https://img.shields.io/badge/LinkedIn-workwithrana-0A66C2?style=flat&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/workwithrana)
[![Upwork](https://img.shields.io/badge/Upwork-Hire%20Me-14A800?style=flat&logo=upwork&logoColor=white)](https://www.upwork.com/freelancers/~01bbcf6edb91a8df5f)
[![Contra](https://img.shields.io/badge/Contra-Hire%20Me-000000?style=flat)](https://contra.com/ranajahanzaib/)

**License:** MIT, see [LICENSE](LICENSE). Free for personal, academic, and commercial use.

**Author:** Rana Jahanzaib

**Need this built for your stack?** Email me what you're working on: work@withrana.com
