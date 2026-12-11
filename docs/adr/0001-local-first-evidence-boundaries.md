# ADR 0001: Local-first evidence boundaries

- Status: Accepted
- Date: 2026-12-09

## Context

The workbench handles synthetic FHIR resources and should not transmit patient resources to external services. Readiness metrics must come from actual runs, while incomplete capabilities need to remain distinguishable from passing checks.

## Decision

Run the API, Synthea, the official HL7 FHIR Validator CLI, HAPI FHIR, PostgreSQL, and report artifacts locally. Bind exposed services to loopback. Use the official validator rather than implementing profile validation. Record generated artifact hashes and expose unavailable checks as inconclusive or unavailable.

## Consequences

Local setup is heavier and requires Java and Docker. Terminology resolution is disabled by default until a local cache/service is configured. The repository does not claim byte-identical reproducibility from a shared seed alone.
