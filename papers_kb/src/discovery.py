"""Paper discovery via Semantic Scholar and OpenAlex APIs."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import yaml

logger = logging.getLogger(__name__)

SEMANTIC_SCHOLAR_API = "https://api.semanticscholar.org/graph/v1"
OPENALEX_API = "https://api.openalex.org"


@dataclass
class Paper:
    """Minimal paper metadata."""

    title: str
    authors: list[str] = field(default_factory=list)
    year: int | None = None
    doi: str | None = None
    abstract: str | None = None
    citation_count: int | None = None
    source: str = ""  # "s2" or "openalex"
    url: str | None = None
    paper_id: str | None = None

    @property
    def key(self) -> str:
        return self.doi or self.paper_id or self.title[:60]


async def search_semantic_scholar(
    query: str,
    limit: int = 20,
    year_range: str | None = None,
    api_key: str | None = None,
) -> list[Paper]:
    """Search Semantic Scholar for papers."""
    headers = {}
    if api_key:
        headers["x-api-key"] = api_key

    params: dict[str, Any] = {
        "query": query,
        "limit": min(limit, 100),
        "fields": "title,authors,year,externalIds,abstract,citationCount,url",
    }
    if year_range:
        params["year"] = year_range

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(f"{SEMANTIC_SCHOLAR_API}/paper/search", params=params, headers=headers)
        resp.raise_for_status()
        data = resp.json()

    papers = []
    for item in data.get("data", []):
        ext_ids = item.get("externalIds") or {}
        authors = [a.get("name", "") for a in (item.get("authors") or [])]
        papers.append(
            Paper(
                title=item.get("title", ""),
                authors=authors,
                year=item.get("year"),
                doi=ext_ids.get("DOI"),
                abstract=item.get("abstract"),
                citation_count=item.get("citationCount"),
                source="s2",
                url=item.get("url"),
                paper_id=item.get("paperId"),
            )
        )
    return papers


async def search_openalex(
    query: str,
    limit: int = 20,
    from_year: int | None = None,
) -> list[Paper]:
    """Search OpenAlex for papers."""
    params: dict[str, Any] = {
        "search": query,
        "per_page": min(limit, 200),
        "select": "id,doi,title,authorships,publication_year,cited_by_count,abstract_inverted_index",
    }
    if from_year:
        params["filter"] = f"from_publication_date:{from_year}-01-01"

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(f"{OPENALEX_API}/works", params=params)
        resp.raise_for_status()
        data = resp.json()

    papers = []
    for item in data.get("results", []):
        authors = [
            a.get("author", {}).get("display_name", "")
            for a in (item.get("authorships") or [])
        ]
        # Reconstruct abstract from inverted index
        abstract = _reconstruct_abstract(item.get("abstract_inverted_index"))
        doi = (item.get("doi") or "").replace("https://doi.org/", "")
        papers.append(
            Paper(
                title=item.get("title", ""),
                authors=authors,
                year=item.get("publication_year"),
                doi=doi or None,
                abstract=abstract,
                citation_count=item.get("cited_by_count"),
                source="openalex",
                url=item.get("id"),
                paper_id=item.get("id", "").split("/")[-1],
            )
        )
    return papers


def _reconstruct_abstract(inverted_index: dict | None) -> str | None:
    """Reconstruct abstract text from OpenAlex inverted index format."""
    if not inverted_index:
        return None
    word_positions = []
    for word, positions in inverted_index.items():
        for pos in positions:
            word_positions.append((pos, word))
    word_positions.sort()
    return " ".join(w for _, w in word_positions)


async def get_citations(paper_id: str, api_key: str | None = None) -> list[Paper]:
    """Get papers cited by a given paper (references) from Semantic Scholar."""
    headers = {}
    if api_key:
        headers["x-api-key"] = api_key

    params = {"fields": "title,authors,year,externalIds,citationCount", "limit": 500}
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(
            f"{SEMANTIC_SCHOLAR_API}/paper/{paper_id}/references",
            params=params,
            headers=headers,
        )
        resp.raise_for_status()
        data = resp.json()

    papers = []
    for item in data.get("data", []):
        cited = item.get("citedPaper", {})
        if not cited.get("title"):
            continue
        ext_ids = cited.get("externalIds") or {}
        authors = [a.get("name", "") for a in (cited.get("authors") or [])]
        papers.append(
            Paper(
                title=cited["title"],
                authors=authors,
                year=cited.get("year"),
                doi=ext_ids.get("DOI"),
                citation_count=cited.get("citationCount"),
                source="s2",
                paper_id=cited.get("paperId"),
            )
        )
    return papers


async def get_citing_papers(paper_id: str, api_key: str | None = None) -> list[Paper]:
    """Get papers that cite a given paper from Semantic Scholar."""
    headers = {}
    if api_key:
        headers["x-api-key"] = api_key

    params = {"fields": "title,authors,year,externalIds,citationCount", "limit": 500}
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(
            f"{SEMANTIC_SCHOLAR_API}/paper/{paper_id}/citations",
            params=params,
            headers=headers,
        )
        resp.raise_for_status()
        data = resp.json()

    papers = []
    for item in data.get("data", []):
        citing = item.get("citingPaper", {})
        if not citing.get("title"):
            continue
        ext_ids = citing.get("externalIds") or {}
        authors = [a.get("name", "") for a in (citing.get("authors") or [])]
        papers.append(
            Paper(
                title=citing["title"],
                authors=authors,
                year=citing.get("year"),
                doi=ext_ids.get("DOI"),
                citation_count=citing.get("citationCount"),
                source="s2",
                paper_id=citing.get("paperId"),
            )
        )
    return papers


def load_domain_queries(config_path: str | Path | None = None) -> dict[str, list[str]]:
    """Load search queries from domain config."""
    if config_path is None:
        config_path = Path(__file__).parent.parent / "config" / "domains.yaml"
    with open(config_path) as f:
        config = yaml.safe_load(f)
    return {
        name: domain["search_terms"]
        for name, domain in config.get("domains", {}).items()
    }
