"""Configuration loading from YAML file and environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml


DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[2] / "config.yaml"
EXAMPLE_CONFIG_PATH = Path(__file__).resolve().parents[2] / "config.yaml.example"
DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / "data"
DEFAULT_PAPERS_DIR = Path(
    "~/Library/Mobile Documents/com~apple~CloudDocs/Documents/Papers Library"
)


@dataclass
class LLMConfig:
    model: str = "claude-sonnet-4-20250514"
    summary_model: str = "claude-sonnet-4-20250514"


@dataclass
class ProxyConfig:
    enabled: bool = True
    url: str = "https://libproxy1.nus.edu.sg/login?url="


@dataclass
class SemanticScholarConfig:
    api_key: str | None = None


@dataclass
class CacheConfig:
    ttl_hours: int = 168  # 7 days


@dataclass
class Settings:
    papers_dir: Path = field(default_factory=lambda: DEFAULT_PAPERS_DIR)
    data_dir: Path = field(default_factory=lambda: DEFAULT_DATA_DIR)
    llm: LLMConfig = field(default_factory=LLMConfig)
    proxy: ProxyConfig = field(default_factory=ProxyConfig)
    semantic_scholar: SemanticScholarConfig = field(
        default_factory=SemanticScholarConfig
    )
    cache: CacheConfig = field(default_factory=CacheConfig)

    @property
    def manifest_path(self) -> Path:
        return self.data_dir / "manifest.json"

    @property
    def docs_path(self) -> Path:
        return self.data_dir / "docs.pkl"

    @property
    def cache_dir(self) -> Path:
        return self.data_dir / "cache"


def _expand_path(p: str | Path) -> Path:
    return Path(os.path.expanduser(str(p))).resolve()


def load_config(config_path: Path | None = None) -> Settings:
    """Load configuration from YAML file, environment variables, and defaults.

    Priority: env vars > config.yaml > defaults.
    """
    raw: dict = {}

    # Load YAML config
    path = config_path or DEFAULT_CONFIG_PATH
    if path.exists():
        with open(path) as f:
            raw = yaml.safe_load(f) or {}
    elif EXAMPLE_CONFIG_PATH.exists() and config_path is None:
        # Fall back to example config if no user config exists
        with open(EXAMPLE_CONFIG_PATH) as f:
            raw = yaml.safe_load(f) or {}

    settings = Settings()

    # Papers directory
    env_papers = os.environ.get("RKB_PAPERS_DIR")
    if env_papers:
        settings.papers_dir = _expand_path(env_papers)
    elif "papers_dir" in raw:
        settings.papers_dir = _expand_path(raw["papers_dir"])
    else:
        settings.papers_dir = _expand_path(settings.papers_dir)

    # Data directory
    env_data = os.environ.get("RKB_DATA_DIR")
    if env_data:
        settings.data_dir = _expand_path(env_data)
    elif "data_dir" in raw:
        settings.data_dir = _expand_path(raw["data_dir"])

    # LLM config
    llm_raw = raw.get("llm", {})
    env_model = os.environ.get("RKB_LLM_MODEL")
    settings.llm = LLMConfig(
        model=env_model or llm_raw.get("model", settings.llm.model),
        summary_model=llm_raw.get("summary_model", settings.llm.summary_model),
    )

    # Proxy config
    proxy_raw = raw.get("proxy", {})
    settings.proxy = ProxyConfig(
        enabled=proxy_raw.get("enabled", settings.proxy.enabled),
        url=proxy_raw.get("url", settings.proxy.url),
    )

    # Semantic Scholar
    ss_raw = raw.get("semantic_scholar", {})
    env_ss_key = os.environ.get("RKB_SEMANTIC_SCHOLAR_API_KEY")
    settings.semantic_scholar = SemanticScholarConfig(
        api_key=env_ss_key or ss_raw.get("api_key"),
    )

    # Cache
    cache_raw = raw.get("cache", {})
    settings.cache = CacheConfig(
        ttl_hours=cache_raw.get("ttl_hours", settings.cache.ttl_hours),
    )

    return settings
