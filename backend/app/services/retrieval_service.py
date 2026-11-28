"""Hybrid retrieval service: BM25 keyword + pgvector cosine similarity + metadata filter."""
from __future__ import annotations

import math
import re
from collections import Counter
from datetime import date, timedelta
from typing import List, Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class RetrievalService:
    """
    Hybrid retrieval over guidance_chunks JOIN guidance_documents.
      1. Run pgvector cosine similarity search (top-k=20)
      2. BM25 score over chunk.content
      3. Combine scores: hybrid_score = 0.6 * vector_score + 0.4 * bm25_score
      4. Return top-k=5 chunks with authoritative citations
    """

    VECTOR_WEIGHT: float = 0.6
    BM25_WEIGHT: float = 0.4
    TOP_K_VECTOR: int = 20
    TOP_K_FINAL: int = 5

    async def retrieve(
        self,
        query: str,
        db: AsyncSession,
        query_embedding: List[float],
        language: str = "en",
        topic_filter: Optional[str] = None,
        min_freshness_days: int = 3650,
    ) -> List[dict]:
        """Return top-5 guidance chunks most relevant to query."""
        vector_results = await self._vector_search(
            db, query_embedding, language, topic_filter, min_freshness_days
        )
        if not vector_results:
            return []

        query_tokens = self._tokenize(query)
        corpus = [r["content"] for r in vector_results]
        bm25_scores = self._bm25(query_tokens, corpus)

        max_v = max((float(r["cosine_similarity"] or 0) for r in vector_results), default=1.0) or 1.0
        max_b = max(bm25_scores) if bm25_scores else 1.0
        scored = []
        for i, row in enumerate(vector_results):
            v_norm = float(row["cosine_similarity"] or 0) / max_v
            b_norm = (bm25_scores[i] / max_b) if max_b > 0 else 0.0
            hybrid = self.VECTOR_WEIGHT * v_norm + self.BM25_WEIGHT * b_norm
            scored.append({**dict(row), "hybrid_score": hybrid, "bm25_score": bm25_scores[i]})

        scored.sort(key=lambda x: x["hybrid_score"], reverse=True)
        return scored[: self.TOP_K_FINAL]

    async def _vector_search(
        self,
        db: AsyncSession,
        embedding: List[float],
        language: str,
        topic_filter: Optional[str],
        min_freshness_days: int,
    ) -> list:
        vec_literal = "[" + ",".join(str(v) for v in embedding) + "]"
        cutoff_date = date.today() - timedelta(days=int(min_freshness_days))
        base_q = """
            SELECT
                gc.id,
                gc.chunk_index,
                gc.content,
                gc.section_title,
                gc.tags,
                gd.document_type AS topic,
                gd.language,
                gd.source_name,
                gd.source_url,
                gd.effective_from AS published_date,
                gd.title AS doc_title,
                1 - (gc.embedding <=> CAST(:embedding AS vector)) AS cosine_similarity
            FROM guidance_chunks gc
            JOIN guidance_documents gd ON gc.document_id = gd.id
            WHERE gd.language = :lang
              AND gd.status = 'active'
              AND gc.embedding IS NOT NULL
              AND (CAST(:topic AS varchar) IS NULL OR gd.document_type = :topic)
              AND (gd.effective_until IS NULL OR gd.effective_until >= CURRENT_DATE)
              AND (gd.effective_from IS NULL OR gd.effective_from >= :cutoff)
            ORDER BY gc.embedding <=> CAST(:embedding AS vector)
            LIMIT :limit
        """
        result = await db.execute(
            text(base_q),
            {
                "embedding": vec_literal,
                "lang": language,
                "topic": topic_filter,
                "cutoff": cutoff_date,
                "limit": self.TOP_K_VECTOR,
            },
        )
        return result.mappings().all()

    @staticmethod
    def _tokenize(text_: str) -> List[str]:
        return re.findall(r"\b[a-zA-Z]{2,}\b", text_.lower())

    @staticmethod
    def _bm25(
        query_tokens: List[str],
        corpus: List[str],
        k1: float = 1.5,
        b: float = 0.75,
    ) -> List[float]:
        """Okapi BM25 scoring."""
        tokenised_corpus = [re.findall(r"\b[a-zA-Z]{2,}\b", doc.lower()) for doc in corpus]
        n = len(tokenised_corpus)
        if n == 0:
            return []
        avg_dl = sum(len(d) for d in tokenised_corpus) / n
        if avg_dl == 0:
            return [0.0] * n

        unique_terms = set(query_tokens)
        doc_sets = [set(d) for d in tokenised_corpus]
        df_map = {term: sum(1 for ds in doc_sets if term in ds) for term in unique_terms}

        scores = []
        for doc_tokens in tokenised_corpus:
            dl = len(doc_tokens)
            tf_map = Counter(doc_tokens)
            score = 0.0
            for term in unique_terms:
                tf = tf_map.get(term, 0)
                df = df_map[term]
                if df == 0:
                    continue
                idf = math.log((n - df + 0.5) / (df + 0.5) + 1)
                numer = tf * (k1 + 1)
                denom = tf + k1 * (1 - b + b * dl / avg_dl)
                score += idf * numer / denom
            scores.append(score)
        return scores


retrieval_service = RetrievalService()


def get_retrieval_service() -> RetrievalService:
    return retrieval_service
