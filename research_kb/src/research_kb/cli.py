"""CLI entry point for the Research Knowledge Base."""

from __future__ import annotations

import asyncio

import click
from rich.console import Console

from .config import load_config

console = Console()


def _run(coro):
    """Bridge async coroutines to sync CLI."""
    return asyncio.run(coro)


@click.group()
@click.option(
    "--config", "config_path", default=None, type=click.Path(exists=True),
    help="Path to config.yaml (default: research_kb/config.yaml)",
)
@click.pass_context
def main(ctx, config_path):
    """Research Knowledge Base — scientific literature Q&A, discovery, and gap analysis."""
    from pathlib import Path

    ctx.ensure_object(dict)
    path = Path(config_path) if config_path else None
    ctx.obj["settings"] = load_config(path)


# ── Ingestion ──────────────────────────────────────────────────────────────


@main.command()
@click.option("--force", is_flag=True, help="Reindex all PDFs from scratch.")
@click.pass_context
def ingest(ctx, force):
    """Index PDFs from your papers directory into the knowledge base."""
    from .ingest import ingest as do_ingest

    _run(do_ingest(ctx.obj["settings"], force=force))


@main.command()
@click.pass_context
def status(ctx):
    """Show knowledge base status (indexed papers, pending, etc.)."""
    from .ingest import show_status

    show_status(ctx.obj["settings"])


# ── Query ──────────────────────────────────────────────────────────────────


@main.command()
@click.argument("question")
@click.pass_context
def ask(ctx, question):
    """Ask a question and get a cited answer from your papers."""
    from .query import ask as do_ask

    _run(do_ask(question, ctx.obj["settings"]))


@main.command()
@click.pass_context
def chat(ctx):
    """Interactive Q&A session with the knowledge base."""
    from .query import chat as do_chat

    _run(do_chat(ctx.obj["settings"]))


# ── Discovery ─────────────────────────────────────────────────────────────


@main.command()
@click.argument("query")
@click.option("--limit", default=20, help="Number of results to show.")
@click.pass_context
def search(ctx, query, limit):
    """Search Semantic Scholar for papers. Shows which are in your collection."""
    from .discover import search_papers

    _run(search_papers(query, ctx.obj["settings"], limit=limit))


@main.command()
@click.argument("paper_id")
@click.option("--limit", default=20, help="Number of results to show.")
@click.pass_context
def related(ctx, paper_id, limit):
    """Find papers related to a given paper (by DOI, S2 ID, or title)."""
    from .discover import related_papers

    _run(related_papers(paper_id, ctx.obj["settings"], limit=limit))


@main.command()
@click.argument("paper_id")
@click.pass_context
def citations(ctx, paper_id):
    """Show papers that cite / are cited by a given paper."""
    from .discover import show_citations

    _run(show_citations(paper_id, ctx.obj["settings"]))


@main.command()
@click.pass_context
def gaps(ctx):
    """Analyze your collection for important missing references."""
    from .discover import gap_analysis

    _run(gap_analysis(ctx.obj["settings"]))


# ── Proxy ─────────────────────────────────────────────────────────────────


@main.command()
@click.argument("url")
@click.pass_context
def proxy(ctx, url):
    """Rewrite a URL through the NUS EZproxy for institutional access."""
    from .proxy import proxied_url

    result = proxied_url(url, ctx.obj["settings"])
    console.print(f"\n[bold]Proxied URL:[/bold]\n{result}\n")


if __name__ == "__main__":
    main()
