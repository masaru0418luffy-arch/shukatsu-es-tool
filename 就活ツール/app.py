"""就活ES生成ツール（正規版 UI）。"""

from __future__ import annotations

import json
import os
from datetime import datetime

import streamlit as st
from dotenv import load_dotenv
from streamlit.errors import StreamlitSecretNotFoundError
from openai import APIConnectionError, APIStatusError, AuthenticationError, RateLimitError

from generate import generate_documents
from research import build_research_bundle

load_dotenv()


def _apply_streamlit_secrets() -> None:
    """Streamlit Cloud 用。secrets があれば環境変数へ反映して既存ロジックを使う。"""
    try:
        if "OPENAI_API_KEY" in st.secrets and "OPENAI_API_KEY" not in os.environ:
            os.environ["OPENAI_API_KEY"] = str(st.secrets["OPENAI_API_KEY"]).strip()
        if "OPENAI_MODEL" in st.secrets and "OPENAI_MODEL" not in os.environ:
            os.environ["OPENAI_MODEL"] = str(st.secrets["OPENAI_MODEL"]).strip()
        if "APP_ACCESS_PASSWORD" in st.secrets and "APP_ACCESS_PASSWORD" not in os.environ:
            os.environ["APP_ACCESS_PASSWORD"] = str(st.secrets["APP_ACCESS_PASSWORD"]).strip()
    except StreamlitSecretNotFoundError:
        # ローカルでは secrets.toml が未作成でも正常動作させる
        return


def _init_state() -> None:
    if "result" not in st.session_state:
        st.session_state.result = None
    if "access_granted" not in st.session_state:
        st.session_state.access_granted = False


def _require_access_if_needed() -> None:
    """公開運用時の簡易アクセス保護。APP_ACCESS_PASSWORD がある場合のみ有効。"""
    expected = (os.environ.get("APP_ACCESS_PASSWORD") or "").strip()
    if not expected:
        return
    if st.session_state.access_granted:
        return

    st.title("🔐 就活 ES 生成ツール")
    st.info("このアプリは限定公開です。アクセスコードを入力してください。")
    with st.form("access_form"):
        entered = st.text_input("アクセスコード", type="password")
        submit = st.form_submit_button("ログイン", use_container_width=True)
    if submit:
        if entered == expected:
            st.session_state.access_granted = True
            st.rerun()
        st.error("アクセスコードが違います。")
    st.stop()


def _targets(motivation_chars: int, self_pr_chars: int) -> tuple[int | None, int | None]:
    return (motivation_chars if motivation_chars > 0 else None, self_pr_chars if self_pr_chars > 0 else None)


def _validate_form(company: str, strengths: str, motivation_chars: int, self_pr_chars: int) -> str | None:
    if not company.strip():
        return "会社名を入力してください。"
    if not strengths.strip():
        return "強み・特徴・経験を入力してください。"
    if motivation_chars == 0 and self_pr_chars == 0:
        return "志望動機か自己PRのどちらかを 1 文字以上にしてください。"
    return None


def _build_export_markdown(company: str, out: dict, bundle: str) -> str:
    meta = out.get("meta") or {}
    lines = [
        f"# ES生成結果: {company}",
        "",
        f"- 生成日時: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- 使用モデル: {meta.get('model')}",
        "",
        "## 志望動機",
        out.get("motivation") or "(なし)",
        "",
        f"文字数（空白除き）: {meta.get('motivation_chars_no_space')} / 目安 {meta.get('motivation_target')}",
        "",
        "## 自己PR",
        out.get("self_pr") or "(なし)",
        "",
        f"文字数（空白除き）: {meta.get('self_pr_chars_no_space')} / 目安 {meta.get('self_pr_target')}",
        "",
        "## 注意点",
        out.get("notes") or "(なし)",
        "",
        "## リサーチ素材（抜粋）",
        bundle[:12000],
    ]
    return "\n".join(lines)


def main() -> None:
    _apply_streamlit_secrets()
    st.set_page_config(page_title="就活 ES 生成ツール", page_icon="📝", layout="wide")
    _init_state()
    _require_access_if_needed()

    st.title("📝 就活 ES 生成ツール")
    st.caption("会社名・あなたの強み・文字数を入力すると、公開Web情報をもとに志望動機と自己PRの下書きを生成します。")

    with st.sidebar:
        st.subheader("設定")
        if os.environ.get("APP_ACCESS_PASSWORD"):
            if st.button("ログアウト", use_container_width=True):
                st.session_state.access_granted = False
                st.session_state.result = None
                st.rerun()
            st.divider()
        use_custom_key = st.toggle("このセッションだけ別のAPIキーを使う", value=False)
        custom_key = ""
        if use_custom_key:
            custom_key = st.text_input("OpenAI APIキー", type="password", autocomplete="off")

        model_override = st.text_input(
            "モデル指定（任意）",
            value="",
            placeholder="例: gpt-4o-mini",
            help="未入力なら .env の OPENAI_MODEL（未設定時 gpt-4o-mini）を使います。",
        )
        st.divider()
        st.info("APIキーは `.env` または環境変数で管理してください。共有前にキーを含むファイルがないか確認してください。")
        if st.button("結果をクリア", use_container_width=True):
            st.session_state.result = None
            st.rerun()

    with st.form("generator_form"):
        company = st.text_input("会社名", placeholder="例: 株式会社リクルート")
        official_url = st.text_input(
            "企業公式URL（任意・推奨）",
            placeholder="例: https://www.recruit.co.jp/",
            help="入れると無関係サイトが混ざりにくくなります。",
        )
        strengths = st.text_area(
            "あなたの強み・特徴・経験",
            height=180,
            placeholder="例: 長期インターンでの営業経験 / データ分析が得意 / 粘り強く改善を回せる など",
        )
        col1, col2 = st.columns(2)
        with col1:
            motivation_chars = st.number_input("志望動機の目標文字数（空白除き）", min_value=0, max_value=5000, value=400, step=50)
        with col2:
            self_pr_chars = st.number_input("自己PRの目標文字数（空白除き）", min_value=0, max_value=5000, value=300, step=50)
        submitted = st.form_submit_button("生成する", use_container_width=True, type="primary")

    if submitted:
        error = _validate_form(company, strengths, int(motivation_chars), int(self_pr_chars))
        if error:
            st.error(error)
        else:
            try:
                with st.status("生成処理を実行中...", expanded=True) as status:
                    status.write("1/2 企業情報を収集しています...")
                    bundle = build_research_bundle(company.strip(), official_url=(official_url or "").strip() or None)
                    status.write("2/2 志望動機・自己PRを生成しています...")
                    mot_n, pr_n = _targets(int(motivation_chars), int(self_pr_chars))
                    out = generate_documents(
                        company=company.strip(),
                        strengths=strengths.strip(),
                        research_text=bundle,
                        motivation_chars=mot_n,
                        self_pr_chars=pr_n,
                        model=model_override.strip() or None,
                        api_key_override=custom_key.strip() if use_custom_key else None,
                    )
                    status.update(label="生成が完了しました。", state="complete", expanded=False)
                st.session_state.result = {"company": company.strip(), "bundle": bundle, "out": out}
            except AuthenticationError:
                st.error("OpenAI APIキーが無効です。.env の `OPENAI_API_KEY` または入力キーを確認してください。")
            except RateLimitError:
                st.error("APIの利用制限に達しました。少し待ってから再実行してください。")
            except APIConnectionError:
                st.error("OpenAI APIへの接続に失敗しました。ネットワーク状態を確認してください。")
            except APIStatusError as e:
                st.error(f"OpenAI API エラーが発生しました: {e.status_code}")
            except RuntimeError as e:
                st.error(str(e))
            except Exception as e:
                st.exception(e)

    result = st.session_state.result
    if not result:
        st.info("入力して「生成する」を押すと、ここに結果が表示されます。")
        return

    out = result["out"]
    bundle = result["bundle"]
    company = result["company"]
    meta = out.get("meta") or {}

    st.subheader(f"生成結果: {company}")
    tab1, tab2, tab3 = st.tabs(["志望動機", "自己PR", "根拠データ"])

    with tab1:
        st.text_area("志望動機", value=out.get("motivation") or "", height=280)
        st.caption(f"文字数（空白除き）: {meta.get('motivation_chars_no_space')} / 目安 {meta.get('motivation_target')}")

    with tab2:
        st.text_area("自己PR", value=out.get("self_pr") or "", height=280)
        st.caption(f"文字数（空白除き）: {meta.get('self_pr_chars_no_space')} / 目安 {meta.get('self_pr_target')}")

    with tab3:
        st.text_area("検索・抽出データ（上位抜粋）", value=bundle[:14000], height=380)
        st.caption("提出前に企業公式サイト・採用ページ・IR資料で事実確認してください。")

    with st.expander("モデルからの注意点"):
        st.write(out.get("notes") or "（なし）")

    export_md = _build_export_markdown(company, out, bundle)
    export_json = json.dumps(
        {
            "company": company,
            "generated_at": datetime.now().isoformat(),
            "result": out,
            "research_preview": bundle[:12000],
        },
        ensure_ascii=False,
        indent=2,
    )
    c1, c2 = st.columns(2)
    with c1:
        st.download_button(
            "Markdownで保存",
            data=export_md,
            file_name=f"es_{company}_{datetime.now().strftime('%Y%m%d_%H%M')}.md",
            mime="text/markdown",
            use_container_width=True,
        )
    with c2:
        st.download_button(
            "JSONで保存",
            data=export_json,
            file_name=f"es_{company}_{datetime.now().strftime('%Y%m%d_%H%M')}.json",
            mime="application/json",
            use_container_width=True,
        )


if __name__ == "__main__":
    main()
