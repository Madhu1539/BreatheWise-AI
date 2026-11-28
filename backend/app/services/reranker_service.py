"""Cross-encoder reranker using sentence-transformers ms-marco-MiniLM-L-6-v2.

Falls back to hybrid score ordering when the model is unavailable (CPU-only or not installed).
"""
from __future__ import annotations

import logging
from typing import List

logger = logging.getLogger(__name__)
_model = None
_model_loaded = False


def _load_model():
    global _model, _model_loaded
    if _model_loaded:
        return _model
    try:
        from sentence_transformers import CrossEncoder  # type: ignore
        _model = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2", max_length=512)
        logger.info("Cross-encoder reranker loaded")
    except Exception as exc:
        logger.warning("Cross-encoder not available (%s), using hybrid fallback", exc)
        _model = None
    _model_loaded = True
    return _model


class RerankerService:
    """
    Reranks retrieved chunks using a cross-encoder.
    Falls back gracefully to hybrid_score ordering.
    """

    def rerank(self, query: str, chunks: List[dict]) -> List[dict]:
        """Return chunks sorted by cross-encoder relevance score (desc)."""
        if not chunks:
            return chunks
        model = _load_model()
        if model is None:
            # Fallback: sort by hybrid_score
            return sorted(chunks, key=lambda c: c.get("hybrid_score", 0), reverse=True)
        try:
            pairs = [(query, c["content"]) for c in chunks]
            scores = model.predict(pairs)
            ranked = sorted(
                zip(scores, chunks), key=lambda x: x[0], reverse=True
            )
            return [{"cross_encoder_score": float(s), **c} for s, c in ranked]
        except Exception as exc:
            logger.warning("Reranking failed (%s), using hybrid fallback", exc)
            return sorted(chunks, key=lambda c: c.get("hybrid_score", 0), reverse=True)


reranker_service = RerankerService()

def get_reranker_service() -> RerankerService:
    return reranker_service

