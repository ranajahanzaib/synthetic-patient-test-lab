#!/usr/bin/env python3
"""Create local configuration without placing credentials in the repository."""
from __future__ import annotations

import os
import secrets
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"
EXAMPLE_FILE = ROOT / ".env.example"


def active_database_container() -> str | None:
    try:
        result = subprocess.run(
            ["docker", "ps", "--filter", "label=com.docker.compose.service=hapi-postgres",
             "--filter", f"label=com.docker.compose.project.config_files={ROOT / 'compose.yaml'}",
             "--format", "{{.ID}}"],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.splitlines()[0] if result.stdout.splitlines() else None


def main() -> None:
    content = ENV_FILE.read_text() if ENV_FILE.exists() else EXAMPLE_FILE.read_text()
    lines = content.splitlines()
    password_index = next((i for i, line in enumerate(lines) if line.startswith("HAPI_DB_PASSWORD=")), None)
    current_password = lines[password_index].partition("=")[2].strip() if password_index is not None else ""
    if os.environ.get("HAPI_DB_PASSWORD"):
        if not ENV_FILE.exists():
            ENV_FILE.write_text(content.rstrip() + "\n")
        ENV_FILE.chmod(0o600)
        print("Using HAPI_DB_PASSWORD from the environment; the value is not displayed.")
        return
    if current_password:
        ENV_FILE.chmod(0o600)
        print("Local environment already has a database password; leaving it unchanged.")
        return

    new_password = secrets.token_hex(32)
    container = active_database_container()
    if container:
        # Keep an existing local database usable when initializing a new local password.
        subprocess.run(
            ["docker", "exec", container, "psql", "-U", "hapi", "-d", "hapi", "-v", "ON_ERROR_STOP=1",
             "-c", f"ALTER ROLE hapi PASSWORD '{new_password}'"],
            check=True,
            timeout=30,
        )

    password_line = f"HAPI_DB_PASSWORD={new_password}"
    if password_index is None:
        lines.append(password_line)
    else:
        lines[password_index] = password_line
    ENV_FILE.write_text("\n".join(lines).rstrip() + "\n")
    ENV_FILE.chmod(0o600)
    print("Created .env with a unique database password. The file is ignored by Git and the password is not displayed.")


if __name__ == "__main__":
    main()
