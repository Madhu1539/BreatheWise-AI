"""Two-stage intent router. Spec Section 73.3."""

from __future__ import annotations

import re
from enum import StrEnum

import structlog

from app.ai.llm_service import get_llm_provider
from app.ai.providers.base import LLMMessage

logger = structlog.get_logger(__name__)


class IntentType(StrEnum):
    A_REAL_TIME_AQI = "REAL_TIME_AQI"
    B_FORECAST = "FORECAST"
    C_HEALTH_CONCERN = "HEALTH_CONCERN"
    D_INDOOR = "INDOOR"
    E_SUSTAINABLE = "SUSTAINABLE"
    F_MYTH_BUST = "MYTH_BUST"
    G_COMMUNITY = "COMMUNITY"
    H_OUT_OF_SCOPE = "OUT_OF_SCOPE"
    SAFETY_EMERGENCY = "SAFETY_EMERGENCY"


Intent = IntentType
IntentCategory = IntentType

EMERGENCY_KW = [
    "cant breathe",
    "cannot breathe",
    "difficulty breathing",
    "chest pain",
    "choking",
    "unconscious",
    "emergency",
    "call ambulance",
    "hospital",
    "shortness of breath",
    "fainting",
    "saans nahi",
    "saans lene mein",
    "seene mein dard",
    "behosh",
    "ambulance",
    "aspatal",
]
OFF_TOPIC = [r"\bcricket\b", r"\bbolly\b", r"\brecipe\b", r"\bstock market\b", r"\bcrypto\b"]

KEYWORD_RULES: list[tuple[list[str], IntentType]] = [
    (
        [
            "indoor",
            "purifier",
            "hepa",
            "window",
            "ventilation",
            "kitchen",
            "cooking",
            "room",
            "home air",
        ],
        IntentType.D_INDOOR,
    ),
    (
        [
            "asthma",
            "child",
            "children",
            "elderly",
            "pregnant",
            "pregnancy",
            "health",
            "mask",
            "n95",
            "exercise",
            "jog",
            "run",
            "walk",
            "outside",
            "outdoors",
            "pm2.5",
            "pm10",
            "lung",
            "breathe",
        ],
        IntentType.C_HEALTH_CONCERN,
    ),
    (["forecast", "tomorrow", "week", "later", "evening", "morning"], IntentType.B_FORECAST),
    (["aqi", "naqi", "current", "pollution", "air quality", "today"], IntentType.A_REAL_TIME_AQI),
    (
        ["commute", "metro", "bus", "car", "cycle", "ev", "emission", "sustainable"],
        IntentType.E_SUSTAINABLE,
    ),
    (
        ["community", "neighborhood", "neighbourhood", "school", "burn", "burning", "report"],
        IntentType.G_COMMUNITY,
    ),
]

CLASSIFY_PROMPT = """Classify this air quality assistant query into one of:
REAL_TIME_AQI, FORECAST, HEALTH_CONCERN, INDOOR, SUSTAINABLE, MYTH_BUST, COMMUNITY, OUT_OF_SCOPE
Reply with ONLY the category name.
Query: {q}"""

INTENT_MAP = {
    "REAL_TIME_AQI": IntentType.A_REAL_TIME_AQI,
    "FORECAST": IntentType.B_FORECAST,
    "HEALTH_CONCERN": IntentType.C_HEALTH_CONCERN,
    "INDOOR": IntentType.D_INDOOR,
    "SUSTAINABLE": IntentType.E_SUSTAINABLE,
    "MYTH_BUST": IntentType.F_MYTH_BUST,
    "COMMUNITY": IntentType.G_COMMUNITY,
    "OUT_OF_SCOPE": IntentType.H_OUT_OF_SCOPE,
}


async def classify_intent(question: str) -> IntentType:
    ql = question.lower()
    if any(kw in ql for kw in EMERGENCY_KW):
        return IntentType.SAFETY_EMERGENCY
    if any(re.search(p, ql) for p in OFF_TOPIC):
        return IntentType.H_OUT_OF_SCOPE
    for keywords, intent_type in KEYWORD_RULES:
        if any(kw in ql for kw in keywords):
            return intent_type
    try:
        llm = get_llm_provider()
        r = await llm.complete(
            [LLMMessage(role="user", content=CLASSIFY_PROMPT.format(q=question))],
            temperature=0.0,
            max_tokens=20,
        )
        return INTENT_MAP.get(r.content.strip().upper(), IntentType.A_REAL_TIME_AQI)
    except Exception as e:
        logger.error("intent_classify_failed", error=str(e))
        return IntentType.A_REAL_TIME_AQI


class IntentRouter:
    async def classify(self, question: str) -> IntentType:
        return await classify_intent(question)


intent_router = IntentRouter()


def get_intent_router() -> IntentRouter:
    return intent_router
