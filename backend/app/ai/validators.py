"""AI response validators. Spec Section 54."""

import html


def validate_response(response: str, context: str) -> tuple[bool, str | None]:
    out_of_domain = ["stock price", "cricket score", "bollywood", "recipe", "relationship advice"]
    rl = response.lower()
    for t in out_of_domain:
        if t in rl:
            return False, f"Out-of-domain topic: {t}"
    return True, None


def wrap_retrieved_content_xml(chunks: list[dict]) -> str:
    if not chunks:
        return ""
    parts = []
    for i, ch in enumerate(chunks):
        raw_src = str(ch.get("source_name") or f"Source {i + 1}")
        src = html.escape(raw_src, quote=True)
        content = html.escape(str(ch.get("content") or ""), quote=True)
        parts.append(f"<source id='{i + 1}' name='{src}'>\n{content}\n</source>")
    return "\n".join(parts)
