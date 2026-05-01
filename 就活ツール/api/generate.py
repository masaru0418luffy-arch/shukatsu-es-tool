"""Vercel Python Function: ES生成API."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from flask import Flask, jsonify, request

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from generate import generate_documents  # noqa: E402
from research import build_research_bundle  # noqa: E402

app = Flask(__name__)


def _to_optional_int(value: object, default: int) -> int | None:
    if value is None:
        return default
    n = int(value)
    return n if n > 0 else None


def _is_authorized(req: request) -> bool:
    expected = (os.environ.get("APP_ACCESS_PASSWORD") or "").strip()
    if not expected:
        return True
    incoming = (req.headers.get("x-app-access-password") or "").strip()
    return incoming == expected


@app.get("/")
@app.get("/health")
@app.get("/api/health")
def health() -> tuple[dict[str, object], int]:
    return {"ok": True, "service": "shukatsu-es-api"}, 200


@app.post("/")
@app.post("/api/generate")
def generate_handler() -> tuple[dict[str, object], int]:
    if not _is_authorized(request):
        return {"error": "unauthorized", "message": "アクセスコードが正しくありません。"}, 401

    payload = request.get_json(silent=True) or {}
    company = str(payload.get("company", "")).strip()
    strengths = str(payload.get("strengths", "")).strip()
    official_url = str(payload.get("official_url", "")).strip() or None
    model = str(payload.get("model", "")).strip() or None

    if not company:
        return {"error": "validation_error", "message": "company は必須です。"}, 400
    if not strengths:
        return {"error": "validation_error", "message": "strengths は必須です。"}, 400

    motivation_chars = _to_optional_int(payload.get("motivation_chars"), 400)
    self_pr_chars = _to_optional_int(payload.get("self_pr_chars"), 300)
    if motivation_chars is None and self_pr_chars is None:
        return {
            "error": "validation_error",
            "message": "motivation_chars と self_pr_chars のどちらかは 1 以上にしてください。",
        }, 400

    try:
        research_bundle = build_research_bundle(company, official_url=official_url)
        result = generate_documents(
            company=company,
            strengths=strengths,
            research_text=research_bundle,
            motivation_chars=motivation_chars,
            self_pr_chars=self_pr_chars,
            model=model,
        )
        return {
            "ok": True,
            "company": company,
            "official_url": official_url,
            "result": result,
            "research_bundle_preview": research_bundle[:12000],
        }, 200
    except Exception as e:
        return {"error": "server_error", "message": str(e)}, 500
