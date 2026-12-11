"""Flask CLI commands: `flask seed`, `flask create-user`, `flask jobs sync`, `flask scheduler run`."""

from __future__ import annotations

import click
from flask import Flask, current_app
from flask.cli import AppGroup
from pydantic import EmailStr, TypeAdapter, ValidationError

from app.models import RunTrigger
from app.services import auth_service, seed_service, sync_service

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

    app.cli.add_command(jobs)

    scheduler = AppGroup("scheduler", help="Background scheduler worker.")

    @scheduler.command("run")
    def run() -> None:
        """Run the scheduler worker (blocking)."""
        from app.tasks.scheduler import run_scheduler

        run_scheduler(current_app._get_current_object())  # type: ignore[attr-defined]

    app.cli.add_command(scheduler)
