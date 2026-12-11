# Standards and policy reference

The initial configured targets are FHIR R4 4.0.1 and US Core 6.1.0 (`hl7.fhir.us.core#6.1.0`). Standard targets are pinned explicitly and are not silently upgraded.

| Workbench check                            | Classification                                | Evidence / source                                                                                                                                                   |
| ------------------------------------------ | --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Required Patient name                      | US Core profile conformance                   | Official HL7 validator against US Core Patient; `Patient.name` cardinality in the selected profile                                                                  |
| Invalid FHIR primitive                     | FHIR structural conformance                   | Official HL7 FHIR Validator OperationOutcome                                                                                                                        |
| Duplicate Patient business identifier      | Local identity policy                         | Duplicate `Patient.identifier` values under a configured identity namespace; not asserted as a universal FHIR violation                                             |
| Encounter before patient birth             | Local temporal consistency policy             | Resolved `Encounter.subject` and `Patient.birthDate`; contextual anomaly, not asserted as a core invariant                                                          |
| Period end before start                    | FHIR invariant                                | Period invariant `per-1`: end SHALL be greater than or equal to start                                                                                               |
| Dangling resource reference                | Referential integrity                         | Resolve references in corpus and/or HAPI; server write-time enforcement is configured where supported                                                               |
| Missing profile-required element           | US Core profile conformance                   | Official validator against applicable or manually selected profile                                                                                                  |
| Required terminology binding violation     | FHIR terminology conformance                  | Official validator; terminology service is disabled by default (`-tx n/a`) to keep resource data local, so unsupported terminology results must remain inconclusive |
| Lost or duplicated resource in Bulk export | Bulk Data IG plus local reconciliation policy | NDJSON export manifest compared with the expected unique resource set; must be an actual server export                                                              |
| Duplicate transaction ingestion            | Local idempotency policy                      | Repeat submission policy and observed server response; transaction semantics alone are not claimed to imply cross-request idempotency                               |

Must Support expectations are not treated as minimum cardinality. A missing Must Support element is not automatically classified as invalid. Technical validation does not establish regulatory certification, clinical correctness, or production readiness beyond the tested scope.

References: [FHIR R4](https://hl7.org/fhir/R4/), [US Core 6.1.0](https://hl7.org/fhir/us/core/STU6.1/), [FHIR Validator](https://hl7.org/fhir/validator/), [Bulk Data Access IG](https://hl7.org/fhir/uv/bulkdata/).
