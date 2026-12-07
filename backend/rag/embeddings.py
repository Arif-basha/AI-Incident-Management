"""
Embeddings factory: returns the appropriate embeddings model based on config.
Anthropic does not offer an embeddings API, so the default is local HuggingFace
embeddings (no API key needed). OpenAI embeddings are used only when
EMBEDDING_PROVIDER=openai and OPENAI_API_KEY is set.
"""
import logging
from functools import lru_cache
from backend.config import get_settings

logger = logging.getLogger(__name__)

_LOCAL_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def _local_embeddings():
    from langchain_community.embeddings import HuggingFaceEmbeddings
    return HuggingFaceEmbeddings(
        model_name=_LOCAL_MODEL,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )


@lru_cache(maxsize=1)
def get_embeddings():
    """Return cached embeddings instance."""
    settings = get_settings()

    if settings.embedding_provider == "openai" and settings.openai_api_key:
        logger.info("Using OpenAI embeddings: %s", settings.embedding_model)
        try:
            from langchain_openai import OpenAIEmbeddings
            return OpenAIEmbeddings(
                model=settings.embedding_model,
                openai_api_key=settings.openai_api_key,
            )
        except Exception as exc:
            logger.warning("OpenAI embeddings failed, falling back to local: %s", exc)

    logger.info("Using local HuggingFace embeddings: %s", _LOCAL_MODEL)
    return _local_embeddings()
