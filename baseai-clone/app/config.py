import os
from dataclasses import dataclass, field


@dataclass
class Settings:
    data_dir: str = field(default_factory=lambda: os.getenv("DATA_DIR", "./data"))
    vector_backend: str = field(default_factory=lambda: os.getenv("VECTOR_BACKEND", "chroma"))
    chroma_path: str = field(default_factory=lambda: os.getenv("CHROMA_PATH", ""))
    qdrant_url: str = field(default_factory=lambda: os.getenv("QDRANT_URL", "http://localhost:6333"))
    qdrant_api_key: str = field(default_factory=lambda: os.getenv("QDRANT_API_KEY", ""))
    embedding_provider: str = field(default_factory=lambda: os.getenv("EMBEDDING_PROVIDER", "hash"))
    embedding_model: str = field(default_factory=lambda: os.getenv("EMBEDDING_MODEL", ""))
    embedding_dim: int = field(default_factory=lambda: int(os.getenv("EMBEDDING_DIM", "256")))
    default_provider: str = field(default_factory=lambda: os.getenv("DEFAULT_PROVIDER", "xai"))
    default_model: str = field(default_factory=lambda: os.getenv("DEFAULT_MODEL", "grok-4"))
    memory_top_k: int = field(default_factory=lambda: int(os.getenv("MEMORY_TOP_K", "4")))
    max_tool_iterations: int = field(default_factory=lambda: int(os.getenv("MAX_TOOL_ITERATIONS", "5")))
    memory_min_score: float = field(default_factory=lambda: float(os.getenv("MEMORY_MIN_SCORE", "0.1")))
    request_timeout: float = field(default_factory=lambda: float(os.getenv("REQUEST_TIMEOUT", "60")))


def get_settings() -> Settings:
    return Settings()
