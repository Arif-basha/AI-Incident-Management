"""
Vector store: manages the ChromaDB instance.
Persists to disk; does NOT rebuild on every startup.
Uses langchain_chroma (the current non-deprecated package).
"""
import logging
import os
from pathlib import Path
from typing import List

from langchain_core.documents import Document

from backend.config import get_settings
from backend.rag.embeddings import get_embeddings

logger = logging.getLogger(__name__)


def _chroma_path_has_data(chroma_path: str) -> bool:
    """Return True if the Chroma directory contains a non-empty sqlite3 file."""
    p = Path(chroma_path)
    if not p.exists():
        return False
    sqlite_files = list(p.rglob("chroma.sqlite3")) + list(p.rglob("*.sqlite3"))
    for f in sqlite_files:
        if f.stat().st_size > 8192:   # >8KB means it has actual data
            return True
    return False


def get_or_create_vectorstore(force_rebuild: bool = False):
    """
    Return a ChromaDB vector store.
    - If the DB already exists on disk, load it without rebuilding.
    - If it does not exist or force_rebuild=True, rebuild from knowledge base docs.
    """
    settings = get_settings()
    chroma_path = settings.absolute_chroma_path
    collection_name = settings.chroma_collection_name
    embeddings = get_embeddings()

    try:
        from langchain_chroma import Chroma

        if not force_rebuild and _chroma_path_has_data(chroma_path):
            logger.info("Loading existing ChromaDB from: %s", chroma_path)
            vectorstore = Chroma(
                collection_name=collection_name,
                embedding_function=embeddings,
                persist_directory=chroma_path,
            )
            try:
                count = vectorstore._collection.count()
            except Exception:
                try:
                    count = len(vectorstore.get()["ids"])
                except Exception:
                    count = 0
            logger.info("ChromaDB loaded with %d documents", count)
            if count > 0:
                return vectorstore
            logger.info("ChromaDB empty — rebuilding from knowledge base.")

        logger.info("Building ChromaDB from knowledge base documents...")
        from backend.rag.loader import load_documents
        from langchain_text_splitters import RecursiveCharacterTextSplitter

        raw_docs = load_documents(settings.knowledge_base_path)
        if not raw_docs:
            logger.warning("No documents loaded — ChromaDB will be empty.")
            # Return empty store so the rest of the system still works
            return Chroma(
                collection_name=collection_name,
                embedding_function=embeddings,
                persist_directory=chroma_path,
            )

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=800,
            chunk_overlap=100,
            separators=["\n\n", "\n", ". ", " ", ""],
        )
        chunks = splitter.split_documents(raw_docs)
        logger.info("Split into %d chunks; indexing into ChromaDB...", len(chunks))

        # Index in batches to avoid memory issues with large corpora
        BATCH_SIZE = 5000
        vectorstore = None
        for i in range(0, len(chunks), BATCH_SIZE):
            batch = chunks[i : i + BATCH_SIZE]
            if vectorstore is None:
                vectorstore = Chroma.from_documents(
                    documents=batch,
                    embedding=embeddings,
                    collection_name=collection_name,
                    persist_directory=chroma_path,
                )
            else:
                vectorstore.add_documents(batch)
            logger.info("Indexed batch %d/%d (%d docs so far)",
                        i // BATCH_SIZE + 1,
                        (len(chunks) + BATCH_SIZE - 1) // BATCH_SIZE,
                        min(i + BATCH_SIZE, len(chunks)))

        logger.info("ChromaDB built and persisted with %d chunks", len(chunks))
        return vectorstore

    except Exception as exc:
        logger.error("Vector store error: %s", exc)
        raise


# Module-level cached instance
_vectorstore = None


def get_vectorstore(force_rebuild: bool = False):
    """Return module-level cached vectorstore."""
    global _vectorstore
    if _vectorstore is None or force_rebuild:
        _vectorstore = get_or_create_vectorstore(force_rebuild=force_rebuild)
    return _vectorstore
