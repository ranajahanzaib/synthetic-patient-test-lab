from __future__ import annotations
import json
import typer
from .core import generate_population, fhir_server_status, runtime_status, list_populations, validate_population, POPULATIONS, read_json
app = typer.Typer(help="Local-first FHIR Conformance Workbench")
@app.command()
def doctor():
    status = {"runtimes": runtime_status(), "fhir_server": fhir_server_status()}
    typer.echo(json.dumps(status, indent=2))
    if not status["fhir_server"]["available"]: raise typer.Exit(2)
@app.command()
def generate(population: int = typer.Option(100, min=100, max=1000), seed: int = 42042, module: str = "diabetes", region: str = "Massachusetts", reference_date: str = "20240101", clinician_seed: int | None = None):
    try: typer.echo(json.dumps(generate_population(population, seed, module, region, reference_date, clinician_seed), indent=2))
    except (RuntimeError, ValueError) as exc: typer.echo(str(exc), err=True); raise typer.Exit(3) from exc
@app.command()
def populations_list():
    typer.echo(json.dumps(list_populations(), indent=2))

@app.command()
def validate(population: str = typer.Option(..., "--population"), profile: str | None = typer.Option(None, "--profile")):
    if population == "latest":
        items = list_populations()
        if not items:
            typer.echo("No generated population is available.", err=True)
            raise typer.Exit(4)
        population = items[0]["population_id"]
    try:
        result = validate_population(population, profile)
    except FileNotFoundError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(3) from exc
    except RuntimeError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(3) from exc
    typer.echo(json.dumps(result, indent=2))
    if result.get("status") == "failed":
        raise typer.Exit(1)
    if result.get("status") != "complete":
        raise typer.Exit(4)
    if not result.get("conforms", False):
        raise typer.Exit(1)
