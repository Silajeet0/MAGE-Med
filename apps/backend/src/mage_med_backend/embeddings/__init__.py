"""Patient/reference embedding application boundary."""

from mage_med_contracts.embeddings import EmbeddingModelSpec
from mage_med_retrieval.embedding import SentenceTransformerProvider

from mage_med_backend.config import Settings


def create_embedding_provider(settings: Settings) -> SentenceTransformerProvider:
    return SentenceTransformerProvider(
        EmbeddingModelSpec(
            model_id=settings.embedding_model_id,
            revision=settings.embedding_model_revision,
            license=settings.embedding_model_license,
            dimensions=settings.embedding_dimensions,
            max_sequence_tokens=settings.embedding_max_sequence_tokens,
        ),
        settings.embedding_cache_root,
        batch_size=settings.embedding_batch_size,
        cpu_threads=settings.embedding_cpu_threads,
    )
