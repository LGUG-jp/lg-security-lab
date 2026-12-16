# コンテンツ設計

更新日：2026-12-17 / 設計 Issue #8、ポータル拡張 #10

## 目的と非目標

自治体職員が必要な研修、自己点検、内部監査、実務支援を容易に見つけて利用できることを主目的とする。研究・解説はこれらの根拠を充実させる。特定のテーマ・製品をポータルの主題としない。現行の一般職員研修と配布URLを維持する。大規模フレームワークや全面的な既存教材改修は対象外。

## 情報設計

| 主分類 | 内容 | 配置 |
|---|---|---|
| セキュリティ研修 | 一般職員、管理職、技術担当、テーマ別 | `docs/training/` |
| 自己点検 | 職員・所属・システム管理者向け | `docs/self-assessment/` |
| 内部監査 | 実施要領、チェックリスト、報告・フォロー | `docs/audit/` |
| 実務支援ツール | 台帳、チェック、試算、入力・出力 | `docs/tools/` |
| 実務ガイド・解説 | 法制度・技術・運用 | `docs/guides/` |
| 様式・参考資料 | 配布様式、出典リンク | `docs/templates/`, `docs/references/` |
| 研究・技術検証 | 国際動向、公開検証結果、研究ノート | `docs/research/` |

テーマ（AI脆弱性診断、法制度、自治体ネットワーク、インシデント対応等）は横断分類。 `docs/topics/<slug>/index.html` は各主分類の成果物へのリンクを集約する。同一資料は一箇所に置く。未着手テーマはロードマップ・Issueで管理し、空ディレクトリ、ダミー、壊れたリンクを作らない。

## ポータル

- 現行のネイビー/ティール、既存CSS、静的HTML、レスポンシブ・スキップリンク・キーボード操作を継承する。
- ヒーローは現在のプロジェクト理念。続いて主分類のカード、テーマ別導線、研究・動向、更新情報、参加・利用条件を配置する。新着は実際の追加・改訂に基づく。
- 既存研修の閲覧・編集・ダウンロードへの導線とURLを維持する。
- 公開済み／準備中の区分を明示する。公開物がない場合はロードマップへ案内する。
- コンテンツのタイトル、概要、対象者、テーマ、版、情報基準日、公開状態、形式、関連資料を明示。初期段階は静的な一覧で足りる。量が増えた場合に限り、共通メタデータによる生成・検索を検討する。

## 初期テーマパッケージ：AI脆弱性診断（#9）

初期収録 #9 は公開審査済みMarkdown5点のみ（PR #23で収録済み）。残るExcel3点・PowerPoint1点は #16〜#19 で内容・機能・権利・Office実機の確認とHTML/Web版の制作を併せて行い、責任者の承認後に個別収録する。非公開資料・原本・作業記録は公開リポジトリへ収録しない。移行前に責任者が対象版を明示し、権利、検証状況、公開前機械検査、配布物の埋め込み・非表示領域等を確認する。

| 資料 | 配置先 |
|---|---|
| 01_initial-hearing-and-adoption-guide.md | `docs/guides/ai-vulnerability/` |
| 02_ai-vulnerability-assessment-practical-guide.md | 同上 |
| 03_low-cost-and-inhouse-ai-guide.md | 同上 |
| 04_mic-13-services-comparison-guide.md | 同上 |
| 05_ciso-executive-overview.md | 同上 |
| local-gov-initial-hearing-sheet.xlsx | `docs/tools/ai-vulnerability/hearing/` |
| local-gov-responsibility-and-contract-sheet.xlsx | `docs/tools/ai-vulnerability/contract/` |
| local-gov-low-cost-self-check-sheet.xlsx | `docs/tools/ai-vulnerability/low-cost/` |
| ai-security-training-slides.pptx | `docs/training/topics/ai-vulnerability/2026/` |

テーマページは `docs/topics/ai-vulnerability/index.html`。現時点では実務ガイドと関連する一般職員向け研修にリンクし、研修・Excel・Webツールは収録後に追加する。法制度テーマは `docs/topics/governance/index.html` とし、08ガイドと関連研修を案内する。AI脆弱性診断をトップの特別な固定枠にしない。

#10ではトップに種類別一覧を置き、収録済みMarkdownはGitHub閲覧リンクと原本保存（相対URL）の導線を提供する。専用HTML閲覧ページは #11 で実装し、正本Markdownを変更せずに閲覧導線を切り替える。新規コンテンツの収録後は一覧・テーマ・更新情報を実際の公開状態に合わせて更新する。

## 追加研究の初期成果物

| Issue | 成果物の候補 |
|---|---|
| #12 | `docs/guides/governance/08_local-government-cybersecurity-governance-guide.md` |
| #13 | `docs/guides/architecture/07_local-government-security-architecture-guide.md` |
| #14 | `docs/research/global-threats/2026/06_global-cyber-threat-and-ai-security-trends.md` |
| #20 | `lab/methodology/` に検証計画、公開結果は `docs/research/technical-validation/` |

番号は初期資料群からの識別子であり、サイト全体の閲覧順や優先順位を規定しない。将来の研究報告は基準日・版・期間を明確に管理する。公開情報に基づく研究は二重の公開/非公開版を設けない。

## 編集正本・配布物

- 公開版移行後は GitHub が公開資料の正本。MarkdownからHTMLを生成する場合は開発時変換とし、HTMLの独立編集を避け、再生成手順を管理する。既存研修HTMLは現行編集方式を維持する。
- Excelは現行仕様・安定IDを基準にWeb入力/判定の仕様を明文化する。ExcelとWeb出力の期待値・空欄・異常系を照合し、改定時の正本をIssueで明示する。JSON化は実装段階で必要十分に行う。
- 新規研修は承認済みPPTXとノートからHTMLを構成し、編集正本・同期方法を明示。配布時の権利表示、出典、版を維持する。
- Office形式の配布物は実機受入と公開前検査を行う。未検証を検証済みとしない。
- オリジナルの文書・教材・様式は CC BY 4.0、実装は MIT（第三者素材は個別条件）。AI生成素材は来歴・権利・利用条件を確認する。

## 技術・安全要件

GitHub Pagesの `docs/` 構成を維持。公開サイトにアクセスできない閉域端末向けにはHTML単体または必要ファイル一式を配布する。CDN、外部API、外部フォント、解析タグに依存しない。入力ツールはブラウザ内処理、Excel出力・印刷・ローカルJSON保存/再読込、外部送信なし、無断永続化なしを基本とする。ファイル再読込時の形式・値検証、安全なテキスト描画、表計算の数式注入対策を行う。入力データや自治体の実構成を公開Issueへ投稿しない。

共通部品は必要性に応じて段階整備し、現時点で不要な依存・複雑なビルド/CIを追加しない。実装は #10〜#11、#16〜#19 で行う。正式公開は #3 と CONTRIBUTING の検査・人の承認に従う。
