#!/usr/bin/env python3
"""就活ES向け: 企業リサーチ（公開Web） → 志望動機・自己PRのたたき台生成。"""

from __future__ import annotations

import argparse
import json
import os
import sys

from dotenv import load_dotenv

from generate import generate_documents
from research import build_research_bundle


def main() -> int:
    load_dotenv()

    p = argparse.ArgumentParser(
        description="会社名・強み・文字数目安を入力し、公開情報を集めて志望動機/自己PR案を生成します。"
    )
    p.add_argument("--company", required=True, help="企業名（例: 株式会社〇〇）")
    p.add_argument(
        "--official-url",
        default="",
        help="企業の公式URL（任意）。指定するとリサーチ精度が上がります。",
    )
    p.add_argument(
        "--strengths",
        required=True,
        help="自分の強み・特徴・経験（箇条書き可）",
    )
    p.add_argument(
        "--motivation-chars",
        type=int,
        default=400,
        help="志望動機の目標文字数（空白改行除く）。0で出力しない",
    )
    p.add_argument(
        "--self-pr-chars",
        type=int,
        default=300,
        help="自己PRの目標文字数（空白改行除く）。0で出力しない",
    )
    p.add_argument(
        "--json",
        action="store_true",
        help="結果をJSONで標準出力",
    )
    args = p.parse_args()

    mot_n = args.motivation_chars if args.motivation_chars > 0 else None
    pr_n = args.self_pr_chars if args.self_pr_chars > 0 else None

    print("公開Webから情報収集中...", file=sys.stderr)
    bundle = build_research_bundle(args.company, official_url=(args.official_url or "").strip() or None)

    print("文章生成中（OpenAI API）...", file=sys.stderr)
    out = generate_documents(
        company=args.company,
        strengths=args.strengths,
        research_text=bundle,
        motivation_chars=mot_n,
        self_pr_chars=pr_n,
    )

    if args.json:
        payload = {
            **out,
            "research_bundle_preview": bundle[:6000],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    meta = out.get("meta") or {}
    print("=== 志望動機 ===")
    print(out.get("motivation", "") or "(なし)")
    print()
    print(
        f"(空白除き文字数: {meta.get('motivation_chars_no_space')} / 目安 {meta.get('motivation_target')})"
    )
    print()
    print("=== 自己PR ===")
    print(out.get("self_pr", "") or "(なし)")
    print()
    print(f"(空白除き文字数: {meta.get('self_pr_chars_no_space')} / 目安 {meta.get('self_pr_target')})")
    print()
    print("=== モデルからの注意 ===")
    print(out.get("notes", "") or "(なし)")
    print()
    print("--- リサーチ素材（長い場合あり） ---", file=sys.stderr)
    print(bundle[:8000], file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
