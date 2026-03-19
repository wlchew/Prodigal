# Research Knowledge Base

Scientific literature knowledge base with RAG-powered Q&A, paper discovery, and gap analysis. Built on [paper-qa](https://github.com/Future-House/paper-qa) with Semantic Scholar integration and NUS institutional proxy support.

## Setup

**Requirements:** Python 3.11+, [uv](https://docs.astral.sh/uv/)

```bash
cd research_kb

# Install dependencies
uv sync

# Configure
cp config.yaml.example config.yaml
# Edit config.yaml — set your papers_dir path if different from the default

# Set your API key
export ANTHROPIC_API_KEY="sk-ant-..."
```

The default `papers_dir` points to `~/Library/Mobile Documents/com~apple~CloudDocs/Documents/Papers Library`. Change it in `config.yaml` or via `RKB_PAPERS_DIR` environment variable.

## Usage

### Ingest PDFs

```bash
# Index new/changed PDFs (incremental)
uv run rkb ingest

# Force reindex everything
uv run rkb ingest --force

# Check knowledge base status
uv run rkb status
```

### Ask Questions

```bash
# Single question with cited answer
uv run rkb ask "What mechanisms do bacteria use for horizontal gene transfer?"

# Interactive chat session
uv run rkb chat
```

### Discover Papers

```bash
# Search Semantic Scholar (flags papers already in your collection)
uv run rkb search "CRISPR gene regulation prokaryotes"

# Find related papers
uv run rkb related "DOI:10.1038/s41586-020-2649-2"

# Show citation tree
uv run rkb citations "DOI:10.1038/s41586-020-2649-2"

# Gap analysis — find important papers missing from your collection
uv run rkb gaps
```

### NUS Proxy Access

```bash
# Get proxied URL for institutional access
uv run rkb proxy "https://doi.org/10.1038/s41586-020-2649-2"
```

Gap analysis and search results automatically include NUS proxy links for missing papers.

## Configuration

Edit `config.yaml` or use environment variables:

| Setting | Env Var | Default |
|---------|---------|---------|
| Papers directory | `RKB_PAPERS_DIR` | iCloud Documents/Papers Library |
| Data directory | `RKB_DATA_DIR` | `./data` |
| LLM model | `RKB_LLM_MODEL` | `claude-sonnet-4-20250514` |
| Semantic Scholar key | `RKB_SEMANTIC_SCHOLAR_API_KEY` | (none, optional) |

## Architecture

```
src/research_kb/
  config.py    — Configuration loading (YAML + env vars)
  ingest.py    — PDF ingestion with manifest-based incremental indexing
  query.py     — Natural language Q&A via paper-qa
  discover.py  — Semantic Scholar search, citations, gap analysis
  proxy.py     — NUS EZproxy URL rewriting
  cli.py       — Click CLI tying everything together
```

## Roadmap

- [ ] GROBID integration for structured PDF extraction
- [ ] Nougat (Meta AI) for math-heavy documents
- [ ] Citation graph visualization
- [ ] Zotero integration
- [ ] Auto-download via proxy
