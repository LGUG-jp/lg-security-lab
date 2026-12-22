# LG-Security-Lab 理解度テスト共通基盤（`docs/quiz/`）

自治体職員向けの情報セキュリティ理解度テスト・eラーニング共通基盤です。外部ネットワークやCDNに一切依存せず、GitHub Pages・庁内Webサーバー（LGWAN等の閉域環境）・手元のローカルHTTPサーバーで動作します。

## 利用方法

### 1. GitHub Pages / 庁内Webサーバーでの利用
`docs/` ディレクトリ一式をWebサーバー（GitHub Pages、IIS、Apache、Nginx等）に配置し、`/quiz/` へアクセスしてください。

### 2. ローカルPCでの確認方法
ジャンル別のJSON問題バンク（`data/*.json`）を `fetch()` と ES Modules で読み込む構成のため、HTMLファイルの直接ダブルクリック（`file://`）ではなく、ローカルHTTPサーバー経由で開いてください。

```bash
cd docs
python3 -m http.server 8000
```

ブラウザで `http://127.0.0.1:8000/quiz/` を開きます。

## 主な機能

- **出題条件設定**：対象者（一般職員・情報システム担当・管理職／CISO）・複数ジャンル選択（全選択／全解除）・難易度（基礎・応用・実務）・出題数（5 / 10 / 20 / 30 / 50問）・優先出題（複数ジャンル選択時はジャンル均等出題を優先し、各ジャンル内で未出題→前回誤答→前回正答の順に抽出／完全ランダムも選択可）
- **2つの受験モード**：学習モード（1問ごとに即時正誤・解説表示）／テストモード（全問回答後にまとめて採点・未回答確認ダイアログ付き）
- **4つの問題形式**：○×問題・四択問題・複数選択（完全一致採点）・ケーススタディ選択式（`shuffle_options: false` による固定順選択肢にも対応）
- **結果・復習・印刷**：総合正答率・ジャンル別正答率表・解説と関連教材リンク・誤答のみ再出題・A4印刷／PDF保存対応
- **学習履歴（オプトイン）**：`localStorage` への保存は既定オフ（共用PC注意喚起・履歴削除・ストレージ利用不可環境での自動フォールバック対応）
- **問題バンクの遅延読み込み・版付きキャッシュ**：初期表示時は `manifest.json`（各ジャンルの件数 `counts` を含む）のみ取得する。テスト開始または配布用単一HTML出力時に選択ジャンルの JSON だけを `data/<file>?v=<bank_version>` で取得する。ブラウザが古い問題を再利用しないよう、問題を変更したら件数が同じでも `bank_version` を新しい版に変更する。`--sync-counts` は版を更新しない。対象者・難易度の ID に集計用の `all` は使えない。
- **配布用単一HTML出力（上限50問）**：設定画面で指定した対象者・ジャンル・難易度・出題数（上限50問）・受験モードに基づき、ブラウザ上で `security-quiz-YYYYMMDD.html` をオンデマンド生成・ダウンロード可能。出力した単一HTMLは `file://` 直開き・外部通信なし・セッション完結（`localStorage` 不使用）で動作し、開くたびに問題順・選択肢順（固定順問題を除く）をシャッフルして出題する。関連教材はオフライン配布時のリンク切れを防ぐためテキスト表示に切り替わる。

## 利用上の注意（前提・限界）

- 問題と正答データはクライアント側（ブラウザ）で読み込んで採点するため、**自己学習・研修後の理解確認用**として利用してください。
- 厳格な認定試験、不正防止、組織一括の受講管理（LMS）用途には適しません。

## 問題バンクの構成と自動検証

問題バンクは `docs/quiz/data/` を単一正本として管理します（`manifest.json` + ジャンル別JSON）。

```bash
# スキーマ・重複ID・正答ID・関連リンク実在・approved状態・manifest件数サマリーの検証
python3 tools/quiz/validate.py

# 問題を追加・編集した際に manifest.json の各ジャンル件数サマリー（counts）を自動同期
python3 tools/quiz/validate.py --sync-counts

# Pythonユニットテスト（検証ロジック）
python3 -m unittest discover -s tools/quiz -p "test_*.py" -v

# Node.jsユニットテスト（出題・シャッフル・採点・履歴ストレージ・単一HTML出力）
node --test tools/quiz/test_engine.mjs tools/quiz/test_exporter.mjs

# 配布用単一HTMLの生成・file://直開きE2E検証（Headless Chrome / Chromium）
python3 tools/quiz/test_standalone_e2e.py
```
