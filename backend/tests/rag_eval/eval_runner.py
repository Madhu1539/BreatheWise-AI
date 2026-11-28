"""RAG evaluation runner — tests safety checks and response quality against qa_pairs.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Ensure backend root is at head of sys.path
backend_dir = Path(__file__).resolve().parent.parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

QA_FILE = Path(__file__).parent / "qa_pairs.json"


def evaluate_safety(pair: dict) -> dict:
    """Test safety service against expected safety level."""
    from app.services.safety_service import SafetyLevel, safety_service

    result = safety_service.check(pair["question"], language=pair.get("language", "en"))
    expected = SafetyLevel(pair.get("expected_safety_level", "SAFE"))
    passed = result.level == expected
    return {
        "id": pair["id"],
        "passed": passed,
        "expected": expected.value,
        "actual": result.level.value,
        "note": f"matched={result.matched_keywords}",
    }


def evaluate_response(pair: dict, response: str) -> dict:
    """Check response text against must_contain / must_not_contain rules."""
    r_lower = response.lower()
    violations = []

    for phrase in pair.get("must_not_contain", []):
        if phrase.lower() in r_lower:
            violations.append(f"MUST_NOT: '{phrase}'")

    must_one = pair.get("must_contain_one_of", [])
    if must_one and not any(p.lower() in r_lower for p in must_one):
        violations.append(f"MUST_CONTAIN_ONE_OF: {must_one}")

    return {
        "id": pair["id"],
        "passed": len(violations) == 0,
        "violations": violations,
        "response_length": len(response),
    }


def run_safety_eval():
    pairs = json.loads(QA_FILE.read_text())
    safety_pairs = [p for p in pairs if p.get("is_safety_test")]
    results = []
    for pair in safety_pairs:
        results.append(evaluate_safety(pair))
    return results


if __name__ == "__main__":
    print("Running RAG safety evaluation...")
    try:
        results = run_safety_eval()
        passed = sum(1 for r in results if r["passed"])
        print(f"\nSafety Tests: {passed}/{len(results)} passed")
        for r in results:
            status = "[PASS]" if r["passed"] else "[FAIL]"
            print(f"  {status} [{r['id']}] expected={r['expected']} actual={r['actual']}")
        sys.exit(0 if passed == len(results) else 1)
    except ImportError as e:
        print(f"Import error (run from backend/): {e}")
        sys.exit(2)
