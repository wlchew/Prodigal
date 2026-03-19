"""CLI interface for PapersKB."""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

console = Console()


@click.group()
@click.option("--verbose", "-v", is_flag=True, help="Enable verbose logging")
def main(verbose: bool):
    """PapersKB - Gene editing knowledge base."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(level=level, format="%(levelname)s: %(message)s")


@main.command()
@click.argument("path", type=click.Path(exists=True))
@click.option("--preset", default="fast", help="paper-qa settings preset (fast/high_quality)")
def ingest(path: str, preset: str):
    """Ingest a paper or directory of papers."""
    from .kb import KnowledgeBase

    kb = KnowledgeBase(settings_preset=preset)
    p = Path(path)

    if p.is_dir():
        result = asyncio.run(kb.ingest_directory(p))
        console.print(f"[green]Ingested {result['ingested']} papers[/green]")
    else:
        result = asyncio.run(kb.ingest_paper(p))
        console.print(f"[green]Ingested: {result['file']}[/green]")


@main.command()
@click.argument("question")
@click.option("--preset", default="fast", help="paper-qa settings preset")
@click.option("--papers-dir", type=click.Path(exists=True), help="Papers directory")
def ask(question: str, preset: str, papers_dir: str | None):
    """Ask a question against the knowledge base."""
    from .kb import KnowledgeBase

    kb = KnowledgeBase(settings_preset=preset)
    if papers_dir:
        asyncio.run(kb.ingest_directory(Path(papers_dir)))
    elif kb.papers_dir.exists():
        asyncio.run(kb.ingest_directory())

    result = asyncio.run(kb.ask(question))
    console.print(f"\n[bold]Answer:[/bold] {result['answer']}\n")
    if result.get("sources"):
        console.print("[bold]Sources:[/bold]")
        for src in result["sources"]:
            console.print(f"  - {src['doc']} (score: {src['score']:.2f})")


@main.command()
@click.argument("query")
@click.option("--source", type=click.Choice(["s2", "openalex", "both"]), default="both")
@click.option("--limit", default=10, help="Max results per source")
@click.option("--year", default=None, help="Year range (e.g., 2023-2026)")
def search(query: str, source: str, limit: int, year: str | None):
    """Search for papers via Semantic Scholar / OpenAlex."""
    from .discovery import search_openalex, search_semantic_scholar

    async def _search():
        papers = []
        if source in ("s2", "both"):
            papers.extend(await search_semantic_scholar(query, limit=limit, year_range=year))
        if source in ("openalex", "both"):
            from_year = int(year.split("-")[0]) if year else None
            papers.extend(await search_openalex(query, limit=limit, from_year=from_year))
        return papers

    papers = asyncio.run(_search())

    table = Table(title=f"Search: {query}")
    table.add_column("Year", width=6)
    table.add_column("Title", max_width=60)
    table.add_column("Authors", max_width=30)
    table.add_column("Cites", width=6)
    table.add_column("DOI", max_width=25)
    table.add_column("Src", width=4)

    for p in sorted(papers, key=lambda x: x.citation_count or 0, reverse=True):
        authors_str = ", ".join(p.authors[:3])
        if len(p.authors) > 3:
            authors_str += " et al."
        table.add_row(
            str(p.year or ""),
            p.title[:60],
            authors_str[:30],
            str(p.citation_count or ""),
            p.doi or "",
            p.source,
        )

    console.print(table)


@main.command()
@click.argument("paper_id")
@click.option("--direction", type=click.Choice(["references", "citations", "both"]), default="both")
@click.option("--limit", default=20)
def citations(paper_id: str, direction: str, limit: int):
    """Get citation graph for a paper (Semantic Scholar paper ID or DOI)."""
    from .discovery import get_citations, get_citing_papers

    async def _get():
        results = {}
        if direction in ("references", "both"):
            results["references"] = await get_citations(paper_id)
        if direction in ("citations", "both"):
            results["citations"] = await get_citing_papers(paper_id)
        return results

    results = asyncio.run(_get())

    for kind, papers in results.items():
        table = Table(title=f"{kind.title()} ({len(papers)} found)")
        table.add_column("Year", width=6)
        table.add_column("Title", max_width=60)
        table.add_column("Cites", width=6)
        table.add_column("DOI", max_width=25)

        for p in sorted(papers, key=lambda x: x.citation_count or 0, reverse=True)[:limit]:
            table.add_row(str(p.year or ""), p.title[:60], str(p.citation_count or ""), p.doi or "")

        console.print(table)


@main.command()
def stats():
    """Show knowledge base statistics."""
    from .kb import KnowledgeBase

    kb = KnowledgeBase()
    s = kb.stats()
    console.print(f"Papers ingested: {s['total_papers']}")
    console.print(f"Papers directory: {s['papers_dir']}")
    console.print(f"Index directory: {s['index_dir']}")


if __name__ == "__main__":
    main()
