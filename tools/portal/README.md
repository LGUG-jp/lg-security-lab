# ポータルカタログ管理・静的生成ツール

LG-Security-Lab ポータル（`docs/index.html` 等）の掲載情報を `docs/data/catalog.json` で一元管理し、Python 3.10 以上の標準ライブラリのみで検証・静的生成するツールです。外部パッケージ・外部通信は不要です。

## ファイル構成

- `docs/data/catalog.json`: 公開資料・分類体系・学習コース・ロードマップ・更新履歴の単一正本（`docs/assets/portal-home.js` から `fetch("data/catalog.json")` で読み込み）
- `build.py`: スキーマ検証・リンク実在チェック・HTML/アセット静的生成・共通ヘッダー同期スクリプト
- `test_build.py`: `build.py` と `docs/data/catalog.json` の自己テスト
- `templates/`:
  - `index.html.tmpl`: トップページ＋カタログのHTMLテンプレート（`<noscript>` 静的一覧、`file://` 案内、アセットハッシュ付与対応）
  - `portal-header.css` / `portal-header.js`: 全ページ共通ヘッダー（`docs/assets/` へ同期）
  - `portal-home.css` / `portal-home.js`: ポータル専用スタイル・検索/絞り込み/URL同期スクリプト（`docs/assets/` へ同期）

## 使い方

リポジトリ直下で実行します。

```sh
# 自己テスト（実 docs/data/catalog.json のリンク・スキーマ検証を含む）
python3 tools/portal/test_build.py

# catalog.json の検証のみ
python3 tools/portal/build.py --validate-only

# 静的生成（docs/index.html, docs/assets/portal-*.{css,js}, 共通ヘッダー同期）
python3 tools/portal/build.py

# docs/ と生成結果の差分チェック（差分があると終了コード 1）
python3 tools/portal/build.py --check

# ローカルでの動作確認（HTTP配信前提・外部通信なし）
python3 -m http.server 8000 --directory docs
```

## 主な検証項目

- `schema_version`、必須フィールド、`id` の重複、`YYYY-MM-DD` 日付形式
- `purpose` / `management_category` / `type` / `audiences` / `theme` / `formats` の未定義ID参照
- `docs/` 相対パスの実在確認、上位ディレクトリ参照（`..`）や `http://`・`javascript:` の拒否
- `collections[].item_ids` および `changelog[].item_id` / `changelog[].theme` の参照整合性
- 共通ヘッダー（`SHARED_HEADER_START/END`）の同期整合性
