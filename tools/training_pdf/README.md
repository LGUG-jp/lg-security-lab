# 標準版 PDF と Pages の公開手順

対象は一般職員・管理職・新入職員（120分・60分・30分）。閲覧版 HTML とカタログを同一コミットから読み、毎回5版を作る。PDFと生成後のカタログはコミットしない。既存の「詳細・配布物」にリンクを追加する。実ファイル名の末尾にハッシュを付け、旧キャッシュと区別する。

## 再現と確認

リポジトリ直下で実行する。Linux、Python 3.12、[検査手順](../README.md) の Gitleaks 8.30.1、fonts-noto-core・fonts-noto-cjk（Noto Sans CJK JP）・fonts-liberation、poppler-utils を使用。Actions の導入手順は [ワークフロー](../../.github/workflows/verify-portal.yml) を参照。

```sh
python -m pip install playwright==1.57.0 pypdf==6.21.4
python -m playwright install --with-deps chromium
export FONTCONFIG_FILE="$PWD/tools/training_pdf/fonts.conf"
PUBLIC_DOCS="$PWD/docs" python -m unittest discover -s tools/training_pdf -v
python tools/training_pdf/stage.py ../site
```

出力先は未作成のディレクトリ。既存ブラウザを指定する場合は stage.py に --chromium で絶対パスを渡す。結合テストでは CHROMIUM に指定する。PUBLIC_DOCS 未設定時は実教材の結合試験を省略する。

- PRでは配備しない。研修、カタログの研修項目、PDF生成、CI・公開前検査に関わる変更があるときに5版を生成し、検査後の確認用 PDF を training-pdf-proofs に5日間保存する。初回は全5版をダウンロードし、改行、日本語、図、切替・演習、巻末を目視する。サマリーの生成・検査時間とジョブ全体の時間を区別する。
- PRと main 更新時は、変更範囲にかかわらず履歴と `docs/` の秘密情報を検査する。公開を伴わない変更では関連する検査だけを選ぶ。たとえばクイズだけの PR ではリンクと問題データを検証し、クイズのテストを実行する。配備前と手動実行時は全検査を行う。配備履歴の取得自体に失敗した場合は処理を止める。
- 成功0件の場合は全版の理由を実行サマリーに残し、配備前に異常終了する。直前の公開版を維持し、フォントやブラウザーなどの共通環境を確認する。
- 個別の出力・版・用紙・ページ数等の失敗時は当該版のファイルとリンクを作らず、サマリーで確認する。スライド数はカタログの枚数に印刷用付録1枚を加える。旧出力は取り込まない。
- 履歴・docs・出力用カタログ・生成PDFの必須検査が中断、未実施、検出となった場合は配備しない。既存の公開前検査と人の判断は引き続き必要。
- PDFの画像は検査済み単一HTMLの埋め込み素材、フォントはローカルのものを使用する。オフラインの新規ブラウザーコンテキストで追加素材や秘密値を渡さず印刷し、HTMLとPDFのハッシュを照合する。本文・メタデータ・リンクを追加検査し、添付や想定外の動作を拒否する。画像内の文字をOCRで検査する仕組みではない。素材・権利・個人情報の目視確認を省略しない。

## 導入と切り戻し（管理者）

1. Settings → Pages の公開元、ブランチ・フォルダー、URL、HTTPS、環境の保護設定を記録する。従来の運用記録は main の /docs。異なる場合は変更前に手順を再確認する。
2. 初回は TRAINING_PDF_PAGES を未設定のまま PR の成果物を確認する。承認・マージ後、管理者が Pages の Source を GitHub Actions にし、リポジトリ変数 TRAINING_PDF_PAGES を true に設定。Verify Portal & Quiz を main から手動実行する。以後は main の `docs/`、生成手順、CI・公開前検査の変更時に5版を再生成して配備する。公開済みの版と差が残る場合や直近の配備成功を確認できない場合も全検査を行う。PRからの配備は禁止。
3. ポータルのルート、従来の閲覧・編集URL、5版のPDF、クイズ、ガイドを確認する。配備対象は docs のコピー（カタログにリンクを追加）と検査済み PDF だけ。公開先のルートに docs を重ねない。
4. 問題時は変数を削除し、進行中・待機中の配備を止める。Pages の Source を記録した設定に戻す。従来どおりなら Deploy from a branch → main → /docs を選び、再配備後に既存URLとPDFリンクの消失を確認する。必要なら承認を経て変更を revert する。漏えい疑いは [SECURITY.md](../../.github/SECURITY.md) に従う。
