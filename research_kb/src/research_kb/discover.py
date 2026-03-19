"""Paper discovery and gap analysis via Semantic Scholar API."""

from __future__ import annotations

import hashlib
import json
import time
from collections import Counter
from pathlib import Path

import httpx
from rich.console import Console
from rich.table import Table

from .config import Settings
from .proxy import doi_to_proxied_url

console = Console()

S2_API_BASE = "https://api.semanticscholar.org/graph/v1"
S2_RECS_BASE = "https://api.semanticscholar.org/recommendations/v1"
S2_FIELDS = "paperId,externalIds,title,abstract,year,citationCount,referenceCount,authors,url"


class SemanticScholarClient:
    """Thin async client for the Semantic Scholar API."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.cache_dir = settings.cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl = settings.cache.ttl_hours * 3600
        headers = {}
        if settings.semantic_scholar.api_key:
            headers["x-api-key"] = settings.semantic_scholar.api_key
        self._client = httpx.AsyncClient(
            headers=headers, timeout=30.0, follow_redirects=True
        )

    def _cache_key(self, url: str, params: dict | None = None) -> Path:
        raw = url + json.dumps(params or {}, sort_keys=True)
        h = hashlib.sha256(raw.encode()).hexdigest()[:16]
        return self.cache_dir / f"{h}.json"

    def _read_cache(self, key: Path) -> dict | None:
        if not key.exists():
            return None
        age = time.time() - key.stat().st_mtime
        if age > self.ttl:
            return None
        with open(key) as f:
            return json.load(f)

    def _write_cache(self, key: Path, data: dict) -> None:
        with open(key, "w") as f:
            json.dump(data, f)

    async def _get(self, url: str, params: dict | None = None) -> dict | None:
        cache_key = self._cache_key(url, params)
        cached = self._read_cache(cache_key)
        if cached is not None:
            return cached
        try:
            resp = await self._client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
            self._write_cache(cache_key, data)
            return data
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:
                console.print("[yellow]Rate limited. Waiting 3s...[/yellow]")
                time.sleep(3)
                return await self._get(url, params)
            console.print(f"[red]API error: {e.response.status_code}[/red]")
            return None
        except httpx.RequestError as e:
            console.print(f"[red]Request error: {e}[/red]")
            return None

    async def search(self, query: str, limit: int = 20) -> list[dict]:
        """Search for papers by query string."""
        data = await self._get(
            f"{S2_API_BASE}/paper/search",
            {"query": query, "limit": limit, "fields": S2_FIELDS},
        )
        return data.get("data", []) if data else []

    async def get_paper(self, paper_id: str) -> dict | None:
        """Get paper details by Semantic Scholar ID, DOI, or title."""
        return await self._get(
            f"{S2_API_BASE}/paper/{paper_id}",
            {"fields": S2_FIELDS},
        )

    async def get_references(self, paper_id: str, limit: int = 500) -> list[dict]:
        """Get papers referenced by the given paper."""
        data = await self._get(
            f"{S2_API_BASE}/paper/{paper_id}/references",
            {"fields": S2_FIELDS, "limit": limit},
        )
        if not data:
            return []
        return [r["citedPaper"] for r in data.get("data", []) if r.get("citedPaper")]

    async def get_citations(self, paper_id: str, limit: int = 500) -> list[dict]:
        """Get papers that cite the given paper."""
        data = await self._get(
            f"{S2_API_BASE}/paper/{paper_id}/citations",
            {"fields": S2_FIELDS, "limit": limit},
        )
        if not data:
            return []
        return [c["citingPaper"] for c in data.get("data", []) if c.get("citingPaper")]

    async def get_recommendations(
        self, paper_id: str, limit: int = 20
    ) -> list[dict]:
        """Get recommended papers based on a seed paper."""
        data = await self._get(
            f"{S2_RECS_BASE}/papers/forpaper/{paper_id}",
            {"fields": S2_FIELDS, "limit": limit},
        )
        return data.get("recommendedPapers", []) if data else []

    async def close(self):
        await self._client.aclose()


def _load_local_dois(settings: Settings) -> set[str]:
    """Load DOIs of locally indexed papers from the manifest."""
    manifest_path = settings.manifest_path
    if not manifest_path.exists():
        return set()
    with open(manifest_path) as f:
        manifest = json.load(f)
    # In the current manifest we track by file path; DOI matching
    # will be enhanced as paper-qa extracts DOIs during indexing.
    # For now, return an empty set and rely on title matching.
    return set()


def _load_local_titles(settings: Settings) -> set[str]:
    """Load titles of locally indexed papers from the manifest."""
    manifest_path = settings.manifest_path
    if not manifest_path.exists():
        return set()
    with open(manifest_path) as f:
        manifest = json.load(f)
    # Extract paper names (filenames without .pdf extension) as rough titles
    titles = set()
    for info in manifest.get("indexed", {}).values():
        name = info.get("name", "")
        if name.endswith(".pdf"):
            name = name[:-4]
        titles.add(name.lower().strip())
    return titles


def _is_in_collection(paper: dict, local_titles: set[str]) -> bool:
    """Check if a paper is likely in the local collection (fuzzy title match)."""
    title = (paper.get("title") or "").lower().strip()
    if not title:
        return False
    # Check for substring match in either direction
    for local_title in local_titles:
        if title in local_title or local_title in title:
            return True
    return False


def _format_paper_row(paper: dict, settings: Settings, in_collection: bool) -> list[str]:
    """Format a paper as a table row."""
    title = paper.get("title", "Unknown")[:80]
    year = str(paper.get("year", "?"))
    citations = str(paper.get("citationCount", "?"))
    status = "[green]Yes[/green]" if in_collection else "[red]No[/red]"

    # Build access link for papers not in collection
    doi = (paper.get("externalIds") or {}).get("DOI", "")
    link = ""
    if not in_collection and doi:
        link = doi_to_proxied_url(doi, settings)

    return [title, year, citations, status, link]


async def search_papers(query: str, settings: Settings, limit: int = 20) -> None:
    """Search Semantic Scholar and display results."""
    client = SemanticScholarClient(settings)
    try:
        papers = await client.search(query, limit=limit)
    finally:
        await client.close()

    if not papers:
        console.print("[yellow]No results found.[/yellow]")
        return

    local_titles = _load_local_titles(settings)
    table = Table(title=f"Search Results: '{query}'")
    table.add_column("Title", max_width=80)
    table.add_column("Year")
    table.add_column("Citations", justify="right")
    table.add_column("In KB?")
    table.add_column("Access Link", max_width=60)

    for paper in papers:
        in_coll = _is_in_collection(paper, local_titles)
        row = _format_paper_row(paper, settings, in_coll)
        table.add_row(*row)

    console.print(table)


async def related_papers(paper_id: str, settings: Settings, limit: int = 20) -> None:
    """Find papers related to a given paper."""
    client = SemanticScholarClient(settings)
    try:
        papers = await client.get_recommendations(paper_id, limit=limit)
    finally:
        await client.close()

    if not papers:
        console.print("[yellow]No related papers found.[/yellow]")
        return

    local_titles = _load_local_titles(settings)
    table = Table(title=f"Papers Related To: {paper_id}")
    table.add_column("Title", max_width=80)
    table.add_column("Year")
    table.add_column("Citations", justify="right")
    table.add_column("In KB?")
    table.add_column("Access Link", max_width=60)

    for paper in papers:
        in_coll = _is_in_collection(paper, local_titles)
        row = _format_paper_row(paper, settings, in_coll)
        table.add_row(*row)

    console.print(table)


async def show_citations(paper_id: str, settings: Settings) -> None:
    """Show citation tree for a paper."""
    client = SemanticScholarClient(settings)
    try:
        paper = await client.get_paper(paper_id)
        if not paper:
            console.print("[red]Paper not found.[/red]")
            return

        console.print(
            f"\n[bold]{paper.get('title', 'Unknown')}[/bold] "
            f"({paper.get('year', '?')})\n"
        )

        references = await client.get_references(paper_id)
        citations = await client.get_citations(paper_id)
    finally:
        await client.close()

    local_titles = _load_local_titles(settings)

    if references:
        table = Table(title=f"References ({len(references)} papers this paper cites)")
        table.add_column("Title", max_width=80)
        table.add_column("Year")
        table.add_column("Citations", justify="right")
        table.add_column("In KB?")
        table.add_column("Access Link", max_width=60)

        for ref in sorted(references, key=lambda x: x.get("citationCount", 0), reverse=True):
            in_coll = _is_in_collection(ref, local_titles)
            row = _format_paper_row(ref, settings, in_coll)
            table.add_row(*row)
        console.print(table)

    if citations:
        table = Table(title=f"Citations ({len(citations)} papers cite this paper)")
        table.add_column("Title", max_width=80)
        table.add_column("Year")
        table.add_column("Citations", justify="right")
        table.add_column("In KB?")
        table.add_column("Access Link", max_width=60)

        for cit in sorted(citations, key=lambda x: x.get("citationCount", 0), reverse=True)[:50]:
            in_coll = _is_in_collection(cit, local_titles)
            row = _format_paper_row(cit, settings, in_coll)
            table.add_row(*row)
        console.print(table)


async def gap_analysis(settings: Settings) -> None:
    """Identify frequently-referenced papers missing from the local collection.

    For each indexed paper, fetches its references from Semantic Scholar.
    Papers that appear as references multiple times but are NOT in the local
    collection are likely important gaps.
    """
    manifest_path = settings.manifest_path
    if not manifest_path.exists():
        console.print(
            "[red]No knowledge base found. Run 'rkb ingest' first.[/red]"
        )
        return

    with open(manifest_path) as f:
        manifest = json.load(f)

    indexed = manifest.get("indexed", {})
    if not indexed:
        console.print("[yellow]No papers indexed yet.[/yellow]")
        return

    local_titles = _load_local_titles(settings)
    console.print(
        f"Analyzing references from [bold]{len(indexed)}[/bold] indexed papers...\n"
    )

    client = SemanticScholarClient(settings)
    ref_counter: Counter = Counter()
    ref_details: dict[str, dict] = {}

    try:
        for info in indexed.values():
            name = info.get("name", "")
            if name.endswith(".pdf"):
                name = name[:-4]
            # Search by filename-as-title (best effort)
            results = await client.search(name, limit=1)
            if not results:
                continue

            paper_id = results[0]["paperId"]
            console.print(f"  [dim]Fetching references for: {results[0].get('title', name)[:60]}...[/dim]")

            refs = await client.get_references(paper_id)
            for ref in refs:
                ref_id = ref.get("paperId")
                if ref_id and not _is_in_collection(ref, local_titles):
                    ref_counter[ref_id] += 1
                    ref_details[ref_id] = ref
    finally:
        await client.close()

    if not ref_counter:
        console.print(
            "[green]No significant gaps found — your collection covers "
            "the references well.[/green]"
        )
        return

    # Show most-referenced missing papers
    table = Table(title="Gap Analysis: Most-Referenced Papers Missing From Your Collection")
    table.add_column("#", justify="right")
    table.add_column("Title", max_width=70)
    table.add_column("Year")
    table.add_column("Citations", justify="right")
    table.add_column("Referenced By", justify="right", style="bold")
    table.add_column("Access Link", max_width=50)

    for i, (ref_id, count) in enumerate(ref_counter.most_common(30), 1):
        paper = ref_details[ref_id]
        doi = (paper.get("externalIds") or {}).get("DOI", "")
        link = doi_to_proxied_url(doi, settings) if doi else ""
        table.add_row(
            str(i),
            (paper.get("title") or "Unknown")[:70],
            str(paper.get("year", "?")),
            str(paper.get("citationCount", "?")),
            str(count),
            link,
        )

    console.print(table)
    console.print(
        f"\n[bold]{len(ref_counter)}[/bold] unique missing references found across "
        f"your collection."
    )
