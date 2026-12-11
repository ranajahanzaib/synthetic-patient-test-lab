#!/usr/bin/env python3
"""Resolve the current official Synthea and HL7 Validator releases and record exact artifact hashes."""
from __future__ import annotations
import hashlib, json, pathlib, sys, urllib.request
from datetime import datetime, timezone
ROOT = pathlib.Path(__file__).resolve().parents[1]
TARGET = ROOT / "infrastructure" / "tools"
TARGET.mkdir(parents=True, exist_ok=True)
refresh = "--refresh" in sys.argv
specs = [("synthetichealth/synthea", "synthea-with-dependencies.jar", "synthea.jar"), ("hapifhir/org.hl7.fhir.core", "validator_cli.jar", "validator_cli.jar")]
manifest_path = TARGET / "versions.json"
previous = json.loads(manifest_path.read_text()) if manifest_path.exists() else {"artifacts": {}}
for repo, asset_name, filename in specs:
    destination = TARGET / filename
    if destination.exists() and not refresh:
        print(f"Keeping existing {destination}; pass --refresh to resolve the latest release again.")
        continue
    request = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest", headers={"Accept": "application/vnd.github+json", "User-Agent": "FHIR-Workbench"})
    with urllib.request.urlopen(request, timeout=30) as response:
        release = json.load(response)
    asset = next((item for item in release["assets"] if item["name"] == asset_name), None)
    if asset is None:
        raise SystemExit(f"Official release {release['tag_name']} does not contain {asset_name}.")
    ref_request = urllib.request.Request(f"https://api.github.com/repos/{repo}/git/ref/tags/{release['tag_name']}", headers={"Accept": "application/vnd.github+json", "User-Agent": "FHIR-Workbench"})
    try:
        with urllib.request.urlopen(ref_request, timeout=30) as response:
            ref = json.load(response)["object"]
        commit = ref["sha"]
        if ref["type"] == "tag":
            with urllib.request.urlopen(urllib.request.Request(f"https://api.github.com/repos/{repo}/git/tags/{commit}", headers={"Accept": "application/vnd.github+json", "User-Agent": "FHIR-Workbench"}), timeout=30) as response:
                commit = json.load(response)["object"]["sha"]
    except Exception:
        commit = None
    temporary = destination.with_suffix(destination.suffix + ".part")
    digest, size = hashlib.sha256(), 0
    download = urllib.request.Request(asset["browser_download_url"], headers={"User-Agent": "FHIR-Workbench"})
    with urllib.request.urlopen(download, timeout=90) as source, temporary.open("wb") as output:
        while block := source.read(1024 * 1024):
            output.write(block); digest.update(block); size += len(block)
    if size != asset["size"]:
        temporary.unlink(missing_ok=True)
        raise SystemExit(f"Download size mismatch for {asset_name}: got {size}, expected {asset['size']}.")
    temporary.replace(destination)
    previous["artifacts"][filename] = {"repository": f"https://github.com/{repo}", "release": release["tag_name"], "published_at": release.get("published_at"), "commit": commit, "url": asset["browser_download_url"], "bytes": size, "sha256": digest.hexdigest()}
    print(f"Installed {filename} from {repo}@{release['tag_name']} ({size:,} bytes, SHA-256 {digest.hexdigest()}).")
previous["resolved_at"] = datetime.now(timezone.utc).isoformat()
manifest_path.write_text(json.dumps(previous, indent=2) + "\n")
print(f"Version and checksum manifest: {manifest_path}")
