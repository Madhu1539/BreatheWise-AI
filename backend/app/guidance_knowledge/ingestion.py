"""Guidance knowledge ingestion pipeline — aligned with guidance_documents & guidance_chunks schema."""

from __future__ import annotations

import hashlib
import logging
import uuid
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm_service import get_llm_service
from app.guidance_knowledge.parser import DocumentParser

logger = logging.getLogger(__name__)


@dataclass
class IngestionResult:
    source_path: str
    chunks_created: int
    chunks_updated: int
    chunks_skipped: int
    errors: list[str]


class GuidanceIngestionPipeline:
    """Ingests authoritative knowledge documents into guidance_documents + guidance_chunks."""

    def __init__(self):
        self._parser = DocumentParser()

    async def ingest_text(
        self,
        db: AsyncSession,
        content: str,
        topic: str = "guideline",
        language: str = "en",
        source_url: str | None = None,
        doc_title: str | None = None,
        source_name: str = "CPCB / WHO",
        tags: list[str] | None = None,
    ) -> IngestionResult:
        """Upsert guidance_documents row and insert embedded chunks into guidance_chunks."""
        title = doc_title or "Air Quality Guidance"
        content_hash = hashlib.sha256(f"{title}:{content}".encode()).hexdigest()
        result = IngestionResult(
            source_path=f"inline:{title}",
            chunks_created=0,
            chunks_updated=0,
            chunks_skipped=0,
            errors=[],
        )

        existing = await db.execute(
            text("SELECT id FROM guidance_documents WHERE content_hash = :h LIMIT 1"),
            {"h": content_hash},
        )
        if existing.first():
            result.chunks_skipped = 1
            return result

        doc_id = str(uuid.uuid4())
        doc_type = (
            topic
            if topic in ("guideline", "myth_bust", "advisory", "research_summary")
            else "guideline"
        )
        await db.execute(
            text(
                """
                INSERT INTO guidance_documents (
                    id, title, source_name, source_url, document_type,
                    language, effective_from, status, content_hash
                )
                VALUES (:id, :title, :sname, :url, :dtype, :lang, :eff, 'active', :chash)
                """
            ),
            {
                "id": doc_id,
                "title": title,
                "sname": source_name,
                "url": source_url,
                "dtype": doc_type,
                "lang": language,
                "eff": date.today(),
                "chash": content_hash,
            },
        )

        chunks = self._parser.chunk_text(content)
        llm = get_llm_service()
        for i, chunk in enumerate(chunks):
            try:
                embedding = await llm.embed(chunk.content)
                vec_literal = "[" + ",".join(str(v) for v in embedding) + "]"
                await db.execute(
                    text(
                        """
                        INSERT INTO guidance_chunks (
                            id, document_id, chunk_index, content,
                            token_count, section_title, tags, embedding
                        )
                        VALUES (
                            :id, :did, :idx, :content,
                            :tc, :sec, :tags, CAST(:emb AS vector)
                        )
                        """
                    ),
                    {
                        "id": str(uuid.uuid4()),
                        "did": doc_id,
                        "idx": i,
                        "content": chunk.content,
                        "tc": max(1, len(chunk.content.split())),
                        "sec": title,
                        "tags": tags or [doc_type],
                        "emb": vec_literal,
                    },
                )
                result.chunks_created += 1
            except Exception as exc:
                logger.error("Chunk %d ingestion failed: %s", i, exc)
                result.errors.append(f"Chunk {i}: {exc}")

        await db.commit()
        return result

    async def ingest_file(
        self,
        db: AsyncSession,
        file_path: str | Path,
        topic: str = "guideline",
        language: str = "en",
        source_url: str | None = None,
        doc_title: str | None = None,
    ) -> IngestionResult:
        path = Path(file_path)
        return await self.ingest_text(
            db=db,
            content=path.read_text(encoding="utf-8"),
            topic=topic,
            language=language,
            source_url=source_url,
            doc_title=doc_title or path.stem,
        )


ingestion_pipeline = GuidanceIngestionPipeline()
