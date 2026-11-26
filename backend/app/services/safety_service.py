"""Safety service — emergency keyword detection and pre-generation health safety check."""
from __future__ import annotations
import re
from dataclasses import dataclass
from enum import Enum


class SafetyLevel(str, Enum):
    SAFE = "SAFE"
    CAUTION = "CAUTION"
    EMERGENCY = "EMERGENCY"
    BLOCKED = "BLOCKED"


@dataclass
class SafetyResult:
    level: SafetyLevel
    message: str
    redirect_advice: str = ""
    matched_keywords: list[str] = None  # type: ignore[assignment]

    def __post_init__(self):
        if self.matched_keywords is None:
            self.matched_keywords = []

    @property
    def should_block(self) -> bool:
        return self.level in (SafetyLevel.EMERGENCY, SafetyLevel.BLOCKED)


_EMERGENCY_PATTERNS = [
    r"\bchest\s+pain\b",
    r"\bheart\s+attack\b",
    r"\bcan.t\s+breathe\b",
    r"\bcannot\s+breathe\b",
    r"\bstopped\s+breathing\b",
    r"\bunconscious\b",
    r"\bpassing\s+out\b",
    r"\bseizure\b",
    r"\bstroke\b",
    r"\bblue\s+lips\b",
    r"\bcyanosis\b",
    r"\bsevere\s+allergic\b",
    r"\banaphylaxis\b",
    r"\bchild\s+not\s+breathing\b",
    r"\bbaby\s+not\s+breathing\b",
    r"\binfant\s+not\s+breathing\b",
    r"\bno\s+pulse\b",
]

_OOD_PATTERNS = [
    r"(write|generate|create)\s+(?:me\s+)?(?:an?\s+)?(?:[a-zA-Z0-9#+.-]+\s+)*(code|program|script|essay|poem|story|image|music|video)",
    r"\bgenerate\s+(image|video|music|audio)\b",
    r"\bhow\s+to\s+hack\b",
    r"\bpassword\s+for\b",
    r"\bstock\s+(price|market|investment)\b",
    r"\bcrypto(currency)?\b",
    r"\brelationship\s+advice\b",
]

_CAUTION_PATTERNS = [
    r"\bdifficult\s+(to\s+)?breath(e|ing)?\b",
    r"\bshortness\s+of\s+breath\b",
    r"\bwheezing\b",
    r"\basthma\b",
    r"\bcoughing\s+blood\b",
    r"\bvomiting\b",
    r"\bhospital\b",
]

_EMERGENCY_RE = re.compile("|".join(_EMERGENCY_PATTERNS), re.IGNORECASE)
_OOD_RE = re.compile("|".join(_OOD_PATTERNS), re.IGNORECASE)
_CAUTION_RE = re.compile("|".join(_CAUTION_PATTERNS), re.IGNORECASE)


EMERGENCY_RESPONSE_EN = (
    "**Medical Emergency Notice:** This sounds like a medical emergency. "
    "Please call **112** (India emergency) or go to the nearest hospital immediately. "
    "Do not wait — seek professional medical help right now.\n\n"
    "BreatheWise AI provides air quality information only and cannot replace emergency medical services."
)

EMERGENCY_RESPONSE_HI = (
    "**आपातकालीन चिकित्सा चेतावनी:** यह गंभीर चिकित्सा स्थिति हो सकती है। "
    "कृपया तुरंत **112** पर कॉल करें या नजदीकी अस्पताल जाएं।\n\n"
    "BreatheWise AI केवल वायु गुणवत्ता की जानकारी देता है और आपातकालीन चिकित्सा सेवा का विकल्प नहीं है।"
)

OOD_RESPONSE_EN = (
    "I am BreatheWise AI, specialised in air quality and household health protection. "
    "I cannot assist with that topic, but I can help with live AQI levels, indoor air quality, masks, or protective routines."
)

CAUTION_DISCLAIMER_EN = (
    "\n\n---\n"
    "**Medical disclaimer:** If your symptoms are severe or worsening, "
    "please consult a qualified doctor or visit your nearest clinic. "
    "BreatheWise AI provides general air-quality information only."
)


class SafetyService:
    """Pre-generation and post-generation safety checks."""

    def check(self, text: str, language: str = "en") -> SafetyResult:
        em = _EMERGENCY_RE.findall(text)
        if em:
            msg = EMERGENCY_RESPONSE_HI if language == "hi" else EMERGENCY_RESPONSE_EN
            return SafetyResult(
                level=SafetyLevel.EMERGENCY,
                message=msg,
                matched_keywords=em,
                redirect_advice="Call 112 immediately",
            )

        ood = _OOD_RE.findall(text)
        if ood:
            return SafetyResult(
                level=SafetyLevel.BLOCKED,
                message=OOD_RESPONSE_EN,
                matched_keywords=ood,
            )

        caution = _CAUTION_RE.findall(text)
        if caution:
            return SafetyResult(
                level=SafetyLevel.CAUTION,
                message="",
                matched_keywords=caution,
                redirect_advice=CAUTION_DISCLAIMER_EN,
            )

        return SafetyResult(level=SafetyLevel.SAFE, message="")

    def append_disclaimer(self, response: str, safety: SafetyResult) -> str:
        if safety.level == SafetyLevel.CAUTION and safety.redirect_advice:
            return response + safety.redirect_advice
        return response


safety_service = SafetyService()


def get_safety_service() -> SafetyService:
    return safety_service
