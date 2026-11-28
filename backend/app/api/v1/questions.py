"""
AI Assistant endpoint - SSE streaming with RAG.

Flow:
  POST /questions        -> validate -> safety check -> store -> return question_id
  GET  /questions/stream -> retrieve chunks -> rerank -> LLM stream -> SSE
"""

import asyncio
import json
import logging
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.intent_router import intent_router
from app.ai.llm_service import get_llm_service
from app.ai.prompts.daily_decision_prompt_v1 import build_air_quality_qa_prompt
from app.db.base import get_db
from app.repositories.air_repository import AirRepository
from app.security.auth import get_current_user
from app.security.rate_limiter import RATE_LIMITS, limiter
from app.services.reranker_service import reranker_service
from app.services.retrieval_service import retrieval_service
from app.services.safety_service import SafetyLevel, safety_service

router = APIRouter(prefix="/questions", tags=["AI Assistant"])
logger = logging.getLogger(__name__)

# Bounded in-memory question handoff store (evicts oldest entries beyond cap)
_MAX_QUESTION_STORE = 500
_question_store: dict[str, dict] = {}


def _store_question(question_id: str, entry: dict) -> None:
    if len(_question_store) >= _MAX_QUESTION_STORE:
        oldest_key = next(iter(_question_store))
        _question_store.pop(oldest_key, None)
    _question_store[question_id] = entry


class QuestionRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000)
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    language: str = Field(default="en", pattern="^(en|hi)$")
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)


class QuestionResponse(BaseModel):
    question_id: str
    session_id: str
    status: str
    safety_level: str


@router.post("", response_model=QuestionResponse, status_code=202)
@limiter.limit(RATE_LIMITS["questions"])
async def submit_question(
    request: Request,
    body: QuestionRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Submit a question. Returns question_id; stream answer via GET /questions/stream."""
    safety = safety_service.check(body.question, language=body.language)

    question_id = str(uuid.uuid4())
    _store_question(
        question_id,
        {
            "question_id": question_id,
            "question": body.question,
            "session_id": body.session_id,
            "user_id": str(current_user.id),
            "language": body.language,
            "lat": body.lat,
            "lon": body.lon,
            "safety_level": safety.level,
            "safety_message": safety.message,
            "safety_disclaimer": safety.redirect_advice,
            "created_at": datetime.now(UTC).isoformat(),
        },
    )

    try:
        await db.execute(
            text("""
                INSERT INTO user_questions (id, user_id, session_id, question_text, language, safety_level, lat, lon, created_at)
                VALUES (:id, :uid, :sid, :q, :lang, :sl, :lat, :lon, now())
            """),
            {
                "id": question_id,
                "uid": current_user.id,
                "sid": body.session_id,
                "q": body.question,
                "lang": body.language,
                "sl": safety.level.value,
                "lat": body.lat,
                "lon": body.lon,
            },
        )
        await db.commit()
    except Exception as exc:
        logger.warning("Could not persist question to DB: %s", exc)

    return QuestionResponse(
        question_id=question_id,
        session_id=body.session_id,
        status="queued",
        safety_level=safety.level.value,
    )


@router.get("/stream")
async def stream_answer(
    question_id: str = Query(...),
    session_id: str = Query(...),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """SSE stream endpoint. Streams answer tokens for a submitted question."""
    q_data = _question_store.get(question_id)
    if (
        not q_data
        or q_data["user_id"] != str(current_user.id)
        or q_data.get("session_id") != session_id
    ):
        raise HTTPException(status_code=404, detail="Question not found")

    return StreamingResponse(
        _stream_generator(q_data, db),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


async def _retrieve_grounded_chunks(
    question: str, language: str, db: AsyncSession, llm
) -> list[dict]:
    """Fetch and rerank guidance chunks when the guidance corpus is populated."""
    try:
        has_chunks_r = await db.execute(text("SELECT 1 FROM guidance_chunks LIMIT 1"))
        if has_chunks_r.first() is None:
            return []
        query_embedding = await llm.embed(question)
        chunks = await retrieval_service.retrieve(
            query=question,
            db=db,
            query_embedding=query_embedding,
            language=language,
        )
        return reranker_service.rerank(question, chunks)
    except Exception as exc:
        logger.warning("RAG retrieval failed: %s - continuing without context", exc)
        await db.rollback()
        return []


async def _load_aqi_context(q_data: dict, db: AsyncSession) -> str | None:
    """Load formatted live local AQI context when coordinates are attached."""
    lat = q_data.get("lat")
    lon = q_data.get("lon")
    if lat is None or lon is None:
        return None
    try:
        air_res = await AirRepository(db).get_latest_reading_for_location(float(lat), float(lon))
        if not air_res:
            return None
        station, reading = air_res
        return (
            f"Station: {station.get('name', 'Local monitoring station')} | "
            f"NAQI: {reading.get('naqi')} ({reading.get('naqi_category', 'N/A')}) | "
            f"PM2.5: {reading.get('pm25')} µg/m³ | PM10: {reading.get('pm10')} µg/m³"
        )
    except Exception as exc:
        logger.warning("AQI context lookup failed: %s", exc)
        return None


async def _stream_generator(q_data: dict, db: AsyncSession) -> AsyncIterator[str]:
    """Core streaming logic: safety -> live AQI / RAG -> LLM stream."""
    safety_level = SafetyLevel(q_data["safety_level"])
    question = q_data["question"]
    language = q_data.get("language", "en")

    if safety_level in (SafetyLevel.EMERGENCY, SafetyLevel.BLOCKED):
        message = q_data["safety_message"]
        for word in message.split():
            yield f"data: {json.dumps({'type': 'token', 'content': word + ' '})}\n\n"
            await asyncio.sleep(0.02)
        yield "data: [DONE]\n\n"
        return

    llm = get_llm_service()
    chunks = await _retrieve_grounded_chunks(question, language, db, llm)
    context_snippets = [c["content"] for c in chunks[:5]]
    aqi_context = await _load_aqi_context(q_data, db)

    intent = await intent_router.classify(question)
    citations = [
        {"title": c.get("doc_title", ""), "url": c.get("source_url", "")}
        for c in chunks[:5]
        if c.get("source_url")
    ]

    prompt = build_air_quality_qa_prompt(
        question=question,
        intent=intent.value,
        context_chunks=context_snippets,
        language=language,
        aqi_context=aqi_context,
    )

    full_response = ""
    try:
        async for token in llm.stream(prompt, max_tokens=2048):
            full_response += token
            yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"

        if safety_level == SafetyLevel.CAUTION and q_data.get("safety_disclaimer"):
            disclaimer = "\n\n" + q_data["safety_disclaimer"]
            full_response += disclaimer
            yield f"data: {json.dumps({'type': 'token', 'content': disclaimer})}\n\n"

        citation_labels = [c["title"] or c["url"] for c in citations if c["title"] or c["url"]]
        if citation_labels:
            yield f"data: {json.dumps({'type': 'citations', 'citations': citation_labels})}\n\n"

    except Exception as exc:
        logger.error("LLM streaming error: %s", exc)
        fallback = "I encountered an error generating a response. Please try again."
        yield f"data: {json.dumps({'type': 'token', 'content': fallback})}\n\n"

    yield "data: [DONE]\n\n"

    try:
        await db.execute(
            text("""
                UPDATE user_questions
                SET response_text = :resp, responded_at = now()
                WHERE id = :qid
            """),
            {"resp": full_response[:5000], "qid": q_data.get("question_id")},
        )
        await db.commit()
    except Exception as exc:
        logger.warning("Could not persist streamed response: %s", exc)


@router.get("/history")
async def get_history(
    session_id: str | None = Query(default=None),
    limit: int = Query(default=20, le=100),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return past questions and answers for the current user."""
    result = await db.execute(
        text("""
            SELECT id, session_id, question_text, response_text, language,
                   safety_level, created_at, responded_at
            FROM   user_questions
            WHERE  user_id = :uid
              AND  (:sid IS NULL OR session_id = :sid)
            ORDER  BY created_at DESC
            LIMIT  :limit
        """),
        {"uid": current_user.id, "sid": session_id, "limit": limit},
    )
    rows = [dict(r) for r in result.mappings().all()]
    return {"history": rows, "total": len(rows)}
