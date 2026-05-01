"""企業関連の公開Web情報を検索・要約用に収集する。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse, urlunparse

import httpx
import trafilatura
try:
    from ddgs import DDGS
except Exception:  # 互換のため旧パッケージも許容
    from duckduckgo_search import DDGS  # type: ignore


USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

LOW_CONFIDENCE_DOMAINS = {
    "zhihu.com",
    "bing.com",
}


@dataclass
class SnippetHit:
    title: str
    url: str
    snippet: str


def _normalize_queries(company: str) -> list[str]:
    base = company.strip()
    return [
        f"{base} 採用 事業内容 会社概要",
        f"{base} IR 決算 セグメント",
        f"{base} site:onecareer.jp",
        f"{base} 公式サイト",
        f"{base} 新卒採用",
    ]


def _clean_company_name(company: str) -> str:
    s = company.strip()
    s = re.sub(r"[\s　]+", "", s)
    s = s.replace("株式会社", "")
    s = s.replace("(株)", "")
    s = s.replace("（株）", "")
    return s


def _company_keywords(company: str) -> set[str]:
    raw = company.strip()
    clean = _clean_company_name(raw)
    out = {raw, clean}
    out = {x for x in out if x}
    return out


def _domain(url: str) -> str:
    try:
        return (urlparse(url).netloc or "").lower().replace("www.", "")
    except Exception:
        return ""


def _canonical_url(url: str) -> str:
    """重複判定用にURLを正規化する（クエリ/フラグメント除去・末尾スラッシュ調整）。"""
    try:
        p = urlparse(url.strip())
        path = (p.path or "/").rstrip("/") or "/"
        return urlunparse((p.scheme.lower(), p.netloc.lower(), path, "", "", ""))
    except Exception:
        return url.strip()


def _is_low_confidence_domain(url: str) -> bool:
    d = _domain(url)
    return any(d.endswith(x) for x in LOW_CONFIDENCE_DOMAINS)


def _looks_relevant(hit: SnippetHit, keywords: set[str]) -> bool:
    text = f"{hit.title} {hit.snippet} {hit.url}"
    return any(k in text for k in keywords)


def _score_hit(hit: SnippetHit, keywords: set[str], preferred_domains: set[str]) -> int:
    score = 0
    d = _domain(hit.url)
    path = (urlparse(hit.url).path or "").lower()
    if any(d.endswith(x) for x in preferred_domains):
        score += 7
    if any(x in path for x in ("/employment", "/company", "/ir", "/investor", "/profile")):
        score += 3
    if "採用" in hit.title or "会社概要" in hit.title or "企業情報" in hit.title or "ir" in hit.title.lower():
        score += 2
    if any(k in hit.title for k in keywords):
        score += 3
    if any(k in hit.snippet for k in keywords):
        score += 2
    if any(k in hit.url for k in keywords):
        score += 1
    if _is_low_confidence_domain(hit.url):
        score -= 8
    return score


def search_snippets(
    company: str,
    max_results_per_query: int = 8,
    preferred_domains: set[str] | None = None,
) -> list[SnippetHit]:
    preferred_domains = preferred_domains or set()
    keywords = _company_keywords(company)
    hits: list[SnippetHit] = []
    seen_urls: set[str] = set()
    with DDGS() as ddgs:
        for q in _normalize_queries(company):
            try:
                for r in ddgs.text(q, max_results=max_results_per_query, region="jp-jp"):
                    url = (r.get("href") or r.get("url") or "").strip()
                    normalized = _canonical_url(url)
                    if not url or normalized in seen_urls:
                        continue
                    hit = SnippetHit(
                        title=(r.get("title") or "").strip(),
                        url=url,
                        snippet=(r.get("body") or "").strip(),
                    )
                    if not _looks_relevant(hit, keywords):
                        continue
                    seen_urls.add(normalized)
                    hits.append(hit)
            except Exception:
                continue
    hits = sorted(hits, key=lambda h: _score_hit(h, keywords, preferred_domains), reverse=True)
    return hits


def _is_fetchable_http(url: str) -> bool:
    try:
        p = urlparse(url)
    except Exception:
        return False
    if p.scheme not in ("http", "https"):
        return False
    path = (p.path or "").lower()
    if path.endswith(".pdf"):
        return False
    return True


def fetch_page_text(url: str, timeout: float = 15.0, max_chars: int = 8000) -> str | None:
    if not _is_fetchable_http(url):
        return None
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "ja,en;q=0.9"}
    try:
        with httpx.Client(follow_redirects=True, timeout=timeout, headers=headers) as client:
            r = client.get(url)
            r.raise_for_status()
        downloaded = r.text
        extracted = trafilatura.extract(downloaded, include_comments=False, include_tables=True)
        if not extracted:
            return None
        text = re.sub(r"\s+", " ", extracted).strip()
        return text[:max_chars]
    except Exception:
        return None


def build_research_bundle(company: str, max_pages: int = 4, official_url: str | None = None) -> str:
    """検索スニペットと、上位URL本文（取れた分）を連結したリサーチ用テキスト。"""
    preferred_domains: set[str] = {"recruit.co.jp", "onecareer.jp"}
    if official_url:
        od = _domain(official_url.strip())
        if od:
            preferred_domains.add(od)

    snippets = search_snippets(company, preferred_domains=preferred_domains)
    normalized_official = _canonical_url(official_url.strip()) if official_url else ""
    if official_url:
        seed = fetch_page_text(official_url.strip())
    else:
        seed = None

    parts: list[str] = [
        f"【企業名】{company.strip()}",
        "",
        "【検索スニペット一覧】",
    ]
    for i, h in enumerate(snippets[:20], 1):
        parts.append(f"{i}. {h.title}")
        parts.append(f"   URL: {h.url}")
        if h.snippet:
            parts.append(f"   {h.snippet}")
        parts.append("")

    fetched: list[tuple[str, str]] = []
    seen_fetched_urls: set[str] = set()
    if official_url and seed and len(seed) > 200:
        fetched.append((official_url.strip(), seed))
        seen_fetched_urls.add(normalized_official)

    for h in snippets:
        if len(fetched) >= max_pages:
            break
        normalized = _canonical_url(h.url)
        if normalized in seen_fetched_urls:
            continue
        body = fetch_page_text(h.url)
        if body and len(body) > 200:
            fetched.append((h.url, body))
            seen_fetched_urls.add(normalized)

    if fetched:
        parts.append("【参照ページから抽出した本文（抜粋）】")
        for url, body in fetched:
            parts.append(f"--- {url} ---")
            parts.append(body)
            parts.append("")

    return "\n".join(parts).strip()
