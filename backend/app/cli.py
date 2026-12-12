"""Flask CLI commands: seed, create-user, jobs (sync/match/analyze), profile (import/export), scheduler run."""

from __future__ import annotations

from pathlib import Path

import click
from flask import Flask, current_app
from flask.cli import AppGroup
from pydantic import EmailStr, TypeAdapter, ValidationError

from app.ai.ollama import LlmOutputError, LlmUnavailableError
from app.models import RunTrigger
from app.services import auth_service, matching_service, profile_service, seed_service, sync_service

MIN_PASSWORD_LENGTH = 10


def register_cli(app: Flask) -> None:
    @app.cli.command("seed")
    def seed() -> None:
        """Create default job sources and settings (idempotent)."""
        created = seed_service.seed_defaults()
        click.echo("Created: " + ", ".join(created) if created else "Nothing to seed; defaults exist.")

    @app.cli.command("create-user")
    @click.option("--email", prompt=True)
    @click.password_option()
    def create_user(email: str, password: str) -> None:
        """Create the login user, or reset its password if it already exists."""
        try:
            email = TypeAdapter(EmailStr).validate_python(email)
        except ValidationError as exc:
            raise click.BadParameter("Not a valid e-mail address", param_hint="--email") from exc
        if len(password) < MIN_PASSWORD_LENGTH:
            raise click.BadParameter(f"Use at least {MIN_PASSWORD_LENGTH} characters", param_hint="password")
        _, created = auth_service.create_or_update_user(email, password)
        click.echo("User created." if created else "Password updated.")

    jobs = AppGroup("jobs", help="Job collection commands.")

    @jobs.command("sync")
    @click.option("--source", "sources", multiple=True, help="Only collect from these source keys.")
    def sync(sources: tuple[str, ...]) -> None:
        """Collect jobs now, in this process."""
        try:
            run = sync_service.run_sync_now(RunTrigger.CLI, list(sources) or None)
        except (sync_service.SyncInProgressError, sync_service.UnknownSourceError) as exc:
            raise click.ClickException(str(exc)) from exc
        click.echo(f"Run {run.id}: {run.status}")
        for result in run.source_results:
            click.echo(
                f"  {result.source.key:<12} {result.status:<8} fetched={result.fetched} created={result.created} "
                f"updated={result.updated} unchanged={result.unchanged} duplicates={result.duplicates} "
                f"filtered={result.filtered_out} invalid={result.invalid} failed_requests={result.failed_requests}"
            )
            if result.error_message:
                click.echo(f"    error: {result.error_message}")

    @jobs.command("match")
    def match() -> None:
        """Score all jobs whose match is missing or outdated (loads the embedding model if installed)."""
        ctx = matching_service.build_context(load_embedder=True)
        if ctx is None:
            raise click.ClickException("No profile yet. Import one with: flask profile import <file>")
        click.echo("Semantic similarity: " + ("on" if ctx.embedder else "off (embedding model not available)"))
        total = 0
        while scored := matching_service.refresh_stale(ctx=ctx):
            total += scored
            click.echo(f"  scored {total} jobs")
        click.echo(f"Done. {total} jobs scored.")

    @jobs.command("analyze")
    @click.argument("job_id", type=int)
    def analyze(job_id: int) -> None:
        """Analyse one job with the local LLM (Ollama) and explain the match."""
        client = matching_service.ollama_client()
        try:
            matching_service.analyze_with_ai(job_id, client)
            result = matching_service.explain_with_ai(job_id, client)
        except (matching_service.NotFoundError, matching_service.NoProfileError, LlmUnavailableError) as exc:
            raise click.ClickException(str(exc)) from exc
        except LlmOutputError as exc:
            raise click.ClickException(str(exc)) from exc
        finally:
            client.close()
        click.echo(f"Score {result.overall_score} ({result.effective_recommendation})")
        if result.ai_explanation:
            click.echo(result.ai_explanation["summary"])

    app.cli.add_command(jobs)

    profile = AppGroup("profile", help="Candidate profile commands.")

    @profile.command("import")
    @click.argument("path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
    def import_profile(path: Path) -> None:
        """Create or replace the profile from a JSON file (see docs/profile_seed.example.json)."""
        from pydantic import ValidationError as PydanticValidationError

        try:
            result = profile_service.import_file(path)
        except PydanticValidationError as exc:
            raise click.ClickException(f"Invalid profile file:\n{exc}") from exc
        except profile_service.NoUserError as exc:
            raise click.ClickException(str(exc)) from exc
        click.echo(
            f"Profile imported: {len(result.skills)} skills, {len(result.experiences)} experiences, "
            f"{len(result.education)} education entries, {len(result.projects)} projects."
        )

    @profile.command("export")
    def export_profile() -> None:
        """Print the profile as JSON (same format as import)."""
        result = profile_service.get_profile()
        if result is None:
            raise click.ClickException("No profile yet.")
        click.echo(profile_service.export_json(result))

    app.cli.add_command(profile)

    scheduler = AppGroup("scheduler", help="Background scheduler worker.")

    @scheduler.command("run")
    def run() -> None:
        """Run the scheduler worker (blocking)."""
        from app.tasks.scheduler import run_scheduler

        run_scheduler(current_app._get_current_object())  # type: ignore[attr-defined]

    app.cli.add_command(scheduler)
