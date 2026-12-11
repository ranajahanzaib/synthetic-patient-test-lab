from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from .core import ARTIFACTS, POPULATIONS, RUNS, fhir_server_status, generate_population, list_populations, read_json, runtime_status, validate_with_official_cli, write_json, now, available_modules, ingest_population, validate_population, read_resource_hashes

app = FastAPI(title="FHIR Workbench API", version="0.1.0", description="Local-only synthetic FHIR conformance workbench")
app.add_middleware(CORSMiddleware, allow_origin_regex=r"http://(localhost|127\.0\.0\.1):30[0-9]{2}", allow_methods=["GET", "POST"], allow_headers=["*"])

class PopulationRequest(BaseModel):
    count: int = Field(default=100, ge=100, le=1000)
    seed: int = 42042
    module: str = "diabetes"
    region: str = "Massachusetts"
    reference_date: str = Field(default="20240101", pattern=r"^\d{8}$")
    clinician_seed: int | None = None

class ValidationRequest(BaseModel):
    population_id: str
    profile: str | None = None

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "fhir-workbench-api", "time": now()}

@app.get("/api/environment")
def environment():
    return {"runtimes": runtime_status(), "fhir_server": fhir_server_status(), "validator_configured": bool(runtime_status().get("validator")), "synthea_configured": bool(runtime_status().get("synthea")), "data_boundary": "Local synthetic data only"}

@app.get("/api/modules")
def modules():
    return {"items": available_modules(), "available": bool(available_modules())}

@app.get("/api/overview")
def overview():
    populations = list_populations()
    runs = sorted(RUNS.glob("*/run.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    return {"populations": populations, "latest_runs": [read_json(path, {}) for path in runs[:8]], "population_count": len(populations), "ingestions": [read_json(path.parent / "ingestion.json", {}) for path in POPULATIONS.glob("*/manifest.json") if (path.parent / "ingestion.json").exists()], "fhir_server": fhir_server_status(), "metrics": {"patients": sum(p.get("generated_patients", 0) for p in populations), "resources": sum(sum(p.get("resource_counts", {}).values()) for p in populations) if any(p.get("resource_counts") for p in populations) else None, "conformance_rate": None, "fault_detection_rate": None, "bulk_completeness": None}, "metrics_note": "Conformance, fault detection, and bulk completeness remain unavailable until their checks have completed."}

@app.get("/api/populations")
def populations():
    return {"items": list_populations()}

@app.post("/api/populations")
def create_population(request: PopulationRequest):
    try:
        return generate_population(request.count, request.seed, request.module, request.region, request.reference_date, request.clinician_seed)
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

@app.get("/api/populations/{population_id}/resource-hashes")
def resource_hashes(population_id: str, offset: int = Query(0, ge=0), limit: int = Query(200, ge=1, le=1000)):
    try:
        return read_resource_hashes(population_id, offset, limit)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

@app.post("/api/populations/{population_id}/ingest")
def ingest(population_id: str):
    try:
        return ingest_population(population_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

@app.get("/api/populations/{population_id}/manifest")
def manifest(population_id: str):
    path = POPULATIONS / population_id / "manifest.json"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Population not found")
    return read_json(path, {})

@app.get("/api/resources")
def resources(resource_type: str | None = None, search: str | None = None, limit: int = Query(100, le=500)):
    if resource_type and (not resource_type[0].isupper() or not resource_type.isalnum()):
        raise HTTPException(status_code=422, detail="Invalid FHIR resource type.")
    server = fhir_server_status()
    if not server["available"]:
        return {"items": [], "total": None, "available": False, "reason": server.get("reason")}
    import httpx
    url = server["base_url"] + (f"/{resource_type}" if resource_type else "")
    try:
        response = httpx.get(url, params={"_count": limit, "_format": "json", **({"name": search} if search else {})}, timeout=8)
        response.raise_for_status()
        bundle = response.json()
        return {"items": [entry.get("resource") for entry in bundle.get("entry", [])], "total": bundle.get("total"), "available": True}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"FHIR server request failed: {exc}") from exc

@app.post("/api/validation")
def validate(request: ValidationRequest):
    if not request.population_id.startswith("pop-") or "/" in request.population_id or "\\" in request.population_id:
        raise HTTPException(status_code=422, detail="A generated population ID is required.")
    try:
        return validate_population(request.population_id, request.profile)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

@app.get("/api/reports")
def reports():
    return {"items": [read_json(p, {}) for p in RUNS.glob("*/run.json")]}
