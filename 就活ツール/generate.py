"""収集情報とユーザー属性から、指定文字数目安の文章を生成する。"""

from __future__ import annotations

import json
import os
import re
from typing import Any

from openai import OpenAI


_PLACEHOLDER_KEYS = frozenset({"sk-...", "sk-placeholder", "your-api-key-here"})


def normalize_openai_api_key(raw: str) -> str:
    """空白除去・プレースホルダ検証付きでAPIキーを返す。不正なら RuntimeError。"""
    s = (raw or "").strip()
    if not s:
        raise RuntimeError(
            "OPENAI_API_KEY が空です。.env に記載するか、画面・ターミナルで設定してください。"
        )
    if s in _PLACEHOLDER_KEYS or s.startswith("sk-...") or len(s) < 16:
        raise RuntimeError(
            "OPENAI_API_KEY がサンプルのままか短すぎます。"
            " https://platform.openai.com/account/api-keys で発行したキーを設定してください。"
        )
    return s


def _resolve_openai_api_key() -> str:
    return normalize_openai_api_key(os.environ.get("OPENAI_API_KEY") or "")


def _count_jp_chars(s: str) -> int:
    """日本の就活でよくある「文字数」: 改行・スペースを除く全角半角含めた文字数。"""
    return len(re.sub(r"[\s\n\r\t　]+", "", s))


SYSTEM_PROMPT = """あなたは新卒・就職の面接・ES専門のキャリアコーチです。
与えられた企業リサーチ情報は公開情報の要約であり、断定できない内容は断定しないでください。
ハルシネーションを避け、根拠が薄い場合は一般的な志望軸と強みの接続に留めます。
出力はJSONのみ（説明文やコードフェンス禁止）。"""


def build_user_prompt(
    company: str,
    strengths: str,
    motivation_chars: int | None,
    self_pr_chars: int | None,
    research_text: str,
) -> str:
    specs: list[str] = []
    if motivation_chars:
        specs.append(f"志望動機: だいたい{motivation_chars}文字（目安±8%）。空白・改行はカウントしない。")
    if self_pr_chars:
        specs.append(f"自己PR: だいたい{self_pr_chars}文字（目安±8%）。空白・改行はカウントしない。")
    spec_block = "\n".join(specs)
    return f"""以下の入力に基づき、志望動機と自己PRを作成してください。

【会社名】
{company}

【ユーザーの強み・特徴・経験】
{strengths}

【文字数目安】
{spec_block}

【企業リサーチ（検索結果・ページ抽出。信頼性は不均一）】
{research_text}

【出力JSONスキーマ】
{{
  "motivation": "志望動機本文（指定がない場合は空文字）",
  "self_pr": "自己PR本文（指定がない場合は空文字）",
  "notes": "ユーザーに共有する注意点（推測/未確認である点、確認した方がよい社風や事業の点）を短く"
}}

制約:
- motivation/self_prは、指定がない項目は空文字。
- 必ず日本語。
- 企業固有の数字・組織名・サービス名は、リサーチに明記があるものだけ使う。
"""


def generate_documents(
    company: str,
    strengths: str,
    research_text: str,
    motivation_chars: int | None = 400,
    self_pr_chars: int | None = 300,
    model: str | None = None,
    api_key_override: str | None = None,
) -> dict[str, Any]:
    if api_key_override is not None and api_key_override.strip():
        api_key = normalize_openai_api_key(api_key_override)
    else:
        api_key = _resolve_openai_api_key()

    resolved_model = model or os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    client = OpenAI(api_key=api_key)
    user_prompt = build_user_prompt(
        company=company,
        strengths=strengths,
        motivation_chars=motivation_chars,
        self_pr_chars=self_pr_chars,
        research_text=research_text,
    )

    resp = client.chat.completions.create(
        model=resolved_model,
        temperature=0.45,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        response_format={"type": "json_object"},
    )
    raw = resp.choices[0].message.content or "{}"
    data = json.loads(raw)
    mot = str(data.get("motivation", "")).strip()
    spr = str(data.get("self_pr", "")).strip()
    notes = str(data.get("notes", "")).strip()

    return {
        "motivation": mot,
        "self_pr": spr,
        "notes": notes,
        "meta": {
            "model": resolved_model,
            "motivation_chars_no_space": _count_jp_chars(mot) if mot else 0,
            "self_pr_chars_no_space": _count_jp_chars(spr) if spr else 0,
            "motivation_target": motivation_chars,
            "self_pr_target": self_pr_chars,
        },
    }
