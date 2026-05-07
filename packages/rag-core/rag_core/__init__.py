"""rag-core — building blocks for the document RAG pipeline."""

from .config import Settings, get_settings
from .generator import Generator, GeneratorEvent
from .logging import get_logger, setup_logging
from .pipeline import IngestResult, RagPipeline
from .retrieval import Retriever
from .types import (
    Chunk,
    Citation,
    Document,
    DocumentStatus,
    RagAnswer,
    RetrievedChunk,
    SourceType,
)
from .vectorstore import VectorStore

__version__ = "0.1.0"

__all__ = [
    "Chunk",
    "Citation",
    "Document",
    "DocumentStatus",
    "Generator",
    "GeneratorEvent",
    "IngestResult",
    "RagAnswer",
    "RagPipeline",
    "RetrievedChunk",
    "Retriever",
    "Settings",
    "SourceType",
    "VectorStore",
    "get_logger",
    "get_settings",
    "setup_logging",
]
