# 実務ガイド・研究レポートの閲覧版HTMLを生成する

正本は下記の公開済み Markdown。HTML は同じ場所に同名で出力する。生成後の HTML は直接編集しない。Pages の設定変更やサーバーは不要。

- `docs/guides/ai-vulnerability/`（`01`〜`05`）
- `docs/research/global-threats/2026/`（`06`）
- `docs/guides/architecture/`（`07`）
- `docs/guides/governance/`（`08`、`14`〜`19`）
- `docs/research/closed-network/2026/`（`09`〜`10`）
- `docs/research/policy-gap/2026/`（`11`）
- `docs/research/ai-driven-dev/2026/`（`12`〜`13`）
- `docs/research/technical-validation/`（`01`〜）

## 初回と再生成

Python 3.12、pip、venv を使用（リポジトリ直下、以下は POSIX の例）。開発時だけ表に対応する `markdown-it-py 4.0.0`（MIT）とその依存 `mdurl` を使う。実行時ライブラリの配布は不要。

```sh
python3 -m venv ../guide-env
../guide-env/bin/python -m pip install markdown-it-py==4.0.0 mdurl==0.1.2
../guide-env/bin/python tools/guides/build.py
../guide-env/bin/python tools/guides/build.py --check
../guide-env/bin/python tools/guides/test_build.py
```

- 更新時は出典・版・基準日・権利・変更履歴を正本側で確認し、`build.py` を再実行する。共通の表示変更は `page.html`、変換処理は `build.py` を修正する。
- 追加時は審査済みの正本を対象ディレクトリに置く。ファイル名は数字2桁、下線、英小文字・数字・下線・ハイフン、拡張子 `.md` の順。新しいディレクトリを対象にする場合は `build.py` の `GUIDE_DIRS` を更新する。全対象を再生成し、正本と生成物の対応、既存資料への影響、削除・改名時の旧 HTML 残存を確認する。
- 先頭の `#` を資料名、次の `#` 以降を章として一段下げる。見出しは `#` 形式を使い、本文直後の `---` は区切り線とする。日本語に接する `**` 記号の対も強調として処理する。複雑な入れ子など新しい記法は追加前に表示を検証する。
- 先頭見出し（`#`）の直後から最初の章見出し（`##`）までに `**何が分かったか**`・`**自治体にどう関係するか**`・`**明日から何をすればよいか**` の 3 段落が連続して現れる場合、直前の単独強調行（キッカー）および直後の `**作成できる成果物**`（段落または箇条書き）とあわせて要点サマリーカード（`<section class="lead-summary">`、目次先頭 `#lead-summary` へ追加）へ自動整形し、その手前の版・出典・改訂記録ブロックは控えめなメタ情報領域（`<div class="doc-meta">`）としてまとめる。
- 生 HTML は文字として扱う。リンクは HTTPS、対象ガイド間の相対参照（同一ディレクトリおよびディレクトリ横断、閲覧版 HTML へ向ける）、およびリポジトリ内文書への相対参照（GitHub 上の公開ファイル URL へ向ける）に限定する。
- 図解は、各ガイドと同階層の `./diagrams/[a-z0-9][a-z0-9_-]*.svg` を Markdown 画像記法（`![キャプション](./diagrams/xxx.svg)`）で参照した場合のみ、ビルド時に安全性を検証したうえでインライン SVG として埋め込む。外部URL、パストラバーサル、SVG 以外の画像、空の alt キャプションはエラーとする。SVG は XML として解析し、SVG 名前空間と基本図形・テキスト要素・プレゼンテーション属性の**許可リスト**のみで検証し、`<!` / `<?`（DOCTYPE・コメント・CDATA・処理命令等）、未許可要素・属性、外部参照、未定義の内部 `#ID` 参照、重複 ID を拒否したうえで、検証済み ElementTree から正規化・再シリアライズして埋め込む（`viewBox`・`role="img"`・`<title>` または `aria-labelledby`/`aria-label` 必須）。狭幅画面では図解コンテナを横スクロール可能とし、文字の極端な縮小を防ぐ。
- 印刷ボタンのスクリプトを変更した場合は `script` 要素内の文字列の SHA-256（Base64）を計算し、テンプレートの CSP と合わせる。

## 配布と検証

閲覧・印刷のみなら各 HTML 単体（図解もインライン埋め込み済み）で使える。相互参照と原本保存には対象ディレクトリの HTML と Markdown を揃え、ZIP は展開してから開く。外部出典の閲覧には接続が必要。印刷はボタンまたはブラウザの印刷メニューで A4 縦を選び、ヘッダー・フッターをオフにして端末のパス等が入らないようにする。PDF は末尾の権利表示まで含める。

1. `python3 tools/guides/build.py --check` と `python3 tools/guides/test_build.py` で再現性と変換ロジックを検証する。意図した差分を別途レビューする。
2. 各 HTML をオフライン（`file://`）で直接開き、正本と本文・表・図解・版・基準日・出典・権利を照合する。PC と狭幅で長い URL の折り返し、表の横スクロール、図解の可読性、Tab・Enter による本文移動・目次・印刷、相互参照と原本保存を確認する。開発者ツールでエラーと外部リクエストがないことを確認する。
3. 各 PDF で表の右端、図解の収まり（`break-inside: avoid`）、改ページ、白紙、白黒の判読性を確認する。公開前は `CONTRIBUTING.md` に従い `tools/check_publication.py` で新規履歴と全成果物を機械検査し、結果・未確認点を記録する。ポータルの導線と公開状況は `tools/portal/build.py --check` と `tools/portal/test_build.py` で別途確認する。
