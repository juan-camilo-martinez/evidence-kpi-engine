"""Build the public demo page: one static HTML file with the real output of the engine and the guard."""

from __future__ import annotations

import json
from datetime import date
from html import escape
from pathlib import Path

from . import guard
from .config import DEFAULT_DOCS_DIR, ProviderSpec, load_kpis
from .documents import chunk, load_month
from .engine import OK, compute_month
from .providers import build_providers
from .report import display_number
from .retrieval import BM25

TEMPLATE = Path(__file__).with_name("demo_template.html")

# Answers a model could give for "Invoiced revenue". The verdicts are not written here: the guard decides.
CHALLENGES = [
    ("A made-up number with a made-up quote", 52000, "October revenue came to USD 52,000", "finance_summary.md"),
    ("A real quote with the wrong number", 58250, "Total invoiced revenue for October: USD 48,250", "finance_summary.md"),
    ("A document that doesn't exist", 48250, "Total invoiced revenue for October: USD 48,250", "october_forecast.md"),
    ("The correct answer", 48250, "Total invoiced revenue for October: USD 48,250", "finance_summary.md"),
]


def verdict(value: float, quote: str, document_text: str | None) -> tuple[bool, str]:
    if document_text is None:
        return False, "The cited document is not in this month's files."
    if not guard.quote_in_document(quote, document_text):
        return False, "The quote does not appear in the cited document."
    if not guard.value_in_quote(value, quote):
        return False, "The quote is real, but the number is not in it."
    return True, "The quote is in the document and the number is in the quote."


def build_data(month: str, docs_dir: Path = DEFAULT_DOCS_DIR) -> dict:
    kpis = load_kpis()
    rules_only = [ProviderSpec(name="rules", kind="rules")]  # no API keys, so the page is the same on every machine
    results = compute_month(month, kpis, build_providers(rules_only), docs_dir)
    docs = load_month(docs_dir, month)
    texts = {d.id: d.text for d in docs}
    index = BM25([c for d in docs for c in chunk(d)])

    items = []
    for kpi, r in zip(kpis, results):
        backed = r.status == OK
        # With no value, show the passage retrieval ranked first, so the reader can see why.
        closest = None if backed else index.top(" ".join([kpi.name, kpi.question, *kpi.keywords]), k=1)[0]
        items.append(
            {
                "name": r.name,
                "unit": r.unit,
                "backed": backed,
                "value": display_number(r.value) if backed else None,
                "doc": r.evidence.doc_id if backed else closest.doc_id,
                "start": r.evidence.start if backed else closest.start,
                "end": r.evidence.end if backed else closest.end,
            }
        )

    challenges = []
    for label, value, quote, doc_id in CHALLENGES:
        accepted, reason = verdict(value, quote, texts.get(doc_id))
        challenges.append(
            {"label": label, "value": display_number(value), "quote": quote, "doc": doc_id, "accepted": accepted, "reason": reason}
        )
    return {"month": month, "docs": texts, "kpis": items, "challenges": challenges}


def render_demo(data: dict) -> str:
    month = date.fromisoformat(f"{data['month']}-01").strftime("%B %Y")
    backed = sum(k["backed"] for k in data["kpis"])
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return (
        TEMPLATE.read_text(encoding="utf-8")
        .replace("{{MONTH}}", escape(month))
        .replace("{{BACKED}}", str(backed))
        .replace("{{TOTAL}}", str(len(data["kpis"])))
        .replace("{{DOCS}}", str(len(data["docs"])))
        .replace("{{DATA}}", payload)
    )
