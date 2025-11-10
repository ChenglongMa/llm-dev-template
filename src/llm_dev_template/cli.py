"""Typer CLI entrypoint for the template."""

from __future__ import annotations

from typing import Optional

import typer

from .config.settings import ProviderLiteral, get_settings
from .monitoring import ConsoleSink, PrometheusSink, UsageSink
from .providers.factory import build_provider

app = typer.Typer(add_completion=False, help="Utilities for bootstrapping LLM workflows.")


@app.command()
def info() -> None:
    """Print the active environment and configured provider."""

    settings = get_settings()
    typer.echo(f"Environment: {settings.app_env}")
    typer.echo(f"Default provider: {settings.default_provider}")
    typer.echo(f"Monitoring backend: {settings.monitoring.backend}")


@app.command()
def chat(
    prompt: str = typer.Argument(..., help="Prompt to send to the selected provider."),
    provider: Optional[str] = typer.Option(None, "--provider", "-p", help="Override provider name"),
    model: Optional[str] = typer.Option(None, "--model", "-m", help="Override model name"),
) -> None:
    """Send a single prompt to the configured provider and print the response."""

    settings = get_settings()
    provider_name: ProviderLiteral | None = None
    if provider:
        known = {"openai", "azure-openai", "grok", "gemini", "custom"}
        if provider not in known:
            raise typer.BadParameter(f"Unknown provider '{provider}'. Known providers: {', '.join(sorted(known))}")
        provider_name = provider  # type: ignore[assignment]

    sink = _resolve_sink(settings)

    llm = build_provider(settings, provider_name=provider_name, sink=sink)
    response = llm.generate(prompt, model=model)
    typer.echo(response.message)
    if response.usage:
        typer.secho(
            f"Tokens used -> prompt: {response.usage.prompt_tokens}, completion: {response.usage.completion_tokens}, total: {response.usage.total_tokens}",
            fg=typer.colors.GREEN,
        )

@app.command()
def serve_metrics(port: int = typer.Option(8000, help="Port to expose Prometheus metrics on.")) -> None:
    """Start a blocking metrics HTTP server for Prometheus to scrape."""

    from prometheus_client import start_http_server
    from time import sleep

    settings = get_settings()
    start_http_server(port)
    typer.echo(f"Serving Prometheus metrics on 0.0.0.0:{port} (backend: {settings.monitoring.backend})")
    try:
        while True:
            sleep(5)
    except KeyboardInterrupt:  # pragma: no cover
        typer.echo("Stopping metrics server")


def _resolve_sink(settings) -> Optional[UsageSink]:
    if not settings.monitoring.enable_metrics:
        return None
    if settings.monitoring.backend == "prometheus":
        return PrometheusSink(namespace=settings.monitoring.namespace)
    return ConsoleSink()

if __name__ == "__main__":  # pragma: no cover
    app()
