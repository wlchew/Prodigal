"""PDF ingestion pipeline with manifest-based incremental indexing."""

from __future__ import annotations

import json
import pickle
import time
from pathlib import Path

from rich.console import Console
from rich.table import Table

from .config import Settings

console = Console()


def _scan_pdfs(papers_dir: Path) -> list[Path]:
    """Recursively find all PDF files in the papers directory."""
    if not papers_dir.exists():
        console.print(f"[yellow]Papers directory not found: {papers_dir}[/yellow]")
        return []
    return sorted(papers_dir.rglob("*.pdf"))


def _load_manifest(manifest_path: Path) -> dict:
    """Load the indexing manifest (tracks which files have been indexed)."""
    if manifest_path.exists():
        with open(manifest_path) as f:
            return json.load(f)
    return {"indexed": {}, "last_updated": None}


def _save_manifest(manifest_path: Path, manifest: dict) -> None:
    """Save the indexing manifest."""
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest["last_updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)


def _get_new_or_changed(
    pdfs: list[Path], manifest: dict
) -> list[Path]:
    """Return PDFs that are new or have been modified since last indexing."""
    indexed = manifest.get("indexed", {})
    to_process = []
    for pdf in pdfs:
        key = str(pdf)
        mtime = pdf.stat().st_mtime
        if key not in indexed or indexed[key]["mtime"] != mtime:
            to_process.append(pdf)
    return to_process


def _load_docs(docs_path: Path):
    """Load persisted Docs object, or create a new one."""
    # Import here to keep startup fast when paper-qa isn't needed
    from paperqa import Docs

    if docs_path.exists():
        with open(docs_path, "rb") as f:
            return pickle.load(f)
    return Docs()


def _save_docs(docs, docs_path: Path) -> None:
    """Persist the Docs object to disk."""
    docs_path.parent.mkdir(parents=True, exist_ok=True)
    with open(docs_path, "wb") as f:
        pickle.dump(docs, f)


async def ingest(settings: Settings, force: bool = False) -> None:
    """Index PDFs from the papers directory into the knowledge base.

    Args:
        settings: Configuration settings.
        force: If True, reindex all PDFs regardless of manifest state.
    """
    pdfs = _scan_pdfs(settings.papers_dir)
    if not pdfs:
        console.print("[yellow]No PDFs found to index.[/yellow]")
        return

    console.print(f"Found [bold]{len(pdfs)}[/bold] PDFs in {settings.papers_dir}")

    manifest = {} if force else _load_manifest(settings.manifest_path)
    if force:
        manifest = {"indexed": {}, "last_updated": None}

    to_process = pdfs if force else _get_new_or_changed(pdfs, manifest)
    if not to_process:
        console.print("[green]All PDFs are already indexed. Nothing to do.[/green]")
        return

    console.print(
        f"Indexing [bold]{len(to_process)}[/bold] new/changed PDFs..."
    )

    docs = _load_docs(settings.docs_path) if not force else None
    if docs is None:
        from paperqa import Docs
        docs = Docs()

    indexed = manifest.get("indexed", {})
    for i, pdf in enumerate(to_process, 1):
        console.print(f"  [{i}/{len(to_process)}] {pdf.name}")
        try:
            await docs.aadd(pdf)
            indexed[str(pdf)] = {
                "mtime": pdf.stat().st_mtime,
                "name": pdf.name,
                "indexed_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            }
        except Exception as e:
            console.print(f"    [red]Error indexing {pdf.name}: {e}[/red]")

    manifest["indexed"] = indexed
    _save_manifest(settings.manifest_path, manifest)
    _save_docs(docs, settings.docs_path)

    console.print(
        f"[green]Done. {len(indexed)} total papers indexed.[/green]"
    )


def show_status(settings: Settings) -> None:
    """Display the current state of the knowledge base."""
    manifest = _load_manifest(settings.manifest_path)
    indexed = manifest.get("indexed", {})

    if not indexed:
        console.print("[yellow]No papers indexed yet. Run 'rkb ingest' first.[/yellow]")
        return

    table = Table(title="Knowledge Base Status")
    table.add_column("Metric", style="bold")
    table.add_column("Value")

    table.add_row("Papers indexed", str(len(indexed)))
    table.add_row("Last updated", manifest.get("last_updated", "Never"))
    table.add_row("Papers directory", str(settings.papers_dir))
    table.add_row("Data directory", str(settings.data_dir))

    # Count PDFs currently in directory
    current_pdfs = _scan_pdfs(settings.papers_dir)
    new_pdfs = _get_new_or_changed(current_pdfs, manifest)
    table.add_row("PDFs in directory", str(len(current_pdfs)))
    table.add_row("Pending indexing", str(len(new_pdfs)))

    console.print(table)

    if new_pdfs:
        console.print(
            f"\n[yellow]{len(new_pdfs)} new/changed PDFs detected. "
            "Run 'rkb ingest' to index them.[/yellow]"
        )
