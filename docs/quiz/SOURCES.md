# 理解度テストの出典と設問の前提

問題ごとの根拠は [問題バンク](data/) の `source` に記録しています。資料名、該当箇所、確認日と、外部資料の場合は収録した URL を参照してください。`related_materials` は受験後に読み返す教材です。解説を補う別の教材も含みます。

## 2027.01.7 で追加した設問

2027年1月1日に各教材を照合しました。教材は判断の観点を学ぶための参照先です。設問のメール、経路、契約条件、記録、日時や金額はすべて架空で、例示した期限や手順は各設問の中でのみ適用します。

| 問題 | 教材と該当箇所 | 練習する判断 |
|---|---|---|
| gov-107 | [新入職員向け ICT・情報セキュリティ基礎研修 フル版 v1.1｜本文27（不審メールと庁内の連絡先での確認）](../training/newcomer/2026/full/R8_newcomer_security_view.html) | 利用更新を促すメールと庁内で定めた手続きの食い違いを見つける |
| gov-108 | [新入職員向け ICT・情報セキュリティ基礎研修 フル版 v1.1｜本文34・35（誤送信の初動と第一報での件数確認）](../training/newcomer/2026/full/R8_newcomer_security_view.html) | 誤送信した名簿の人数と配信先の件数を分けて報告する |
| gov-109 | [新入職員向け ICT・情報セキュリティ基礎研修 フル版 v1.1｜本文27（送信済みの依頼と返信の照合）](../training/newcomer/2026/full/R8_newcomer_security_view.html) | 返信に含まれる変更依頼を元の依頼への回答と区別する |
| gov-110 | [新入職員向け ICT・情報セキュリティ基礎研修 フル版 v1.1｜本文25・28（転送する過去のやり取りと共有先ごとに必要な情報）](../training/newcomer/2026/full/R8_newcomer_security_view.html) | 転送先に共有できない過去のやり取りを引用文から外す |
| gov-111 | [新入職員向け ICT・情報セキュリティ基礎研修 フル版 v1.1｜本文16（メール無害化と添付ファイルの届き方）](../training/newcomer/2026/full/R8_newcomer_security_view.html) | 添付の変換記録から受信したファイルの元の形式を特定する |
| arch-043 | [ネットワーク 第8章C｜接続方式と冗長構成の確認](../guides/architecture/07_local-government-security-architecture-guide.html#section-32) | 保守時間帯に使える回線が残らない拠点を特定する |
| arch-044 | [ネットワーク 5.3｜接続先とテナントの制限](../guides/architecture/07_local-government-security-architecture-guide.html#section-18) | クラウドの接続経路と利用する組織の両方から申請を判定する |
| arch-045 | [ネットワーク 第8章A｜保守用の接続点の把握](../guides/architecture/07_local-government-security-architecture-guide.html#section-30) | 保守契約の終了に合わせて廃止する接続を経路単位で選ぶ |
| arch-046 | [ネットワーク 第8章C｜接続方式と帯域の確認](../guides/architecture/07_local-government-security-architecture-guide.html#section-32) | 回線を共用する拠点の同時通信量から不足する帯域を求める |
| arch-047 | [ネットワーク 6.2｜監視と記録の突き合わせ](../guides/architecture/07_local-government-security-architecture-guide.html#section-21) | 中継先と処理番号を組み合わせて対象の通信記録を選ぶ |
| gov-112 | [対策計画ガイド｜第2章 そのまま使える照会例](../guides/governance/19_security-action-plan.html#section-5)、[対策計画ガイド｜第2章 回答を受けた職員の判断](../guides/governance/19_security-action-plan.html#section-6) | 時間外の加算条件をそろえて訓練費を比較する |
| gov-113 | [対策計画ガイド｜第3章 財政担当に渡す積算根拠](../guides/governance/19_security-action-plan.html#section-10) | 交付が未決定の補助金と確定した財源を分けて積算する |
| gov-114 | [対策計画ガイド｜第4章 契約担当と合意しておく条件](../guides/governance/19_security-action-plan.html#section-13) | 再委託の承認範囲を委託先と作業内容の組で確かめる |
| gov-115 | [対策計画ガイド｜第4章 仕様書に書く作業と成果物の例](../guides/governance/19_security-action-plan.html#section-12) | 訓練計画の変更後に必要な再確認と承認を判定する |
| gov-116 | [自治体CSIRT｜2.4 委託先・クラウド事業者との連絡・責任分界](../guides/governance/14_municipal-csirt-setup-and-operation-guide.html#section-11) | 操作記録の保存期間と提出期限を仕様書と契約案で照合する |
| gov-117 | [自治体CSIRT｜4.2 インシデント初動受付・トリアージ記録票](../guides/governance/14_municipal-csirt-setup-and-operation-guide.html#section-20) | 発見・受付・措置の時刻を区別して記録する |
| gov-118 | [自治体CSIRT｜2.4 委託先・クラウド事業者との連絡・責任分界](../guides/governance/14_municipal-csirt-setup-and-operation-guide.html#section-11) | 保全の対象時間に重なるログを特定する |
| gov-119 | [自治体CSIRT｜3.2 有事の初動トリアージと横展開チェック](../guides/governance/14_municipal-csirt-setup-and-operation-guide.html#section-14) | 共通の認証基盤を使う別業務の確認先を絞る |
| gov-120 | [自治体CSIRT｜4.2 インシデント初動受付・トリアージ記録票](../guides/governance/14_municipal-csirt-setup-and-operation-guide.html#section-20) | 送付済みと受領確認済みを区別して引き継ぐ |
| gov-121 | [自治体CSIRT｜4.2 インシデント初動受付・トリアージ記録票](../guides/governance/14_municipal-csirt-setup-and-operation-guide.html#section-20) | 操作した端末と貸出記録だけでは操作者を断定できないと判断する |

## 2027.01.4 で改訂した設問

2027年1月1日に次の教材と照合しました。氏名、メールアドレス、接続区分と許可経路、金額、契約条件はすべて架空です。

| 問題 | 教材と該当箇所 | 照合する資料 |
|---|---|---|
| gov-016 | [新入職員研修 フル版](../training/newcomer/2026/full/R8_newcomer_security_view.html) 本文25 返信と転送の宛先 | メールの下書きと依頼台帳 |
| arch-024 | [ネットワーク実務ガイド](../guides/architecture/07_local-government-security-architecture-guide.html#section-30) 第8章 A ネットワーク構成 | 業務別の許可経路図と端末の移設記録 |
| gov-096 | [対策計画ガイド](../guides/governance/19_security-action-plan.html#section-6) 第2章 回答を受けた職員の判断 | 見積書と保守契約の対象作業・利用残数 |

## 2027.01.3 で追加した設問

2027年1月1日に以下の教材と照合しました。8テーマから各5問を作成しました。設問の金額・期限・契約条件や庁内の役割は架空の例です。実務では自団体の規程や契約を確認し、海外の事例や技術検証の結果を使う際は、対象と前提条件を照らし合わせてください。

| 問題 | 教材と該当箇所 | 練習する判断 |
|---|---|---|
| gov-090 | [対策計画ガイド](../guides/governance/19_security-action-plan.html#section-10) 第3章 財政担当に渡す積算根拠 | 初回だけの費用と毎年の費用を分けて複数年の支出を見積もる |
| gov-091 | [対策計画ガイド](../guides/governance/19_security-action-plan.html#section-9) 第3章 同じ期間・範囲で比較する | 再訓練の期限から必要な実施回数を選ぶ |
| gov-092 | [対策計画ガイド](../guides/governance/19_security-action-plan.html#section-10) 第3章 財政担当に渡す積算根拠 | 職員の延べ時間を追加支出と分けて伝える |
| gov-093 | [対策計画ガイド](../guides/governance/19_security-action-plan.html#section-6) 第2章 回答を受けた職員の判断、[対策計画ガイド](../guides/governance/19_security-action-plan.html#section-3) 第1章 案件の工程表 | 金額が確定しないまま要求期限が迫ったときの対応を選ぶ |
| gov-094 | [対策計画ガイド](../guides/governance/19_security-action-plan.html#section-2) 第1章 比較する前にそろえるもの | 見送り時の代替策と再検討の条件を幹部に示す |
| gov-095 | [対策計画ガイド](../guides/governance/19_security-action-plan.html#section-5) 第2章 事業者への照会例 | 予算検討用の照会が作業の発注と誤解されないようにする |
| gov-096 | [対策計画ガイド](../guides/governance/19_security-action-plan.html#section-6) 第2章 回答を受けた職員の判断 | 現契約に含まれる作業を追加見積もりから除く |
| gov-097 | [対策計画ガイド](../guides/governance/19_security-action-plan.html#section-12) 第4章 仕様書の作業と成果物、[対策計画ガイド](../guides/governance/19_security-action-plan.html#section-2) 第1章 復旧目標の例 | 復旧目標を判定できる記録を仕様書で指定する |
| gov-098 | [対策計画ガイド](../guides/governance/19_security-action-plan.html#section-12) 第4章 訓練後の成果物、[対策計画ガイド](../guides/governance/19_security-action-plan.html#section-13) 第4章 契約担当と合意する条件 | 報告書の補正と有料の再訓練を区別する |
| gov-099 | [対策計画ガイド](../guides/governance/19_security-action-plan.html#section-14) 第4章 検収は済んでも対策が残る例 | 訓練の検収後も達成できなかった復旧目標を追跡する |
| gov-100 | [重要インフラガイド](../guides/governance/16_critical-infra-unified-standard-and-ci-csa-guide.html#section-4) 1.1 どの部署に確認するか | 調査票の対象に公営企業が含まれるか依頼元に確かめる |
| gov-101 | [重要インフラガイド](../guides/governance/16_critical-infra-unified-standard-and-ci-csa-guide.html#section-10) 2.3 回答前の確認 | 自己評価の対象期間と業務の両方に合う実績を選ぶ |
| gov-102 | [重要インフラガイド](../guides/governance/16_critical-infra-unified-standard-and-ci-csa-guide.html#section-15) 4.1 健康・安全・環境への影響 | 設備の運転を続ける危険と止める危険を比較する |
| gov-103 | [法制度ガイド](../guides/governance/08_local-government-cybersecurity-governance-guide.html#section-21) 5.3 基本方針と実施手順の切り分け | 基本方針の公表用ファイルと内部の実施手順を区別する |
| gov-104 | [法制度ガイド](../guides/governance/08_local-government-cybersecurity-governance-guide.html#section-20) 5.2 主体別の役割分担モデル | 監査対象の業務から独立した監査担当を選ぶ |
| gov-105 | [AI駆動開発ガイド](../research/ai-driven-dev/2026/12_safe-ai-driven-development-guide.html#section-8) 2.2 AIが読める範囲の統制 | 開発支援AIが自動で読める範囲から実データを外す |
| aiv-015 | [AI駆動開発ガイド](../research/ai-driven-dev/2026/12_safe-ai-driven-development-guide.html#section-12) 3.2 検証のすり抜けと隠れた欠陥 | 自動テストが期待結果と実際の出力を比較しているか確認する |
| aiv-016 | [AI駆動開発ガイド](../research/ai-driven-dev/2026/12_safe-ai-driven-development-guide.html#section-17) 4.3 変更時の再検証 | 入力様式の変更に合わせて既存の集計表を再検証する |
| aiv-017 | [AI駆動開発ガイド](../research/ai-driven-dev/2026/12_safe-ai-driven-development-guide.html#section-12) 3.2 外部の配信元への依存と単一HTMLの確認例 | 単一のHTMLファイルに残る外部依存を見つける |
| gov-106 | [AI駆動開発ガイド](../research/ai-driven-dev/2026/12_safe-ai-driven-development-guide.html#section-17) 4.3 権利関係と利用条件の確認、[AI駆動開発ガイド](../research/ai-driven-dev/2026/12_safe-ai-driven-development-guide.html#section-12) 3.2 ライセンス・著作権リスク | 台帳への登録と第三者の部品を配布できる条件を分けて確認する |
| arch-028 | [ICT-BCPガイド](../guides/governance/17_cyber-ict-bcp-minimum-and-template-guide.html#section-10) 2.3 隔離バックアップ | 本番と同じ権限で消せる遠隔地の複製を見分ける |
| arch-029 | [ICT-BCPガイド](../guides/governance/17_cyber-ict-bcp-minimum-and-template-guide.html#section-10) 2.3 クリーン復旧の実務 | 異常の発見前に作った複製でも侵入時期と照合する |
| arch-030 | [ICT-BCPガイド](../guides/governance/17_cyber-ict-bcp-minimum-and-template-guide.html#section-11) 2.4 住民への周知、[ICT-BCPガイド](../guides/governance/17_cyber-ict-bcp-minimum-and-template-guide.html#section-9) 2.2 住民記録・戸籍・印鑑の代替手段 | 窓口で一時預かりと即日交付の違いを案内する |
| arch-031 | [ICT-BCPガイド](../guides/governance/17_cyber-ict-bcp-minimum-and-template-guide.html#section-17) 4.1 短期の見直しと印刷版の差し替え | 異動後の緊急連絡網を停止時に使う印刷版にも反映する |
| arch-032 | [ICT-BCPガイド](../guides/governance/17_cyber-ict-bcp-minimum-and-template-guide.html#section-9) 2.2 庁内基盤の復帰後の対応 | 代替連絡手段に残った決定と資料を正式な保存先に戻す |
| arch-033 | [地方版ASMガイド](../guides/governance/18_local-asm-operation-guide.html#section-12) 3.1 指定管理者が運営するサイト、[地方版ASMガイド](../guides/governance/18_local-asm-operation-guide.html#section-13) 3.2 所管課と運営先の記録 | 施設の運営者と市の所管課を区別して記録する |
| arch-034 | [地方版ASMガイド](../guides/governance/18_local-asm-operation-guide.html#section-13) 3.2 証明書の更新主体、[地方版ASMガイド](../guides/governance/18_local-asm-operation-guide.html#section-9) 2.2 地方版ASMの通知窓口と個人依存の防止 | 電子証明書の更新担当と期限の通知先を確かめる |
| arch-035 | [地方版ASMガイド](../guides/governance/18_local-asm-operation-guide.html#section-9) 2.2 外部から観測できる範囲の限界 | 外部からの確認とログイン後の権限確認を分ける |
| arch-036 | [地方版ASMガイド](../guides/governance/18_local-asm-operation-guide.html#section-22) 5.2 検出時と定例会の役割 | 検出日を起点に初回照会と定例確認の時期を分ける |
| arch-037 | [地方版ASMガイド](../guides/governance/18_local-asm-operation-guide.html#section-15) 4.1 対策済みと判断した根拠の管理 | 版の表示を変えずに行った修正の根拠を記録する |
| arch-038 | [閉域環境ガイド](../research/closed-network/2026/09_closed-network-security-practical-guide.html#section-3) 第2章 限定外部通信の考え方、[更新運用ガイド](../research/closed-network/2026/10_closed-network-patch-and-update-operations-guide.html#section-11) 3.3 更新と一般閲覧の用途の分離 | 更新先だけに通信できる端末と一般のウェブ閲覧を区別する |
| arch-039 | [更新運用ガイド](../research/closed-network/2026/10_closed-network-patch-and-update-operations-guide.html#section-10) 3.2 自動更新機能と配布方法 | 自動更新機能のない業務ソフトに配布方法を割り当てる |
| arch-040 | [更新運用ガイド](../research/closed-network/2026/10_closed-network-patch-and-update-operations-guide.html#section-3) 2.1 非推奨化の意味と更改時の確認 | 非推奨の発表と現行機能のサポート終了を区別する |
| arch-041 | [技術検証報告01](../research/technical-validation/01_offline-sbom-vuln-matching.html#section-8) 合成データの処理時間と試行時の記録例 | 合成データで測った処理時間と現場の作業負荷を分ける |
| arch-042 | [技術検証報告01](../research/technical-validation/01_offline-sbom-vuln-matching.html#section-9) 第4章 事前の想定と検出結果の違い | 事前の予想と測定結果の差から原因を断定しない |
| gth-011 | [国際脅威ガイド](../research/global-threats/2026/06_global-cyber-threat-and-ai-security-trends.html#section-18) 5.2 外部アプリへの権限承認 | 正規の画面でも外部アプリに与える権限を確かめる |
| gth-012 | [国際脅威ガイド](../research/global-threats/2026/06_global-cyber-threat-and-ai-security-trends.html#section-18) 5.2 偽のエラー表示による操作の誘導 | ウェブ画面が求める端末の修復操作を中止する |
| gth-013 | [国際脅威ガイド](../research/global-threats/2026/06_global-cyber-threat-and-ai-security-trends.html#section-8) 3.1 AI利用の実観測と将来予測 | 報告書で実際の観測と今後の予測を分けて伝える |
| gth-014 | [国際脅威ガイド](../research/global-threats/2026/06_global-cyber-threat-and-ai-security-trends.html#section-14) 4.2 悪用の予測指標と比較の限界 | 悪用の予測値と自団体の被害確率を区別する |
| gth-015 | [国際脅威ガイド](../research/global-threats/2026/06_global-cyber-threat-and-ai-security-trends.html#section-26) 9.1 緊急更新後に確認すること、[国際脅威ガイド](../research/global-threats/2026/06_global-cyber-threat-and-ai-security-trends.html#section-15) 4.3 更新前の影響の確認 | 緊急更新が終わっても更新前の影響を確かめる |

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
