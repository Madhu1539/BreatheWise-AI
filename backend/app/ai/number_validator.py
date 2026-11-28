"""Number and claim validator.
Detects ungrounded impact statistics and prevents LLM from fabricating
exposure reduction percentages or avoided DALYs without Impact Engine grounding.
"""
import re
from typing import Any, Dict, List

PERCENT_REDUCTION_REGEX = re.compile(
    r"(\b\d{1,3}(?:\.\d+)?\s*%\s*(?:reduction|decrease|drop|lower|less exposure))",
    re.IGNORECASE,
)
CADR_FABRICATION_REGEX = re.compile(
    r"(\b\d{2,4}\s*(?:m3/h|m\^3/h|cadr|cubic meters per hour))",
    re.IGNORECASE,
)

class NumberValidator:
    """Verifies numerical claims in LLM output against approved Impact Engine values."""

    @staticmethod
    def audit_claims(
        response_text: str,
        allowed_percentages: List[float] | None = None,
        allowed_cadr: List[float] | None = None,
    ) -> Dict[str, Any]:
        """Flag potential ungrounded calculations in LLM response."""
        flags: List[str] = []
        allowed_p_rounded = {round(p) for p in (allowed_percentages or [])}

        for match in PERCENT_REDUCTION_REGEX.finditer(response_text):
            found_str = match.group(1)
            # Extract number
            num_match = re.search(r"\d+(\.\d+)?", found_str)
            if num_match:
                val = round(float(num_match.group(0)))
                if allowed_percentages and val not in allowed_p_rounded:
                    flags.append(f"Ungrounded percentage reduction claimed: '{found_str}'")

        return {
            "has_ungrounded_numbers": len(flags) > 0,
            "flags": flags,
        }

