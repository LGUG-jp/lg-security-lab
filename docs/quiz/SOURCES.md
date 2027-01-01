# 理解度テストの出典と設問の前提

問題ごとの根拠は [問題バンク](data/) の `source` に記録しています。資料名、該当箇所、確認日と、外部資料の場合は収録した URL を参照してください。`related_materials` は受験後に読み返す教材です。解説を補う別の教材も含みます。

## 2027.01.2 で追加した設問

2027年1月1日に以下の教材と照合しました。事例や条件は演習用に作成した架空のものです。実際の手続きや判断は、自団体の条例・規程、所管課の権限、契約の内容に従ってください。研究の観測結果や検証結果は、対象や条件の異なる自団体にそのまま当てはめられません。

| 問題 | 教材と該当箇所 | 練習する判断 |
|---|---|---|
| gov-082 | [新入職員研修（短縮版）](../training/newcomer/2026/short/R8_newcomer_security_view.html) 02 拡張子を表示する実演 | 受け取る予定の形式と添付ファイルの末尾を照合する |
| gov-083 | [新入職員研修（要点版）](../training/newcomer/2026/essentials/R8_newcomer_security_view.html) 34 警告への対処例 | 偽の警告で遠隔操作を許した直後に通信を止めて通報する |
| gov-084 | [情報公開ガイド](../guides/governance/15_system-network-foia-disclosure-guide.html#section-15) 3.2 文書作成段階からの分離設計、[情報公開ガイド](../guides/governance/15_system-network-foia-disclosure-guide.html#section-18) 4.1 対象文書の検索と庁内連携 | 後で部分開示を検討しやすいように文書を分ける |
| gov-085 | [情報公開ガイド](../guides/governance/15_system-network-foia-disclosure-guide.html#section-18) 4.1 庁内連携、[情報公開ガイド](../guides/governance/15_system-network-foia-disclosure-guide.html#section-19) 4.2 請求受領時の確認 | 委託先の意見を受けて開示判断に必要な事実を集める |
| gov-086 | [重要インフラガイド](../guides/governance/16_critical-infra-unified-standard-and-ci-csa-guide.html#section-6) 1.3 自己評価と法令上の手続 | 自己評価の回答後に個別の届出の要否を確認する |
| gov-087 | [政策の実装ギャップ研究](../research/policy-gap/2026/11_policy-implementation-gap-research.html#section-2) 第2章 調査方法と限界 | 公開資料で確認できない対策を未実施と区別する |
| gov-088 | [AI駆動開発ガイド](../research/ai-driven-dev/2026/12_safe-ai-driven-development-guide.html#section-15) 4.1 試作と業務利用の境界、[内製アプリ様式一覧（Markdown）](../templates/ai-driven-dev/README.md) 02 業務利用前チェックリスト | 表計算の試作を給付額の決定に使う前に相談する |
| gov-089 | [AI駆動開発ガイド](../research/ai-driven-dev/2026/12_safe-ai-driven-development-guide.html#section-18) 4.4 既存の野良アプリへの対応、[内製アプリ様式一覧（Markdown）](../templates/ai-driven-dev/README.md) 05 棚卸し・是正手順 | 未登録ツールの業務影響を調べて是正方法を選ぶ |
| arch-025 | [技術検証報告01](../research/technical-validation/01_offline-sbom-vuln-matching.html#section-10) 第5章 保守報告で確認すること | 検出ゼロの報告から照合範囲と情報の鮮度を確かめる |
| arch-026 | [重要インフラガイド](../guides/governance/16_critical-infra-unified-standard-and-ci-csa-guide.html#section-16) 4.2 制御システムの補完措置 | 制御設備の稼働条件に合わせて補完措置を検討する |
| arch-027 | [ICT-BCPガイド](../guides/governance/17_cyber-ict-bcp-minimum-and-template-guide.html#section-9) 2.2 代替運用の具体例、[ICT-BCP様式一覧（Markdown）](../templates/ict-bcp/README.md) 02 重要業務・代替運用台帳 | 代替手段が停止中にも使えるかを確かめる |
| aiv-011 | [AI脆弱性診断研修](../training/topics/ai-vulnerability/2026/ai-vulnerability-training_view.html) 候補絞り込み・必須と希望の条件 | 必須条件の未確認と希望条件の不足を区別する |
| aiv-012 | [AI脆弱性診断研修](../training/topics/ai-vulnerability/2026/ai-vulnerability-training_view.html) 提供形態別の責任分界と横断対象 | クラウド本体の報告書が対象に含めない設備を特定する |
| aiv-013 | [AI脆弱性診断研修](../training/topics/ai-vulnerability/2026/ai-vulnerability-training_view.html) 優先順位・リスク評価と対応可能性の分離 | 危険の大きさと改修のしやすさを分けて幹部に説明する |
| aiv-014 | [技術検証報告02](../research/technical-validation/02_ai-generated-code-guardrails-validation.html#section-4) 第3章 機械検査の限界と業務仕様 | 機械検査の対象外となる業務上の誤りを受入試験で確かめる |
| gth-006 | [国際動向ガイド](../research/global-threats/2026/06_global-cyber-threat-and-ai-security-trends.html#section-6) 2.2 海外公共機関の代表的教訓 | 海外の被害事例を自団体の訓練に生かす |
| gth-007 | [国際動向ガイド](../research/global-threats/2026/06_global-cyber-threat-and-ai-security-trends.html#section-20) 第6章 海外の制度と国内制度、[国際動向ガイド](../research/global-threats/2026/06_global-cyber-threat-and-ai-security-trends.html#section-13) 4.1 海外の更新期限 | 海外機関向けの期限と自団体の対応期限を区別する |
| gth-008 | [国際動向ガイド](../research/global-threats/2026/06_global-cyber-threat-and-ai-security-trends.html#section-10) 3.2 AIによる目的の取り違えとツールの誤用 | 要約した資料に紛れた指示に従って外部送信しない |
| gth-009 | [地方版ASMガイド](../guides/governance/18_local-asm-operation-guide.html#section-12) 3.1 見落とされやすい公開資産、[地方版ASMガイド](../guides/governance/18_local-asm-operation-guide.html#section-13) 3.2 外部公開資産台帳、[国際動向ガイド](../research/global-threats/2026/06_global-cyber-threat-and-ai-security-trends.html#section-3) 1.1 委託先への照会例 | 委託している特設サイトを緊急時の照会対象に含める |
| gth-010 | [国際動向ガイド](../research/global-threats/2026/06_global-cyber-threat-and-ai-security-trends.html#section-19) 5.3 外部部品の供給網と確認記録 | 部品の修正が自団体への納入版にも反映されたか確かめる |

## 2027.01.1 で追加した設問

2027年1月1日に以下の教材と照合しました。業務、時刻、役割、契約条件は演習用の架空例です。自団体での判断には、所属先の規程・契約・担当者の権限を確認してください。

| 問題 | 教材と該当箇所 | 教材から確かめられること |
|---|---|---|
| gov-074 | [一般職員向け研修](../training/general/2026/R8_security_common_view.html) 本文14・20 | 多要素認証と第一報。認証を停止する窓口と再登録の手順は設問内で指定 |
| gov-075 | [新入職員向け研修](../training/newcomer/2026/full/R8_newcomer_security_view.html) 本文28、[自治体CSIRT 4.2](../guides/governance/14_municipal-csirt-setup-and-operation-guide.md) | 共有範囲と、初動で記録する事実 |
| gov-076・079 | [ICT-BCP 2.2・2.4・2.5](../guides/governance/17_cyber-ict-bcp-minimum-and-template-guide.md) | 紙原本との照合、代替できる時間、事業者との復旧条件の確認 |
| gov-077 | [自治体CSIRT 3.4](../guides/governance/14_municipal-csirt-setup-and-operation-guide.md) | 異動時の引継ぎと訓練。出席簿と当番表を照合する補講は応用例 |
| gov-078 | [閉域環境の運用 第6章](../research/closed-network/2026/09_closed-network-security-practical-guide.md) | 更新延期の条件、承認、再評価期限の記録 |
| gov-080 | [ネットワーク 6.2](../guides/architecture/07_local-government-security-architecture-guide.md)、[自治体CSIRT 4.2](../guides/governance/14_municipal-csirt-setup-and-operation-guide.md) | 端末管理と監視記録。機器を交換した後の突き合わせは応用例 |
| gov-081 | [対策計画 第4章](../guides/governance/19_security-action-plan.md)、[ICT-BCP 2.5](../guides/governance/17_cyber-ict-bcp-minimum-and-template-guide.md) | 保守の対象作業、復元完了と業務再開の承認を区別する例 |
| arch-023・024 | [ネットワーク 冒頭・4.3・第8章A](../guides/architecture/07_local-government-security-architecture-guide.md) | データの受け渡し経路と接続点の確認。受付表示と利用可能なネットワーク区分は設問内で指定 |

今回の改訂では、既存問が参照している外部資料の全件再調査は行っていません。図解には既存の[研修イラスト集](../../tools/slides/assets/)を使用しています。教材と図版は © LGUG-jp and contributors、[CC BY 4.0](../../LICENSE-DOCS) です。
