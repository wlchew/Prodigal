# PapersKB

Knowledge base for gene editing, molecular biology, and therapeutics research — powered by [paper-qa](https://github.com/Future-House/paper-qa).

## Features

- **Paper ingestion** — Ingest PDFs and build a searchable, queryable knowledge base with citation-backed answers
- **Paper discovery** — Search Semantic Scholar and OpenAlex for relevant papers by topic
- **Citation tracking** — Explore reference and citation networks for any paper
- **Domain configuration** — Pre-configured search terms for gene editors, in vivo therapeutics, high-throughput assays, gene therapy, synthetic biology, and molecular biology
- **NUS proxy** — Helper for institutional access via NUS library proxy
- **CLI + notebook** — Use via command line or Jupyter notebooks

## Quick Start

```bash
# Install
cd papers_kb
pip install -e ".[all]"

# Copy and fill in API keys
cp .env.example .env

# Search for papers
pkb search "CRISPR base editing" --limit 10

# Place PDFs in data/papers/, then ingest
pkb ingest data/papers/

# Ask questions
pkb ask "What are the key differences between ABE and CBE base editors?"

# Explore citations for a paper
pkb citations "10.1038/s41586-019-1711-4"
```

## Research Domains

Configured in `config/domains.yaml`:

| Domain | Focus |
|--------|-------|
| `gene_editors` | CRISPR-Cas9/12/13, base editing, prime editing, epigenome editing |
| `in_vivo_therapeutics` | LNP/AAV delivery, clinical trials, therapeutic gene editing |
| `high_throughput_assays` | CRISPR screens, MAVE, Perturb-seq, MPRA |
| `gene_therapy` | AAV/lentiviral vectors, capsid engineering, manufacturing |
| `synthetic_biology` | Genetic circuits, directed evolution, biosensors |
| `molecular_biology` | DNA repair, chromatin, transcription, splicing |

## Architecture

```
papers_kb/
├── src/
│   ├── kb.py          # Core knowledge base (paper-qa wrapper)
│   ├── discovery.py   # Paper search via S2 / OpenAlex APIs
│   ├── proxy.py       # NUS institutional proxy helper
│   └── cli.py         # Command-line interface
├── config/
│   └── domains.yaml   # Research domain definitions
├── data/
│   ├── papers/        # PDF storage (git-ignored)
│   └── indexes/       # paper-qa indexes (git-ignored)
├── notebooks/
│   └── getting_started.ipynb
└── pyproject.toml
```

## Cost Notes

- Paper-qa uses LLM API calls for ingestion and querying
- The `fast` preset minimizes API costs; `high_quality` uses more calls but better answers
- Free APIs: Semantic Scholar (API key recommended), OpenAlex
- Monitor usage and set daily limits in your LLM provider dashboard
