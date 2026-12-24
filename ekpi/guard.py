"""Anti-hallucination guard.

A value is accepted only if:
1. its quote appears verbatim in the cited document (case and accents ignored) without cutting a number in two, and
2. the value equals one of the complete numbers in that quote (thousands separators ignored).
"""

from __future__ import annotations

import re
import unicodedata


def normalize(text: str) -> str:
    folded = unicodedata.normalize("NFKD", text.lower())
    no_marks = "".join(c for c in folded if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", no_marks).strip()


def quote_in_document(quote: str, document_text: str) -> bool:
    q = normalize(quote)
    if not q:
        return False
    # "USD 48" is not a quote from "USD 48,250": the edges of the quote may not split a number.
    before = r"(?<!\d)(?<!\d[.,])" if re.match(r"[.,]?\d", q) else ""
    after = r"(?![.,]?\d)" if re.search(r"\d[.,]?$", q) else ""
    return re.search(before + re.escape(q) + after, normalize(document_text)) is not None


def _readings(token: str) -> set[float]:
    """Values a written number can stand for. "8.250" is ambiguous (8.25 or 8250), so both are returned."""
    readings = set()
    if re.fullmatch(r"\d+(\.\d+)?|\d{1,3}(,\d{3})+(\.\d+)?", token):  # 48250, 7.5, 48,250, 1,234.56
        readings.add(float(token.replace(",", "")))
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", token):  # 48.250, 1.234,56
        readings.add(float(token.replace(".", "").replace(",", ".")))
    if re.fullmatch(r"\d+,(\d{1,2}|\d{4,})", token):  # 7,5
        readings.add(float(token.replace(",", ".")))
    return readings


def value_in_quote(value: float, quote: str) -> bool:
    text = re.sub(r"(?<=\d)[\u00a0\u2009\u202f](?=\d{3})", "", quote)  # non-breaking and thin spaces: 48 250
    return any(abs(value) in _readings(token) for token in re.findall(r"\d+(?:[.,]\d+)*", text))


def is_grounded(value: float, quote: str, document_text: str) -> bool:
    return quote_in_document(quote, document_text) and value_in_quote(value, quote)


def find_span(quote: str, document_text: str) -> tuple[int, int] | None:
    """Exact character span of the quote in the document, when it matches without normalization."""
    idx = document_text.find(quote)
    return (idx, idx + len(quote)) if idx >= 0 else None
