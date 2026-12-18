# ポータルカタログ管理・静的生成ツール

LG-Security-Lab ポータル（`docs/index.html` 等）の掲載情報を `catalog.json` で一元管理し、Python 3.10 以上の標準ライブラリのみで検証・静的生成するツールです。外部パッケージ・外部通信は不要です。

## ファイル構成

- `catalog.json`: 公開資料・分類体系・学習コース・ロードマップ・更新履歴の正本
- `build.py`: スキーマ検証・リンク実在チェック・HTML/アセット静的生成スクリプト
- `test_build.py`: `build.py` と `catalog.json` の自己テスト
- `templates/`:
  - `index.html.tmpl`: トップページ＋カタログのHTMLテンプレート（`<noscript>` 静的一覧・インラインJSON埋め込み対応）
  - `portal-home.css`: ポータル専用スタイルシート（`docs/assets/portal-home.css` へ同期。既存の `docs/assets/portal.css` はトピックページ互換のため維持）
  - `portal-home.js`: 検索・絞り込み・URL同期・ダイアログ・Canvas省電力制御スクリプト（`docs/assets/portal-home.js` へ同期）

## 使い方

リポジトリ直下で実行します。

```sh
# 自己テスト（実 catalog.json のリンク・スキーマ検証を含む）
python3 tools/portal/test_build.py

# catalog.json の検証のみ
python3 tools/portal/build.py --validate-only

# 静的生成（docs/index.html, docs/assets/portal-home.{css,js}, docs/data/catalog.json）
python3 tools/portal/build.py --sync-data

# docs/ と生成結果の差分チェック（差分があると終了コード 1）
python3 tools/portal/build.py --check --sync-data
```

## 主な検証項目

- `schema_version`、必須フィールド、`id` の重複、`YYYY-MM-DD` 日付形式
- `purpose` / `management_category` / `type` / `audiences` / `theme` / `formats` の未定義ID参照
- `docs/` 相対パスの実在確認、上位ディレクトリ参照（`..`）や `http://`・`javascript:` の拒否
- `collections[].item_ids` および `changelog[].item_id` / `changelog[].theme` の参照整合性
