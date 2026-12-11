from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import time
import uuid
import ipaddress
from urllib.parse import urlparse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

ROOT = Path(os.environ.get("FHIR_WORKBENCH_HOME", Path.cwd())).resolve()
load_dotenv(ROOT / ".env")
ARTIFACTS = ROOT / "artifacts"
POPULATIONS = ARTIFACTS / "populations"
RUNS = ARTIFACTS / "runs"
for directory in (POPULATIONS, RUNS):
    directory.mkdir(parents=True, exist_ok=True)



def synthea_jar() -> Path | None:
    configured = os.environ.get("SYNTHEA_JAR")
    path = Path(configured) if configured else ROOT / "infrastructure/tools/synthea.jar"
    return path if path.is_file() else None

def validator_jar() -> Path | None:
    configured = os.environ.get("FHIR_VALIDATOR_JAR")
    path = Path(configured) if configured else ROOT / "infrastructure/tools/validator_cli.jar"
    return path if path.is_file() else None

def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def read_json(path: Path, fallback: Any) -> Any:
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return fallback


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(canonical_json(value) + b"\n")
    temporary.replace(path)


def runtime_status() -> dict[str, Any]:
    def version(command: list[str]) -> str | None:
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=4, check=False)
            return (result.stdout or result.stderr).strip().splitlines()[0]
        except (OSError, subprocess.TimeoutExpired, IndexError):
            return None
    return {
        "python": version(["python3", "--version"]),
        "java": version(["java", "-version"]),
        "docker": version(["docker", "--version"]),
        "synthea": str(synthea_jar()) if synthea_jar() else None,
        "validator": str(validator_jar()) if validator_jar() else None,
        "fhir_server": os.environ.get("FHIR_BASE_URL", "http://localhost:8084/fhir"),
    }


def fhir_server_status() -> dict[str, Any]:
    import httpx
    base = os.environ.get("FHIR_BASE_URL", "http://localhost:8084/fhir").rstrip("/")
    parsed = urlparse(base)
    try:
        addr = ipaddress.ip_address(parsed.hostname or "")
        is_local = addr.is_loopback
    except ValueError:
        is_local = parsed.hostname == "localhost"
    if parsed.scheme not in {"http", "https"} or not is_local:
        return {"available": False, "base_url": base, "reason": "FHIR endpoint must resolve to localhost.", "checked_at": now()}
    try:
        response = httpx.get(f"{base}/metadata", timeout=2.5)
        response.raise_for_status()
        statement = response.json()
        return {"available": True, "base_url": base, "fhir_version": statement.get("fhirVersion"),
                "software": statement.get("software", {}).get("name"), "checked_at": now()}
    except Exception as exc:  # network errors become explicit system status, not a pass
        return {"available": False, "base_url": base, "reason": str(exc), "checked_at": now()}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def list_populations() -> list[dict[str, Any]]:
    items = []
    for path in sorted(POPULATIONS.glob("*/manifest.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        item = read_json(path, {})
        if item:
            resource_hashes = item.pop("resource_hashes", {})
            if isinstance(resource_hashes, dict):
                item["resource_hash_index"] = resource_hashes if resource_hashes.get("artifact") else {
                    "count": len(resource_hashes),
                    "sha256": sha256(canonical_json(resource_hashes) + b"\n"),
                    "endpoint": f"/api/populations/{item.get('population_id')}/resource-hashes",
                }
            derived = read_json(path.parent / "cohort-analysis.json", None)
            if derived:
                item["derived_evidence"] = derived
            items.append(item)
    return items


def read_resource_hashes(population_id: str, offset: int = 0, limit: int = 200) -> dict[str, Any]:
    population_dir = (POPULATIONS / population_id).resolve()
    if not population_dir.is_relative_to(POPULATIONS.resolve()):
        raise FileNotFoundError("Population manifest not found")
    manifest = read_json(population_dir / "manifest.json", None)
    if not manifest:
        raise FileNotFoundError("Population manifest not found")
    metadata = manifest.get("resource_hashes", {})
    if metadata.get("artifact"):
        artifact = (population_dir / metadata["artifact"]).resolve()
        if not artifact.is_relative_to(population_dir) or not artifact.is_file():
            raise RuntimeError("Resource hash artifact is missing or outside the population.")
        raw = artifact.read_bytes()
        if sha256(raw) != metadata.get("sha256"):
            raise RuntimeError("Resource hash artifact checksum mismatch.")
        hashes = json.loads(raw)
    else:
        hashes = metadata
    ordered = sorted(hashes.items())
    return {"population_id": population_id, "offset": offset, "limit": limit,
            "total": len(ordered), "items": [{"resource": key, "sha256": value} for key, value in ordered[offset:offset + limit]]}


def generate_population(count: int = 100, seed: int = 42042, module: str = "diabetes", state: str = "Massachusetts", reference_date: str = "20240101", clinician_seed: int | None = None) -> dict[str, Any]:
    if count not in (100, 500, 1000):
        raise ValueError("Population size must be 100, 500, or 1,000.")
    jar_path = synthea_jar()
    if not jar_path:
        raise RuntimeError("Synthea is not configured. Run scripts/install-tools.py or set SYNTHEA_JAR; no population was generated.")
    jar = str(jar_path)
    if not Path(jar).is_file():
        raise RuntimeError("Synthea is not configured. Set SYNTHEA_JAR to the official Synthea release JAR; no population was generated.")
    modules = available_modules()
    if module not in {"diabetes", "general"} and modules and module not in modules:
        raise ValueError(f"Synthea module {module!r} is unavailable. Choose one of: {', '.join(modules[:40])}")
    population_id = f"pop-{uuid.uuid4().hex[:10]}"
    destination = POPULATIONS / population_id
    destination.mkdir(parents=True)
    started = time.monotonic()
    # Synthea owns generation behavior. The wrapper records the exact executed inputs and output hashes.
    command = ["java", "-jar", jar, "-p", str(count), "-s", str(seed), "-r", reference_date]
    if module == "diabetes":
        command.extend(["-a", "18-100", "-k", "keep_diabetes.json"])
    elif module != "general":
        command.extend(["-m", module])
    command.extend(["--exporter.fhir.export=true", "--exporter.practitioner.fhir.export=true",
                    "--exporter.hospital.fhir.export=true", "--exporter.fhir.use_us_core_ig=true",
                    "--exporter.fhir.us_core_version=6.1.0", state])
    if clinician_seed is not None:
        command.extend(["-cs", str(clinician_seed)])
    completed = subprocess.run(command, cwd=destination, capture_output=True, text=True, timeout=1800, check=False)
    if completed.returncode:
        shutil.rmtree(destination, ignore_errors=True)
        raise RuntimeError(f"Synthea exited with {completed.returncode}: {(completed.stderr or completed.stdout)[-2000:]}")
    logs = destination / "logs"
    logs.mkdir()
    (logs / "generation.stdout.log").write_text(completed.stdout)
    (logs / "generation.stderr.log").write_text(completed.stderr)
    files = [p for p in destination.rglob("*") if p.is_file() and p.name not in {"manifest.json", "resource-hashes.json"}]
    resource_keys: dict[str, set[str]] = {}
    patient_ids: set[str] = set()
    normalized_resource_hashes: dict[str, str] = {}
    diabetes_patient_refs: set[str] = set()
    for artifact in files:
        if artifact.suffix.lower() != ".json":
            continue
        try:
            payload = json.loads(artifact.read_text())
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        entries = payload.get("entry", []) if payload.get("resourceType") == "Bundle" else [{"resource": payload}]
        patient_full_urls = {entry.get("fullUrl"): str(entry.get("resource", {}).get("id"))
                             for entry in entries if entry.get("resource", {}).get("resourceType") == "Patient" and entry.get("fullUrl")}
        for entry in entries:
            resource = entry.get("resource", {})
            kind = resource.get("resourceType")
            if kind:
                resource_id = str(resource.get("id") or sha256(canonical_json(resource)))
                resource_keys.setdefault(kind, set()).add(resource_id)
                normalized_resource_hashes[f"{kind}/{resource_id}"] = sha256(canonical_json(resource))
                if kind == "Patient" and resource.get("id"):
                    patient_ids.add(resource["id"])
                if kind == "Condition":
                    codings = resource.get("code", {}).get("coding", [])
                    if any(coding.get("code") == "44054006" and coding.get("system", "").rstrip("/").endswith("sct") for coding in codings):
                        reference = resource.get("subject", {}).get("reference", "")
                        if reference.startswith("Patient/"):
                            diabetes_patient_refs.add(reference.split("/", 1)[1])
                        elif reference in patient_full_urls:
                            diabetes_patient_refs.add(patient_full_urls[reference])
    resource_counts = {kind: len(keys) for kind, keys in resource_keys.items()}
    hash_artifact = destination / "resource-hashes.json"
    write_json(hash_artifact, normalized_resource_hashes)
    resource_hash_index = {"artifact": "resource-hashes.json", "sha256": sha256(hash_artifact.read_bytes()),
                           "count": len(normalized_resource_hashes), "algorithm": "canonical-json-sha256-v1"}
    files = [p for p in destination.rglob("*") if p.is_file() and p.name != "manifest.json"]
    hashes = {p.relative_to(destination).as_posix(): sha256(p.read_bytes()) for p in files}
    manifest = {"population_id": population_id, "created_at": now(), "generator": "Synthea",
                "synthea_jar_sha256": sha256(Path(jar).read_bytes()), "synthea_release": read_json(ROOT / "infrastructure/tools/versions.json", {}).get("artifacts", {}).get("synthea.jar", {}).get("release"),
                "synthea_commit": read_json(ROOT / "infrastructure/tools/versions.json", {}).get("artifacts", {}).get("synthea.jar", {}).get("commit"),
                "java_runtime": subprocess.run(["java", "-version"], capture_output=True, text=True, check=False).stderr.splitlines()[0] if shutil.which("java") else None,
                "seed": seed, "provider_seed": clinician_seed,
                "requested_patients": count, "generated_patients": len(patient_ids), "resource_counts": resource_counts,
                "cohort_membership": {"condition_snomed": "44054006" if module == "diabetes" else None,
                                      "patients_with_condition": len(diabetes_patient_refs) if module == "diabetes" else None},
                "module_enabled": module if module not in {"diabetes", "general"} else None, "cohort_selection": module,
                "keep_module": "keep_diabetes.json" if module == "diabetes" else None,
                "age_range": "18-100" if module == "diabetes" else None,
                "enabled_modules": [module] if module not in {"diabetes", "general"} else "Synthea default module set",
                "region": state, "reference_date": reference_date, "clinician_seed": clinician_seed,
                "fhir_version_target": "4.0.1", "us_core_target": "6.1.0",
                "module_configuration_sha256": sha256(canonical_json({"selection": module, "keep_module": "keep_diabetes.json" if module == "diabetes" else None, "age_range": "18-100" if module == "diabetes" else None})),
                "exporter_configuration": {"exporter.fhir.export": True, "exporter.practitioner.fhir.export": True,
                                           "exporter.hospital.fhir.export": True, "exporter.fhir.use_us_core_ig": True,
                                           "exporter.fhir.us_core_version": "6.1.0"},
                "elapsed_seconds": round(time.monotonic() - started, 3), "output_size_bytes": sum(path.stat().st_size for path in files),
                "warnings": [line.strip() for line in (completed.stdout + "\n" + completed.stderr).splitlines() if "WARN" in line.upper()][:100],
                "source_artifacts": hashes, "resource_hashes": resource_hash_index,
                "artifact_sha256": sha256(canonical_json(hashes)),
                "reproducibility": "hashes recorded; semantic equivalence not yet assessed",
                "command": command}
    write_json(destination / "manifest.json", manifest)
    return manifest


def validate_with_official_cli(resource: dict[str, Any], profile: str | None = None) -> dict[str, Any]:
    jar_path = validator_jar()
    if not jar_path:
        return {"status": "inconclusive", "reason": "Official HL7 FHIR Validator CLI is not configured.", "issues": []}
    jar = str(jar_path)
    if not Path(jar).is_file():
        return {"status": "inconclusive", "reason": "Official HL7 FHIR Validator CLI is not configured.", "issues": []}
    import tempfile
    with tempfile.TemporaryDirectory(prefix="fhir-workbench-") as tmp:
        source = Path(tmp) / "resource.json"
        outcome_path = Path(tmp) / "operation-outcome.json"
        source.write_bytes(canonical_json(resource))
        command = ["java", "-jar", jar, str(source), "-version", "4.0.1", "-ig", "hl7.fhir.us.core#6.1.0", "-tx", "n/a", "-output", str(outcome_path)]
        if profile:
            command.extend(["-profile", profile])
        result = subprocess.run(command, capture_output=True, text=True, timeout=180, check=False)
        operation_outcome = read_json(outcome_path, None)
        if not operation_outcome or operation_outcome.get("resourceType") != "OperationOutcome":
            return {"status": "inconclusive", "reason": "The official validator did not produce a structured OperationOutcome.",
                    "exit_code": result.returncode, "stdout": result.stdout, "diagnostics": result.stderr,
                    "validator_sha256": sha256(Path(jar).read_bytes()), "target": {"fhir": "4.0.1", "us_core": "6.1.0"}}
        issues = operation_outcome.get("issue", [])
        structural_conforms = not any(issue.get("severity") in {"error", "fatal"} for issue in issues)
        return {"status": "failed" if not structural_conforms else "inconclusive", "conforms": False if not structural_conforms else None, "structural_conforms": structural_conforms,
                "terminology_status": "inconclusive", "issues": issues, "operation_outcome": operation_outcome,
                "validator_release": read_json(ROOT / "infrastructure/tools/versions.json", {}).get("artifacts", {}).get("validator_cli.jar", {}).get("release"),
                "exit_code": result.returncode, "stdout": result.stdout, "diagnostics": result.stderr,
                "validator_sha256": sha256(Path(jar).read_bytes()), "terminology": "remote terminology disabled (-tx n/a); a local terminology service/cache is not configured",
                "target": {"fhir": "4.0.1", "us_core": "6.1.0"}}


def available_modules() -> list[str]:
    jar_path = synthea_jar()
    if not jar_path:
        return []
    jar = str(jar_path)
    import zipfile
    with zipfile.ZipFile(jar) as archive:
        modules = {Path(name).stem for name in archive.namelist() if name.startswith("modules/") and name.count("/") == 1 and name.endswith(".json")}
    return sorted(modules)


def ingest_population(population_id: str) -> dict[str, Any]:
    import httpx
    from datetime import datetime
    population_dir = (POPULATIONS / population_id).resolve()
    if not population_dir.is_relative_to(POPULATIONS.resolve()) or not (population_dir / "manifest.json").is_file():
        raise FileNotFoundError("Population manifest not found")
    record_path = population_dir / "ingestion.json"
    existing = read_json(record_path, None)
    if existing and existing.get("status") == "complete":
        raise ValueError("This immutable baseline was already ingested. Create an isolated environment to repeat ingestion.")
    server = fhir_server_status()
    if not server["available"]:
        raise RuntimeError(f"Local FHIR server is unavailable: {server.get('reason', 'unknown error')}")
    base = server["base_url"]
    # Synthea stores provider and hospital resources in separate batch Bundles.
    # Load those identities before patient transactions that use conditional references.
    files = sorted((population_dir / "output" / "fhir").glob("*.json"),
                   key=lambda path: (0 if path.name.startswith("hospitalInformation") else
                                     1 if path.name.startswith("practitionerInformation") else 2, path.name))
    if not files:
        raise RuntimeError("Synthea output contains no FHIR JSON bundles; no resources were ingested.")
    responses = []
    totals: dict[str, int] = {}
    began = time.monotonic()
    for path in files:
        bundle = json.loads(path.read_text())
        if bundle.get("resourceType") != "Bundle":
            raise RuntimeError(f"Expected a FHIR Bundle in {path.name}; no non-bundle data was ingested.")
        for entry in bundle.get("entry", []):
            kind = entry.get("resource", {}).get("resourceType")
            if kind:
                totals[kind] = totals.get(kind, 0) + 1
        response = httpx.post(base, json=bundle, headers={"Content-Type": "application/fhir+json", "Accept": "application/fhir+json"}, timeout=90)
        result = {"file": path.name, "http_status": response.status_code}
        if response.headers.get("content-type", "").startswith("application/fhir+json"):
            result["outcome"] = response.json().get("resourceType")
        responses.append(result)
        if response.status_code >= 400:
            evidence = {"population_id": population_id, "status": "failed", "ingested_bundles": len(responses) - 1, "total_bundles": len(files), "resource_counts_attempted": totals, "failure": {"file": path.name, "http_status": response.status_code, "body": response.text[:4000]}, "elapsed_seconds": round(time.monotonic() - began, 3), "recorded_at": now()}
            write_json(record_path, evidence)
            return evidence
    evidence = {"population_id": population_id, "status": "complete", "ingested_bundles": len(responses), "total_bundles": len(files), "resource_counts": totals, "resource_total": sum(totals.values()), "responses": responses, "elapsed_seconds": round(time.monotonic() - began, 3), "recorded_at": now()}
    write_json(record_path, evidence)
    return evidence


def validate_population(population_id: str, profile: str | None = None) -> dict[str, Any]:
    if profile and not profile.startswith("http://hl7.org/fhir/us/core/StructureDefinition/"):
        raise ValueError("Manual profiles must use a US Core 6.1.0 canonical URL.")
    population_dir = (POPULATIONS / population_id).resolve()
    if not population_dir.is_relative_to(POPULATIONS.resolve()):
        raise FileNotFoundError("Population manifest not found")
    manifest_path = population_dir / "manifest.json"
    manifest = read_json(manifest_path, None)
    if not manifest:
        raise FileNotFoundError("Population manifest not found")
    expected_resources = manifest.get("resource_hashes", {}).get("count") or sum(manifest.get("resource_counts", {}).values())
    if expected_resources > 10000:
        validation_id = f"val-{uuid.uuid4().hex[:10]}"
        record = {"validation_id": validation_id, "population_id": population_id, "created_at": now(),
                  "resource_count": expected_resources, "fhir_version": "4.0.1", "us_core_version": "6.1.0",
                  "profile": profile, "status": "inconclusive",
                  "reason": "Population exceeds the 10,000-resource single-bundle validation limit. Bounded batch validation is not available yet.",
                  "issues": []}
        write_json(RUNS / validation_id / "run.json", record)
        return record
    entries = []
    resource_keys: set[tuple[str, str]] = set()
    for relative, expected_hash in manifest.get("source_artifacts", {}).items():
        artifact = (population_dir / relative).resolve()
        if not artifact.is_relative_to(population_dir) or not artifact.is_file():
            raise RuntimeError(f"Manifest source artifact is missing or outside the population: {relative}")
        if sha256(artifact.read_bytes()) != expected_hash:
            raise RuntimeError(f"Source artifact hash mismatch: {relative}")
        if artifact.suffix.lower() != ".json":
            continue
        try:
            payload = json.loads(artifact.read_text())
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        bundle_entries = payload.get("entry", []) if payload.get("resourceType") == "Bundle" else [{"resource": payload}]
        for item in bundle_entries:
            resource = item.get("resource")
            if not isinstance(resource, dict) or not resource.get("resourceType"):
                continue
            key = (resource["resourceType"], str(resource.get("id", sha256(canonical_json(resource)))))
            if key in resource_keys:
                continue
            resource_keys.add(key)
            entries.append({"fullUrl": f"{key[0]}/{key[1]}", "resource": resource})
    validation_id = f"val-{uuid.uuid4().hex[:10]}"
    result: dict[str, Any]
    if not entries:
        result = {"status": "inconclusive", "reason": "No FHIR resources were available in the verified population artifacts.", "issues": []}
    elif len(entries) > 10000:
        result = {"status": "inconclusive", "reason": "Population exceeds the 10,000-resource single-bundle validation limit. Bounded batch validation is not available yet.", "issues": []}
    else:
        result = validate_with_official_cli({"resourceType": "Bundle", "type": "collection", "entry": entries}, profile)
    record = {"validation_id": validation_id, "population_id": population_id, "created_at": now(),
              "resource_count": len(entries), "fhir_version": "4.0.1", "us_core_version": "6.1.0",
              "profile": profile, **result}
    write_json(RUNS / validation_id / "run.json", record)
    return record
