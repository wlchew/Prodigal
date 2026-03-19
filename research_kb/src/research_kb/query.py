"""Natural language Q&A interface powered by paper-qa."""

from __future__ import annotations

import pickle
from pathlib import Path

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

from .config import Settings

console = Console()


def _load_docs(docs_path: Path):
    """Load the persisted Docs object."""
    if not docs_path.exists():
        console.print(
            "[red]No knowledge base found. Run 'rkb ingest' first.[/red]"
        )
        return None
    with open(docs_path, "rb") as f:
        return pickle.load(f)


def _get_paper_qa_settings(settings: Settings):
    """Create paper-qa Settings from our config."""
    from paperqa import Settings as PQASettings

    return PQASettings(
        llm=settings.llm.model,
        summary_llm=settings.llm.summary_model,
    )


async def ask(question: str, settings: Settings) -> None:
    """Ask a question and get a cited answer from the knowledge base."""
    docs = _load_docs(settings.docs_path)
    if docs is None:
        return

    pqa_settings = _get_paper_qa_settings(settings)

    console.print(f"\n[bold]Question:[/bold] {question}\n")
    console.print("[dim]Searching and gathering evidence...[/dim]\n")

    answer = await docs.aquery(question, settings=pqa_settings)

    # Display the answer
    console.print(Panel(Markdown(answer.answer), title="Answer", border_style="green"))

    # Display references
    if answer.references:
        console.print("\n[bold]References:[/bold]")
        console.print(answer.references)

    # Display context/evidence passages
    if hasattr(answer, "contexts") and answer.contexts:
        console.print(f"\n[dim]Based on {len(answer.contexts)} evidence passages[/dim]")


async def chat(settings: Settings) -> None:
    """Interactive chat session with the knowledge base."""
    docs = _load_docs(settings.docs_path)
    if docs is None:
        return

    pqa_settings = _get_paper_qa_settings(settings)

    console.print(
        Panel(
            "Interactive Q&A session. Type your questions and get cited answers.\n"
            "Type 'quit' or 'exit' to end the session.",
            title="Research KB Chat",
            border_style="blue",
        )
    )

    while True:
        try:
            question = console.input("\n[bold blue]Question:[/bold blue] ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if not question or question.lower() in ("quit", "exit", "q"):
            break

        console.print("[dim]Searching and gathering evidence...[/dim]\n")

        try:
            answer = await docs.aquery(question, settings=pqa_settings)
            console.print(
                Panel(Markdown(answer.answer), title="Answer", border_style="green")
            )
            if answer.references:
                console.print("\n[bold]References:[/bold]")
                console.print(answer.references)
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")

    console.print("\n[dim]Session ended.[/dim]")
