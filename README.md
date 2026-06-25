# furoku-collector — 女性誌 付録 次号予告 収集ボット

女性誌の「付録付き号」の情報（雑誌名・号・発売日・付録内容・価格・画像・購入URL）を
自動収集して CSV に出力します。出力CSVをそのまま記事の元データに使えます。

## 設計方針

- **主軸 = 楽天ブックス雑誌検索API（公式・無料・合法）**
  applicationId + accessKey で付録号を構造化データで取得。
  affiliateId を入れると `product_url` が**自動でアフィリエイトリンク**になります。
- **付録「発見」 = Fujisan 付録ページのスクレイパー（本命）**
  `fujisan.co.jp/issue_appendix/` を解析。楽天で取れない宝島社系を含め、全誌横断で
  **付録内容・タグ・発売日・出版社・商品URL・付録画像**を取得。robots.txt 許可済み・低頻度前提。
- **補助 = 任意の出版社サイトスクレイパー（雛形）**
  config の `scrapers` で個別サイトを追加可能（既定無効）。

## セットアップ

```bash
pip install -r requirements.txt
cp config.example.yaml config.yaml   # Windows: copy
```

`config.yaml` を編集:

1. **applicationId（UUID形式）と accessKey（`pk_`で始まる）** ※2026年のAPI刷新で両方必須
   https://webservice.rakuten.co.jp/app/list でアプリを開くと両方表示される
2. **referer** … アプリ登録時の「Application URL / Allowed websites」に合わせる（新APIで必須）
3. **楽天アフィリエイトID（任意）** … https://affiliate.rakuten.co.jp/ で取得し `affiliate_id` に設定
4. `target_magazines` に監視したい雑誌を追加/削除

> **重要**: 2026年2月のAPI刷新で旧 `app.rakuten.co.jp` は停止し、`openapi.rakuten.co.jp` に移行。
> 認証は applicationId だけでなく **accessKey** も必須、さらに **Origin/Referer ヘッダー必須**（無いと
> `403 REFERRER_MISSING`）。**新規アプリ作成・設定変更の直後は認証情報の反映に5〜10分**かかり、その間は
> `503 Authentication service error` が返る。数分待ってから再実行すること。

## 実行

```bash
python main.py
```

`data/furoku.csv` に新規分だけ追記されます（重複は雑誌名＋号で自動排除）。

## CSV 列

| 列 | 内容 |
|---|---|
| magazine_name | 雑誌名 |
| issue | 号（例 2026年7月号） |
| title | 商品タイトル原文（付録名を含むことが多い） |
| furoku | 付録内容/ブランド（抽出） |
| release_date | 発売日 |
| price | 価格 |
| publisher | 出版社 |
| image_url | 商品画像URL |
| product_url | 購入/アフィリエイトURL |
| source | データ源 |
| fetched_at | 取得日時(JST) |

## 近日発売リスト（付録記事の事前準備用）

`magazines.csv` の発売頻度から各誌の次回発売日を算出し、近日発売の号を出力:

```bash
python upcoming.py        # 30日以内（既定）
python upcoming.py 14     # 14日以内
# → data/upcoming.csv（発売日・残り日数・誌名・出版社・商品URL）
```

## 記事ドラフトの自動生成（ローカル・APIなし）

収集したCSVから付録記事の Markdown ドラフトを生成:

```bash
python generate.py
# → articles/*.md         各付録の記事（YAML front matter 付き／WordPress・Hugo等に流用可）
#   articles/calendar.md  今月の付録発売カレンダー（回遊ページ）
#   articles/index.md     記事一覧
```

各記事は SEO 向けタイトル・付録内容・基本情報・**楽天/Fujisanの購入リンク**を含む。
画像は転載せず販売ページ誘導（著作権配慮）。`draft: true` のドラフトなので、
公開前に本文の独自加筆・画像差し替えを行う前提。

> 環境変数 `ANTHROPIC_API_KEY` を使えば、リード文を Claude で自然な紹介文に
> 書き換える拡張も可能（本文の独自性向上＝Google品質対策に有効）。

## 静的サイト生成＆GitHub Pages公開（サーバー代0円）

`articles/*.md` を `docs/` の静的HTMLに変換（外部SSG不要・Pythonのみ）:

```bash
python build_site.py
# → docs/index.html / calendar.html / <slug>.html（モバイル最適化・アフィリ表記入り）
```

### GitHub Pages で公開する手順
1. このフォルダをGitリポジトリにして GitHub に push（`config.yaml`・`data/` は .gitignore 済み）
2. GitHub の **Settings → Pages → Source: `main` ブランチ `/docs`** を選択
3. `https://<ユーザー名>.github.io/furoku-collector/` で公開される

> 記事ドラフトは `draft: true`。**公開前に本文の独自加筆・画像差し替えを推奨**。
> `generate.py` は既存記事を上書きしないので、手動加筆は保護される。

## 定期自動実行

### Windows タスクスケジューラ（`run.bat`）
`run.bat` が `main.py`（収集）→ `upcoming.py`（発売予定）→ `generate.py`（記事生成）→
`build_site.py`（サイト生成）を順に実行し、出力を `data/collect.log` に追記する。
毎日7:00に実行するタスクを登録:

```powershell
schtasks /Create /SC DAILY /TN "FurokuCollector" /TR "C:\Users\holid\furoku-collector\run.bat" /ST 07:00 /F
# 手動実行: schtasks /Run /TN "FurokuCollector"
# 削除:     schtasks /Delete /TN "FurokuCollector" /F
```

> 注意: `run.bat` は**CRLF改行・ASCIIのみ**（cmd.exe の制約。日本語コメントやLF改行だと誤動作する）。

### GitHub Actions（クラウドで毎日実行）
`.github/workflows/collect.yml` を同梱済み。リポジトリの Settings → Secrets に
`RAKUTEN_APP_ID` / `RAKUTEN_ACCESS_KEY` /（任意）`RAKUTEN_AFFILIATE_ID` を登録すれば、
毎日 JST 6:00 に実行され、CSVが成果物として保存される。秘密情報は環境変数で注入されるため
`config.yaml` を公開する必要はない（`main.py` が環境変数を優先して読む）。

## 画像の扱い（重要）

`image_url` は楽天の商品画像URL。**サイトに直接転載せず**、楽天の商品リンクとして
（楽天の規約に沿った形で）使うか、自前撮影/公式の転載可画像に差し替えてください。
雑誌表紙・誌面写真の無断転載は著作権リスクが高いため避けます。

## 次のステップ

- このCSV → Claude API で記事下書き生成 → WordPress に下書き投稿（自動化フェーズ2）
- `scrapers` を有効化して出版社の次号予告を補完
