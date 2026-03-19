"""Core knowledge base manager wrapping paper-qa."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from paperqa import Docs, Settings
from paperqa.settings import AgentSettings

logger = logging.getLogger(__name__)

DEFAULT_DATA_DIR = Path(__file__).parent.parent / "data"


class KnowledgeBase:
    """Manages paper ingestion and querying via paper-qa."""

    def __init__(
        self,
        data_dir: Path = DEFAULT_DATA_DIR,
        settings_preset: str = "fast",
        llm_model: str | None = None,
        summary_llm_model: str | None = None,
    ):
        load_dotenv()
        self.data_dir = data_dir
        self.papers_dir = data_dir / "papers"
        self.index_dir = data_dir / "indexes"
        self.papers_dir.mkdir(parents=True, exist_ok=True)
        self.index_dir.mkdir(parents=True, exist_ok=True)

        self.settings = Settings.from_name(settings_preset)
        if llm_model:
            self.settings.llm = llm_model
        if summary_llm_model:
            self.settings.summary_llm = summary_llm_model
        self.settings.agent = AgentSettings(index_directory=self.index_dir)

        self.docs = Docs()

    async def ingest_paper(self, path: str | Path) -> dict[str, Any]:
        """Ingest a single paper (PDF or supported format)."""
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Paper not found: {path}")
        logger.info("Ingesting %s", path.name)
        await self.docs.aadd(path)
        return {"file": path.name, "status": "ingested", "total_docs": len(self.docs.docs)}

    async def ingest_directory(self, directory: str | Path | None = None) -> dict[str, Any]:
        """Ingest all supported files from a directory."""
        directory = Path(directory) if directory else self.papers_dir
        supported = {".pdf", ".txt", ".md", ".html", ".docx"}
        files = [f for f in directory.iterdir() if f.suffix.lower() in supported]
        results = []
        for f in files:
            try:
                result = await self.ingest_paper(f)
                results.append(result)
            except Exception as e:
                logger.error("Failed to ingest %s: %s", f.name, e)
                results.append({"file": f.name, "status": "error", "error": str(e)})
        return {"ingested": len([r for r in results if r["status"] == "ingested"]), "details": results}

    async def ask(self, question: str) -> dict[str, Any]:
        """Ask a question against the knowledge base."""
        if not self.docs.docs:
            return {"answer": "No papers ingested yet.", "sources": []}
        response = await self.docs.aquery(question, settings=self.settings)
        return {
            "answer": response.answer,
            "sources": [
                {"text": c.text, "doc": c.doc.docname, "score": c.score}
                for c in response.contexts
            ],
            "cost": getattr(response, "cost", None),
        }

    def list_papers(self) -> list[str]:
        """List all ingested paper names."""
        return list(self.docs.docs.keys())

    def stats(self) -> dict[str, Any]:
        """Return knowledge base statistics."""
        return {
            "total_papers": len(self.docs.docs),
            "papers_dir": str(self.papers_dir),
            "index_dir": str(self.index_dir),
        }


def run_sync(coro):
    """Helper to run async functions synchronously."""
    try:
        loop = asyncio.get_running_loop()
        import nest_asyncio
        nest_asyncio.apply()
        return loop.run_until_complete(coro)
    except RuntimeError:
        return asyncio.run(coro)
