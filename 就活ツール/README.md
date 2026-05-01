# 就活 ES 生成ツール（正規版）

会社名・自分の強み・目標文字数を入力すると、公開Web情報を収集して、企業に合わせた志望動機と自己PRの下書きを生成するツールです。  
UI は Streamlit で提供され、ブラウザで操作できます。

## 1. ローカルで使う手順（開発者/利用者共通）

### 1-1. セットアップ

```bash
cd "/Users/masaruhiyakawa/Documents/job-hunt-agent/就活ツール"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

`.env` の `OPENAI_API_KEY` に実キーを設定してください。

```env
OPENAI_API_KEY=sk-proj-xxxxxxxxxxxxxxxx
OPENAI_MODEL=gpt-4o-mini
```

### 1-2. 起動

```bash
source .venv/bin/activate
streamlit run app.py
```

ブラウザで通常 `http://localhost:8501` が開きます。

## 2. 最短でリンク共有する手順（Vercel）

ZIP配布なしで、URLを送るだけで使ってもらえます。  
このリポジトリは `Vercel` にそのままデプロイできます（`index.html` + `api/generate.py`）。

1. GitHub にこのフォルダを push（公開/非公開どちらでも可）
2. [Vercel](https://vercel.com/) で `New Project` を作成して対象リポジトリを選択
3. Framework Preset は `Other` のまま Deploy
4. `Settings > Environment Variables` に以下を設定

- `OPENAI_API_KEY` = `sk-proj-...`
- `OPENAI_MODEL` = `gpt-4o-mini`（任意）
- `APP_ACCESS_PASSWORD` = 任意のアクセスコード（推奨）

5. `Redeploy` して完了（発行されたURLを共有）

## 2-B. Vercel CLI でデプロイ（任意）

```bash
npm i -g vercel
vercel login
vercel
vercel --prod
```

`vercel` 実行時にプロジェクト設定を対話形式で作成できます。

## 3. Streamlit で共有する場合（代替）

Streamlit Community Cloud でも共有できます。

1. GitHub にこのフォルダを push
2. [Streamlit Community Cloud](https://share.streamlit.io/) で新規アプリ作成
3. Main file path を `app.py` に設定
4. `App settings > Secrets` に以下を貼り付け

```toml
OPENAI_API_KEY = "sk-proj-xxxxxxxxxxxxxxxx"
OPENAI_MODEL = "gpt-4o-mini"
APP_ACCESS_PASSWORD = "任意のアクセスコード"
```

5. Deploy を押す
6. 発行されたURLを共有

> `APP_ACCESS_PASSWORD` を入れると、リンクを知っている人でもコード入力が必要になります（不正利用対策）。

## 4. 他ユーザーに共有する手順（その他）

## 4-A. フォルダ共有（ZIP / Git）

共有する側:

1. プロジェクトを配布（ZIP か Git リポジトリ）
2. `.env` は共有しない（APIキー漏えい防止）
3. 共有物に含めるもの:
   - `app.py`
   - `main.py`
   - `generate.py`
   - `research.py`
   - `requirements.txt`
   - `.env.example`
   - `README.md`

受け取る側:

1. フォルダ展開
2. `python3 -m venv .venv && source .venv/bin/activate`
3. `pip install -r requirements.txt`
4. `.env.example` を `.env` にコピーして API キー設定
5. `streamlit run app.py`

## 4-B. Streamlit Community Cloud で共有（公開URL）

1. GitHub にプロジェクトを push
2. Streamlit Community Cloud にログイン
3. 対象リポジトリを選び、`app.py` をエントリーファイルに設定
4. Secrets に下記を設定（`App settings > Secrets`）

```toml
OPENAI_API_KEY = "sk-proj-xxxxxxxxxxxxxxxx"
OPENAI_MODEL = "gpt-4o-mini"
APP_ACCESS_PASSWORD = "任意のアクセスコード"
```

このリポジトリには `.streamlit/secrets.toml.example` を同梱しています。  
実運用用の `secrets.toml` はコミットしないでください。

## 4-C. Docker で共有（サーバー運用向け）

```bash
docker build -t shukatsu-es-tool .
docker run --rm -p 8501:8501 --env OPENAI_API_KEY="sk-proj-xxxxxxxxxxxxxxxx" shukatsu-es-tool
```

アクセス先: `http://localhost:8501`

## 5. 共有後の使い方（エンドユーザー向け）

1. 会社名を入力
2. （推奨）企業公式URLを入力
3. 自分の強み・経験を入力
4. 志望動機/自己PR の目標文字数を設定
5. 「生成する」を押す
6. 出力を確認し、必ず企業公式情報で事実確認する
7. 必要に応じて Markdown / JSON で保存する

## 6. セキュリティ運用ルール（重要）

- APIキーは `.env` / 環境変数 / Streamlit Secrets で管理する
- APIキーをコード・チャット・スクリーンショットに貼らない
- `.env` と `.streamlit/secrets.toml` は共有しない
- 万一漏えいしたら OpenAI 側で即ローテーションする
- 公開リンク運用時は `APP_ACCESS_PASSWORD` の設定を推奨

## 7. 補足

- `app_demo.py` は互換用です。今後は `app.py` を使ってください。
- CLI を使う場合は `python main.py --help` を参照してください。
- Vercel公開版は `index.html`（フロント） + `api/generate.py`（バックエンド）を使います。
