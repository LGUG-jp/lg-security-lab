# 共通スライド基盤（`tools/slides/`）

通常の HTML 原稿（`*.src.html`）を正本とし、共通 CSS・`viewer.js` を Python 標準ライブラリのみで埋め込んで、**オフライン動作する単体 HTML スライド**を決定的に生成する基盤です（現行基盤バージョン: **v1.3.0**）。

デザイン原則・トークン・レイアウト分類・色設計の正本は [`DESIGN.md`](./DESIGN.md) を参照してください。

[新入職員向けの棚卸し](INVENTORY.md)から表現を選び、[研修イラスト集の利用手順](assets/README.md)に沿って必要な図だけを原稿に入れます。

## ディレクトリ構成

```text
tools/slides/
├── DESIGN.md                 # デザインガイド正本（v1.5）
├── INVENTORY.md              # 新入職員向け正式版3コースのページ対応
├── assets/                   # 共通SVGと単体カタログ（v1.0）
├── README.md                 # 本ドキュメント（使い方・運用ルール）
├── build.py                  # 単体HTMLビルダー（Python標準ライブラリのみ / --check / --editable 対応）
├── check_visual_regression.py # Headless Chromium による表示回帰チェッカー（はみ出し・段階表示・スマホ・印刷）
├── test_build.py             # ビルダー・検証ルールの自動テスト
├── templates/
│   └── deck.html.tmpl        # 単体HTMLシェル（CSP・版情報・UI枠）
├── styles/
│   ├── tokens.css            # Neutral / Semantic / Scale トークン
│   ├── themes.css            # 4テーマ（ai-vuln / general / management / onboarding）
│   ├── base.css              # リセット・タイポグラフィ・フォーカス・sr-only
│   ├── layouts.css           # 9種レイアウト＋実教材検証済みグリッド・対比・章扉・出典部品
│   ├── components.css        # ツールバー・カード・表・コールアウト・ダイアログ・ノート
│   ├── responsive.css        # プレゼン16:9 / 自己学習（縦スクロール）/ reduced-motion / forced-colors
│   ├── print.css             # A4横印刷（モード非依存・全展開・末尾に印刷専用「出典・権利」シートを自動出力）
│   ├── exercises.css         # 演習の選択肢と図上のボタン
│   └── editor.css            # 編集版専用UI（--editable 指定時のみ埋め込み）
├── scripts/
│   ├── viewer.js             # 閲覧制御（モード判定・ステップ・キーボード・タッチ・印刷状態維持）
│   ├── exercises.js          # 演習を使う教材だけに埋め込む操作処理
│   └── editor.js             # 編集版制御（葉ノード限定編集・Undo/Redo・配布用HTML出力）
├── patterns/
│   ├── patterns.src.html     # 表現パターン集（12型の原稿）
│   ├── patterns_view.html    # 表現パターン集の閲覧版
│   ├── newcomer.src.html     # 新入職員向けの比較試作（6テーマの原稿）
│   └── newcomer_view.html    # 比較試作の閲覧版（研修配布用ではない）
└── starter/
    ├── deck.src.html         # 新規教材用スターター原稿
    └── starter_view.html     # スターター原稿からの生成物
```

## 基本コマンド

外部パッケージ不要（Python 3.10+ 標準ライブラリのみ）。リポジトリ直下から実行します。

### 1. 単体HTMLを生成する（対象指定・閲覧版／編集版）

```sh
# 閲覧版（*_view.html）
python3 tools/slides/build.py tools/slides/starter/deck.src.html -o tools/slides/starter/starter_view.html
python3 tools/slides/build.py tools/slides/patterns/patterns.src.html -o tools/slides/patterns/patterns_view.html
python3 tools/slides/build.py tools/slides/patterns/newcomer.src.html -o tools/slides/patterns/newcomer_view.html
python3 tools/slides/build.py docs/training/topics/ai-vulnerability/2026/ai-vulnerability-training.src.html -o docs/training/topics/ai-vulnerability/2026/ai-vulnerability-training_view.html
python3 tools/slides/build.py docs/training/management/2026/R8_management.src.html -o docs/training/management/2026/R8_management_view.html
python3 tools/slides/build.py docs/training/general/2026/R8_security_common.src.html -o docs/training/general/2026/R8_security_common_view.html

# 編集版（*.html / --editable 指定で editor.css・editor.js を埋め込み）
python3 tools/slides/build.py --editable docs/training/management/2026/R8_management.src.html -o docs/training/management/2026/R8_management.html
python3 tools/slides/build.py --editable docs/training/general/2026/R8_security_common.src.html -o docs/training/general/2026/R8_security_common.html
python3 tools/slides/build.py --editable docs/training/topics/ai-vulnerability/2026/ai-vulnerability-training.src.html -o docs/training/topics/ai-vulnerability/2026/ai-vulnerability-training.html
```

### 2. 原稿と生成物の一致を検証する（`--check`）

```sh
python3 tools/slides/build.py --check tools/slides/starter/deck.src.html -o tools/slides/starter/starter_view.html
python3 tools/slides/build.py --check tools/slides/patterns/patterns.src.html -o tools/slides/patterns/patterns_view.html
python3 tools/slides/build.py --check tools/slides/patterns/newcomer.src.html -o tools/slides/patterns/newcomer_view.html
python3 tools/slides/build.py --check docs/training/topics/ai-vulnerability/2026/ai-vulnerability-training.src.html -o docs/training/topics/ai-vulnerability/2026/ai-vulnerability-training_view.html
python3 tools/slides/build.py --check docs/training/management/2026/R8_management.src.html -o docs/training/management/2026/R8_management_view.html
python3 tools/slides/build.py --check --editable docs/training/management/2026/R8_management.src.html -o docs/training/management/2026/R8_management.html
```

- 決定的に生成されるため、同一の原稿・基盤から生成した出力はバイト単位で完全一致します。
- 生成物（`*_view.html` および `--editable` で生成した `*.html`）を直接編集すると `--check` が失敗します。必ず原稿（`*.src.html`）を編集して再ビルドしてください。
- **ファイル名・版管理方針**: ファイル名には `_v1_1` 等の版サフィックスを付けず URL を固定し、版管理は Git 履歴と `#deck-meta` の `material_version` で行います。

### 3. 保存時に自動再ビルドする（`--watch`・制作時の手間軽減）

```sh
python3 tools/slides/build.py --watch docs/training/topics/ai-vulnerability/2026/ai-vulnerability-training.src.html -o docs/training/topics/ai-vulnerability/2026/ai-vulnerability-training_view.html
```

- 原稿（`*.src.html`）および共通CSS/JS/テンプレートの変更を検知して自動再ビルドします（外部パッケージ不要、`Ctrl+C` で終了）。

### 4. 自動テスト・ブラウザ表示回帰検査を実行する

```sh
# ビルド検証・表示回帰チェッカー（正常系・異常系）のユニットテスト一括実行
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/slides -p "test_*.py" -v

# Headless Chromium による表示回帰チェック（16:9 1280x720/1920x1080・全段階表示・スマホ縦スクロール・印刷CSS・外部通信遮断）
PYTHONDONTWRITEBYTECODE=1 python3 tools/slides/check_visual_regression.py tools/slides/patterns/patterns_view.html

# サンドボックスが利用できないコンテナ環境のみ --allow-no-sandbox を明示指定
PYTHONDONTWRITEBYTECODE=1 python3 tools/slides/check_visual_regression.py --allow-no-sandbox --strict tools/slides/patterns/patterns_view.html
```

> **表示回帰チェックの前提・検査範囲**:
> - 検査対象は**信頼済みのローカル教材 HTML**に限定してください。
> - Chromium のサンドボックスは原則有効・専用一時プロファイルで起動し、CDP `Fetch` により外部ネットワーク通信および対象HTML以外の `file://` 参照を検出・遮断します（コンテナ等で必要な場合のみ `--allow-no-sandbox` を明示指定）。
> - 印刷検査は `@media print` の CSS エミュレーション（全スライド表示・ツールバー非表示・`.print-rights-sheet` の描画）に限定しており、実際の PDF ページ数や改ページ分割の解析は対象外です。

## 見本から教材を作る手順

原稿は投影用・配布用に分けません。例えば試作 25 は、依頼文を短くする代わりに、下書きと改善した全文を別ページに置きます。
図や会話は「次へ」で進め、13 の4モデルは「前へ」「次へ」で比較します。続く業務システムの図は「次へ」で LGWAN とインターネットの経路を順にたどります。12・13 の原稿を移すときは、表紙の前にある共通の図形定義も含めてください。
20 の答え合わせは、比較試作では 20 の次のページ、研修のフル版では 21 の窓口図と対処の一覧にあります。20 は絵か一覧の番号を選ぶか、Tab で場所を移動し、スペースで選択・解除します。「リセット」で最初からやり直せます。
縦表示・印刷では、選択にかかわらず比較する図と探す場所の番号をすべて表示します。

版ごとに原稿をコピーせず、旧版との比較には [ガイド](DESIGN.md)の「新入職員向けの比較試作」から Git 履歴を参照してください。

1. [表現パターン集](patterns/patterns_view.html)を保存してブラウザーで開きます。説明を順に見せるなら「説明×図解連動」、受講者に判断を促すなら「会話」から次ページの改善例までを見比べます。
2. [原稿](patterns/patterns.src.html)から必要な `section` と固有のスタイルを移し、ID、目次、本文、図のラベル、ノート、出典を教材に合わせます。操作・文字階層・余白・意味色は共通のまま、テーマ色や場面を対象者に合わせます。
3. [ガイドの目安](DESIGN.md#投影時の情報量)で初期表示を点検します。講師が順に説明する箇所だけを段階表示にし、全展開後も、何をどの順に読めばよいか確かめます。例えば「第一報をどう伝えるか」は、受講者が話すまで模範例のページに進みません。
4. [比較試作](patterns/newcomer_view.html)の管理番号 34 と 35 の問いと解説を、投影・縦表示・印刷で見比べます。問題を解く条件が前のページにそろい、ノートを開かなくても次のページで答え合わせができるかを確認します。
5. 教材の改訂時は `material_version` と変更履歴を更新し、上の生成・照合・表示検査を実行します。ガイド v1.5 は制作基準の版です。ガイドだけを改訂しても基盤 v1.3.0 や既存教材の版は変えません。

## 新入職員向け研修の3版を生成する

[版別の収録設定](newcomer/course.json)で管理番号を選び、[講師ノート](newcomer/notes.json)の該当版（指定がなければ「共通」）を各項目の先頭に付けます。
`patterns` に列挙したページは[比較試作の原稿](patterns/newcomer.src.html)を直接参照します。これらのページを直したら試作と研修の両方を再生成してください。
それ以外は `newcomer/slides/` の `cover.html`（表紙）、`intro.html`（目的）、管理番号ごとの HTML、共通の `refs.html`（参考資料・権利表示） が正本です。
各ファイルに固有のスタイルがあれば先頭の `style` に置き、続けて `section.slide` を必要な枚数だけ記述します。`data-note` にはページ固有の進行メモを、`span.slide-num` には空欄を用意します。

```sh
python3 tools/slides/newcomer/generate.py
python3 tools/slides/newcomer/generate.py --check
python3 tools/slides/check_visual_regression.py --strict docs/training/newcomer/2026/*/*.html
```

作業ディレクトリはリポジトリ直下です。ワイルドカードを展開しないシェルでは、各版の HTML 6 本を列挙してください。
生成時に選択した原稿を一時ファイルに結合して共通の `build.py` に渡します。固定 PDF は内蔵せず、配布する HTML から印刷します。

`docs/training/newcomer/2026/` の `full`（フル版）、`short`（短縮版）、`essentials`（要点版）は、それぞれフォルダー単位で配布できます。閲覧・編集用 HTML と `guide.txt` から作る案内は版ごとに異なります。出典、変更履歴、ライセンス通知は `tools/slides/newcomer/` の `SOURCES.md`、`CHANGELOG.md`、`licenses/` だけを編集してください。生成時に各版に同じ内容をコピーします。
新入職員向けの問いと解説は「次へ」で順に示します（`data-step-start="0"` で問いから開始）。操作を比べる実演では、投影時に場面のボタンを直接押すか、Tab で移動して矢印キーで切り替えます。`.n-demo` 内の `.n-switch` にラジオボタンを並べ、`name` はページ ID から始まる操作グループ固有の名前にします。図を切り替える `value` は対応する `data-panel` と同じ英小文字にし、各グループの初期状態に `checked` を指定します。縦表示、印刷、JavaScript 無効時や `:has()` 非対応の環境では、比較対象と解説をまとめて表示します。第一報の演習は、先に問題だけを渡せるように 34 と 35 を別のページにします。
時間は講師用の目安です。改訂時は表紙の章別計画と照合し、問い合わせや演習を含めた実測値と区別してください。

## 原稿HTML（`*.src.html`）の書き方

独自 DSL は使わず、通常の HTML で記述します。

1. **メタ情報ブロック（必須）**: `<script type="application/json" id="deck-meta">` に以下を記述します。
   - `title`: HTMLタイトル
   - `theme`: `ai-vuln` / `general` / `management` / `onboarding` のいずれか
   - `material_version`: 教材版（例: `"v1.0"`）※基盤版（`FOUNDATION_VERSION`）とは別に記録されます
   - `reference_date`: 基準日（例: `"2026年12月19日"`）
   - `license_content`: 本文・オリジナル図解のライセンス
   - `license_code`: HTML/CSS/JS コードのライセンス
   - 任意項目: `brand`（既定 `"LG-Security-Lab"`）、`pill`（ツールバーのバッジ文言）、`allow_theme_switch`（`true` でツールバーにテーマ切替を表示、本番教材は既定 `false`）、`show_layout_labels`（`true` で目次・ノート・見出しにレイアウト名称を表示、本番教材は既定 `false`）
2. **出典・補足ブロック（任意）**: `<template id="deck-sources">` に出典一覧や注記を HTML で記述すると、「出典・権利」モーダルへ差し込まれます。
3. **教材固有CSS（任意・推奨）**: `<style id="deck-style">` に教材固有のレイアウト・図解調整用CSSを記述すると、共通CSSの直後（`@layer deck`、閲覧モード・印刷ルールの直前）に安全に差し込まれます（外部URL参照・`@import` は自動拒否）。縦スクロール（`[data-view="study"]`）向けのレスポンシブ・スマホ文字サイズ調整は `@media screen` 内（目安 `max-width: 960px`）に記述し、画面投影専用モーションは `@media screen and (prefers-reduced-motion: no-preference)` 内に限定してください（印刷時への影響防止）。
4. **スライド本体**: `<section class="slide ..." data-title="..." data-note="...">` を並べます（`data-layout` / `data-density` / `data-compose` や `layouts.css` の各クラスはすべて任意利用です。共通部品に無理に当てはめず、スライド内容に最適な構図・図解・枠なしタイポグラフィを自由に組んでください）。
   - 段階表示したい要素には `data-step="1"`, `data-step="2"` を付与します（既定で初期表示はステップ1が表示済み。全要素を初期非表示にしたい場合のみスライドへ `data-step-start="0"` を指定）。
   - 情報密度に応じてスライドへ `data-density="spacious"`（少量情報・投影文字拡大）/ `standard`（既定）/ `compact`（高密度スライド向け）を指定できます。
   - 構図（空間の使い方）は `data-compose="center"`（既定）/ `fill`（比較・工程・グリッドの領域伸長）/ `focus`（数値・図解・大メッセージ）/ `top`（表・演習・参考資料の上寄せ）で独立制御できます。
   - 演習と解答は必ず別スライドに分けてください。
   - 主要レイアウト補助クラス（`styles/layouts.css`）:
     - `.layout-hero` / `.layout-divider`（表紙・章扉・クロージング濃色スライド）
     - `.layout-statement`（大メッセージ＋3点ストリップ）
     - `.split-grid`（非対称2分割・図解併用）
     - `.compare-cols` / `.compare-panel` / `.bullet-list`（2列対比・強み/限界・判定軸）
     - `.grid-2x2` / `.grid-3x2` / `.cell-card`（`.is-dark` 対応。4論点・6原則・安全管理ゲート等）
     - `.process-flow`（3〜5段階プロセス）
     - `.data-table`（優先度バッジ付き構造化表）
     - `.ref-list` / `.glossary-grid`（公開出典一覧・2列用語集）

## 図解を操作する演習

[見本の原稿](patterns/patterns.src.html)の `p09` と `p10` を参考に、`data-exercise` を付けた要素の中に図と解説を書きます。
教材ごとの JavaScript は不要です。
講師が順に見せる内容には従来の `data-step` を使い、参加者が見る順番を選ぶときに次の部品を使います。

- `data-exercise="switch"`：`select[data-choice]` の各 `option` の `value` と、対応する図の `data-panel` に同じ値を指定します。
- `data-exercise="spots"`：図上と一覧の `button[data-spot]` に同じ番号を付け、対応する解説の `data-answer` にもその番号を指定します。`data-hint` に手掛かりを書き、ヒント、全回答、リセットのボタンにそれぞれ `data-action="hint"`、`"all"`、`"reset"` を指定します。

投影時に選択肢を操作できます。
縦表示、印刷、JavaScript 無効時には操作しなくても各図と解説を読めるように、すべての内容を原稿に含めてください。
これらの表示では図上の番号ボタンが消えます。
場所探しの図には、ボタンとは別に、解説と対応する番号や「申請書」「プリンター」などのラベルを描き込んでください。
事例を読んでから解答する演習では、問題を前のページに置き、解説ページに操作部品を置きます。

## 自団体向けに構成を変える

編集版で「編集」→「構成」を開き、対象を選んで表示の切替や事例の差し替えを行います。
`section.slide` の `id` は管理用に固定し、ページの通し番号は目次、カウンター、`.slide-num` で表示します。
見出しや本文に直接書いた章番号と参照先は自動では変わりません。

再編集用の保存には非表示ページと差し替え前の原稿が残ります。
受講者には「配布用を出力」で作った HTML を渡してください。
配布前に表示ページのノートと共通の出典を確認し、非公開情報は入力しないでください。

## 閲覧・操作仕様

- **3モード分離**:
  - **プレゼン（16:9）**: 固定比率（1600×900）を `.deck-viewport` 実測サイズに合わせて中央縮小表示（`ResizeObserver` 追従）。
  - **縦スクロール表示（スマホ・復習向け）**: ツールバーの「縦スクロール表示へ」⇔「スライド表示へ」で切替。可変幅1カラム・全展開。画面幅 `<= 768px` または高さ `< 520px` で自動選択。PC でも手動切替可能で、手動設定を優先し現在スライド位置を維持します。
  - **印刷・PDF保存（16:9 PDF / A4横 選択）**: ツールバーの「印刷」ボタンから「PDF保存用（16:9・余白なし）」または「紙印刷用（A4横・中央配置）」を選択できます。スライド表示／縦スクロール表示のどちらから印刷しても全展開ページを出力し、末尾に印刷専用の「出典・権利」シート（`.print-rights-sheet`）1ページを自動付与します。印刷後も元の閲覧状態（モード・ページ・ステップ・スクロール位置）を維持します。
- **ステップ進行**:
  - 次へ（`→` / `PageDown` / `Space` / 左スワイプ）: 未展開ステップを優先して展開し、展開完了後に次スライド初期状態へ進みます。
  - 戻る（`←` / `PageUp` / 右スワイプ）: 直前ステップへ戻り、先頭ステップなら前スライドを**全展開**で表示します。
  - 目次移動: 対象スライドの**初期状態**で表示します。
  - `prefers-reduced-motion: reduce`: 全展開・アニメーションなし。
- **アクセシビリティ・フォールバック**:
  - ボタン・リンク等にフォーカス中は `Space` キーを横取りせず標準操作を優先します。
  - JavaScript 無効／実行失敗時（`.no-js`）でも縦スクロール全展開で本文がそのまま読めます。

## 安全性・公開前検査（#3 連携）

- 生成 HTML には外部通信を遮断する CSP メタタグ（`default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; ...`）を埋め込みます。
- `build.py` は原稿内の外部アセット参照、インラインイベント属性（`onclick=` 等）、`javascript:` URL、実行可能な `<script>`、および `role="img"` + `<title>` のない `<svg>`（装飾用 `aria-hidden="true"` を除く）をエラーとして拒否します。
- PR 提出時は以下を順守してください。
  1. 原稿（`*.src.html`）と生成物（`*_view.html`、編集版がある場合は `*.html` も含む）を同一 PR に含める（生成物の直接編集は禁止）。
  2. 公開済み教材の一括再生成は行わず、対象教材のみをビルド・`--check` する。
  3. 公開前に [`tools/README.md`](../README.md) に従い `python3 tools/check_publication.py --base origin/main` を実行する。
