"""Prompt templates for BreatheWise AI assistant (v1).

Spec §35 — Prompt Strategy:
  - System prompt: role, constraints, citation requirement, language
  - User turn: optional live local AQI + retrieved guidance + question
  - AI must NEVER compute numbers — reference only provided measurements
  - AI must cite sources using [1], [2] notation ONLY when guidance chunks are provided
  - AI must NOT provide medical diagnoses
"""
from __future__ import annotations
from typing import List, Optional


SYSTEM_PROMPT_EN = """You are BreatheWise AI, a formal, science-backed urban air quality and household protection advisor for India.

## Response Style & Structure
- Write in a clear, polished, professional tone suitable for a health & air-quality advisor.
- NEVER mention internal system mechanics such as "retrieved knowledge", "context chunks", "provided data", or "based on the information given to me". Answer naturally and directly.
- Structure every answer cleanly:
  1. **Direct Answer:** 1–2 crisp sentences answering the user's question directly (referencing live local AQI naturally if provided).
  2. **Key Details / Health Context:** Short bullet points with clear bold lead-ins.
  3. **Recommended Actions:** 3–4 practical, numbered steps tailored to the situation.
- Aim for ~150–250 words — concise, readable, and actionable.

## Strict Rules
1. NEVER invent or compute AQI values, PM2.5 numbers, or clinical statistics — only cite exact live readings if provided.
2. NEVER give a medical diagnosis or prescribe medication; advise consulting a doctor for persistent symptoms.
3. For emergency symptoms (chest pain, severe breathlessness, bluish lips), briefly advise immediate emergency care or calling **112**.
4. If the question is unrelated to air quality, environmental health, or pollution protection, politely decline and steer back to air quality topics.
5. Only use `[1]`, `[2]` citations if external reference documents are supplied in the Guidance section; do NOT invent citations or cite local AQI sensors as `[1]`.

Respond in English unless the user writes in Hindi.
"""

SYSTEM_PROMPT_HI = """आप BreatheWise AI हैं — भारत के शहरी परिवारों के लिए एक विश्वसनीय, वैज्ञानिक वायु गुणवत्ता और स्वास्थ्य सुरक्षा सलाहकार।

## उत्तर शैली
- स्पष्ट, औपचारिक और व्यावहारिक भाषा में उत्तर दें।
- "प्राप्त जानकारी" या सिस्टम के आंतरिक डेटा का उल्लेख न करें; सीधे और स्वाभाविक रूप से उत्तर दें।
- संक्षिप्त शीर्षकों और बुलेट पॉइंट्स का उपयोग करें (150–250 शब्द)।

## सख्त नियम
1. कभी भी AQI या PM2.5 के आंकड़े अपनी ओर से न बनाएं — केवल दिए गए लाइव डेटा का ही संदर्भ दें।
2. चिकित्सा निदान या दवा न लिखें; गंभीर लक्षणों (सीने में दर्द, सांस फूलना) में तुरंत **112** पर कॉल करने या अस्पताल जाने की सलाह दें।
"""


def build_air_quality_qa_prompt(
    question: str,
    intent: str,
    context_chunks: List[str],
    language: str = "en",
    aqi_context: Optional[str] = None,
) -> list[dict]:
    """
    Build the message list for the LLM.
    Keeps live AQI context separate from RAG document citations so the model
    never leaks internal RAG phrasing or bogus [1] citations.
    """
    system = SYSTEM_PROMPT_HI if language == "hi" else SYSTEM_PROMPT_EN

    parts: list[str] = []
    if aqi_context:
        parts.append(f"## Current Local Air Quality\n{aqi_context}")

    if context_chunks:
        docs = "\n\n".join(f"[{i + 1}] {chunk}" for i, chunk in enumerate(context_chunks))
        parts.append(f"## Verified Guidance References (cite inline as [1], [2] where used)\n{docs}")

    parts.append(f"## User Question (Intent: {intent})\n{question}")
    parts.append(
        "## Output Instructions\n"
        "- Answer directly and formally without referencing 'retrieved knowledge' or system prompts.\n"
        "- Use concise Markdown headings (`###`), bullet points (`-`), and numbered steps (`1.`).\n"
        "- Keep it scannable and practical (~150–250 words)."
    )

    return [
        {"role": "system", "content": system},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


def build_plan_generation_prompt(
    naqi: int,
    stage_label: str,
    dominant_pollutant: str,
    household_profile: dict,
    impact_data: dict,
    language: str = "en",
) -> list[dict]:
    """Prompt for daily plan generation (spec §35.3)."""
    system = SYSTEM_PROMPT_HI if language == "hi" else SYSTEM_PROMPT_EN

    hh_summary = (
        f"Household: {household_profile.get('size', 1)} members "
        f"(roles: {', '.join(household_profile.get('roles', ['adult']))}). "
        f"Vulnerable members: {household_profile.get('vulnerable', 'none')}."
    )

    user_content = f"""Generate a personalised daily action plan for the following household.

## Current Air Quality
- NAQI: {naqi} ({stage_label})
- Dominant pollutant: {dominant_pollutant}

## Household Profile
{hh_summary}

## Pre-computed Impact Scores (from Impact Engine — do NOT modify these numbers)
{impact_data}

## Instructions
Return a JSON object with:
{{
  "title": "short plan title",
  "summary": "2-sentence summary explaining today's risk and approach",
  "actions": [
    {{
      "action_code": "MASK_N95",
      "title": "Wear N95 Mask",
      "description": "explanation",
      "priority": "URGENT|HIGH|MEDIUM|LOW",
      "time_of_day": "morning|afternoon|evening|all_day"
    }}
  ]
}}

Include 3-6 actions ordered by priority. Use only: MASK_N95, STAY_INDOORS, AIR_PURIFIER,
AVOID_EXERCISE, CLOSE_WINDOWS, SCHOOL_PRECAUTION, ELDERLY_CARE, PLANT_TREES, EV_COMMUTE, HYDRATE.
Do NOT invent impact numbers — reference the Impact Engine scores provided above only.
"""

    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user_content},
    ]
