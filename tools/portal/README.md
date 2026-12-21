# ポータルカタログ・整合性検証ツール（ビルド不要構成）

LG-Security-Lab ポータル（`docs/index.html`）は **ビルド不要** の静的構成です。`docs/data/catalog.json`・`docs/index.html`・`docs/assets/portal/*.js`・`docs/assets/portal-*.css` を直接編集するだけで反映され、`tools/portal/` はスキーマ・リンク・HTML整合性の検証のみを行います（Python 3.10+ 標準ライブラリ・Node 18+ のみ、外部パッケージ・外部通信不要）。

## ポータルのファイル構成（`docs/` 直接管理）

- `docs/data/catalog.json`: 公開資料・分類体系・学習コース・ロードマップ・更新履歴の単一正本
- `docs/index.html`: ポータルトップ＋カタログ画面（件数・フィルタ選択肢は `catalog.json` から動的反映）
- `docs/assets/portal-header.css` / `portal-header.js`: 全ページ共通ヘッダー（JS単一正本で各ページの `<header class="site-header">` へ動的描画）
- `docs/assets/portal-home.css`: ポータル専用スタイルシート
- `docs/assets/portal/`: 機能分割した ES Modules
  - `app.js`: エントリポイント・イベント一元登録（再試行時の重複登録防止）・エラー復旧
  - `catalog.js`: `fetch("data/catalog.json")` 読み込み・必須項目バリデーション・正規化
  - `state.js`: フィルタ状態・URLハッシュ同期・検索/ソート
  - `render.js`: ホーム・カタログ・動的件数・フィルタ選択肢・チップ・詳細モーダル描画
  - `topic-sync.js`: 各テーマ・特設ページ（`docs/topics/*/index.html`）の件数・資料一覧を `catalog.json` と自動同期
  - `hero-art.js`: ヒーロー背景Canvas制御（省電力・`prefers-reduced-motion`対応）
  - `file-guard.js`: `file://` 直開き時のローカルHTTPサーバー起動案内

## 検証コマンド

リポジトリ直下で実行します。

```sh
# カタログ・ポータルHTML・アセット・共通ヘッダーの整合性検証
python3 tools/portal/build.py --check

# Python 自己テスト
python3 -m unittest discover -s tools/portal -p "test_*.py" -v

# ES Modules 単体テスト（HTTP 404・不正JSON・必須項目欠落からの復旧を含む）
node --test tools/portal/test_portal_modules.mjs

# 全6ページの共通ヘッダー描画整合性チェック（Headless Chromium / PC・モバイル）
python3 tools/portal/check_header_consistency.py

# ローカルでの動作確認（HTTP配信前提・外部通信なし）
python3 -m http.server 8000 --directory docs
```
