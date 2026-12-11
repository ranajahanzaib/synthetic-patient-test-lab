from fhir_workbench.core import canonical_json, sha256


def test_canonical_json_is_key_order_independent():
    assert canonical_json({"b": 2, "a": 1}) == canonical_json({"a": 1, "b": 2})


def test_sha256_is_stable_for_canonical_documents():
    first = sha256(canonical_json({"resourceType": "Patient", "id": "synthetic-1"}))
    second = sha256(canonical_json({"id": "synthetic-1", "resourceType": "Patient"}))
    assert first == second

from hypothesis import given, strategies as st
from fhir_workbench.core import fhir_server_status


@given(st.dictionaries(st.text(min_size=1), st.integers()))
def test_canonical_json_is_stable_for_arbitrary_json_objects(value):
    assert canonical_json(value) == canonical_json(dict(reversed(list(value.items()))))


def test_non_local_fhir_endpoint_is_rejected_before_network_access(monkeypatch):
    monkeypatch.setenv("FHIR_BASE_URL", "https://example.org/fhir")
    result = fhir_server_status()
    assert result["available"] is False
    assert "localhost" in result["reason"]

import json
from pathlib import Path
import fhir_workbench.core as core


def test_resource_hash_page_verifies_and_limits_artifact(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "POPULATIONS", tmp_path)
    population = tmp_path / "pop-a1b2c3d4e5"
    population.mkdir()
    hashes = {"Patient/a": "a" * 64, "Patient/b": "b" * 64, "Observation/c": "c" * 64}
    artifact = population / "resource-hashes.json"
    core.write_json(artifact, hashes)
    core.write_json(population / "manifest.json", {"resource_hashes": {"artifact": artifact.name, "sha256": core.sha256(artifact.read_bytes())}})

    result = core.read_resource_hashes(population.name, offset=1, limit=1)
    assert result["total"] == 3
    assert result["items"] == [{"resource": "Patient/a", "sha256": "a" * 64}]


def test_resource_hash_page_rejects_tampered_artifact(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "POPULATIONS", tmp_path)
    population = tmp_path / "pop-a1b2c3d4e5"
    population.mkdir()
    artifact = population / "resource-hashes.json"
    core.write_json(artifact, {"Patient/a": "a" * 64})
    core.write_json(population / "manifest.json", {"resource_hashes": {"artifact": artifact.name, "sha256": "0" * 64}})
    try:
        core.read_resource_hashes(population.name)
    except RuntimeError as error:
        assert "checksum mismatch" in str(error)
    else:
        raise AssertionError("Tampered hashes must be rejected")
