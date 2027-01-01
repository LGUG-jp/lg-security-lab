# 出典と適用範囲

試作 v0.2　初回確認日 2026年12月31日。2027年1月1日にリンクを再点検し、事務対応ガイドの参照先を更新しました。記載は確認した版の資料に基づく演習用の要約です。自治体ごとの規程、契約、ソフトウェア仕様を判定するものではありません。

| 画面 | 参考資料 | 採用した考え方と範囲 |
| --- | --- | --- |
| D01・D03・D05・D08 | 個人情報保護委員会 [個人情報の保護に関する法律についての事務対応ガイド（行政機関等向け）](https://www.ppc.go.jp/files/pdf/261201_koutekibumon_jimutaiou_guide.pdf) 令和8年12月一部改正版、4-8、特に4-8-11「安全管理上の問題への対応」／[掲載ページ](https://www.ppc.go.jp/personalinfo/legal/#gyouseijimu_gl) | アクセスの管理、パスワードの管理、媒体保管、問題やそのおそれの報告、直ちに行える拡大防止。具体的な役職・停止権限は演習用に設定。 |
| D02 | IPA [ビジネスメール詐欺の対策について知る](https://www.ipa.go.jp/security/bec/bec_measures.html) ／ [Emotetへの対策](https://www.ipa.go.jp/security/emotet/measures.html) | メール以外の既知の連絡方法による確認、不審なメールの共有、心当たりのない添付を安易に開かないこと。演習のメールは独自作成。特定の感染や被害を想定していない。 |
| D03・D06～D09 | 個人情報保護委員会 [個人情報の保護に関する法律についてのガイドライン（行政機関等編）](https://www.ppc.go.jp/personalinfo/legal/guidelines_administrative/) 令和8年12月一部改正版、第5章 | 利用目的、保有制限、安全管理措置、委託先がアクセスする範囲と監督、漏えい等の報告。法令上の委員会への報告・本人通知と、職員の庁内第一報は区別した。教材で扱うのは庁内初動。 |
| D04 | 個人情報保護委員会 [生成AIサービスの利用に関する注意喚起等](https://www.ppc.go.jp/files/pdf/230602_alert_generative_AI_service.pdf) 令和5年6月 ／ デジタル庁 [生成AIシステム利活用ルールひな形2.0](https://www.digital.go.jp/assets/contents/node/basic_page/field_ref_resources/8b8d1635-cea3-4d36-bb9a-bac732779d1e/4bbb0c33/20260612_meeting_executive_format_04.pdf) | 行政機関等の利用目的と必要な範囲、入力内容と出力の事実関係の確認。国のひな形を参考にした。公開情報限定は架空の市のルール。 |
| D05 | IPA [情報漏えい対策のしおり](https://www.ipa.go.jp/security/guide/ps6vr70000007pkg-att/05_roei.pdf#page=8) | 離席時のロックと書類保管の基本動作に限定。個別OSの画面や操作方法は再現していない。 |
| D06 | Microsoft [ドキュメント検査による非表示データと個人情報の確認](https://support.microsoft.com/ja-jp/office/collab-files/remove-hidden-data-and-personal-information-by-inspecting-documents-presentations-or-workbooks) | Excelの非表示ワークシートが残り得る点を模擬。検査結果は架空の２ファイルのみ。実製品での全件検出や公開可否を保証しない。 |

v0.2では上表の個人情報保護委員会「事務対応ガイド」4-8-5と4-8-11に照らし、権限の扱いと問題に気づいた後の連絡を見直しました。承認の時刻、誰がどの別件を第一報に添えるか、対応の順に応じた振り返りは、いずれもこの市を想定した演習上の設定です。

## 創作した内容

みなも市、市民講座係、担当者、相談者、所属、会社、業務日程、件数、席・入口の情報、引継ぎや工事の事情、メール、事後の展開はすべて架空。個別の自治体の実例は使用していません。実在組織との関係はありません。

AIの返答は演習で間違いに気づけるように用意した固定文です。サービスへの入力、メールの送信、表計算ファイルの生成・検査、共有リンクの発行・停止、権限変更、電話はすべてその場の表示で再現します。記録の分類はこの教材の対話用で、被害や法令違反の判定基準ではありません。

## 参照した教材と権利

- [LG-Security-Lab](https://github.com/LGUG-jp/lg-security-lab/tree/de0c295ca1e8f37770ba7004b0b28c7076fd11ab) の一般職員・管理職・新入職員向け研修と、[共通スライド基盤 v1.3.0](https://github.com/LGUG-jp/lg-security-lab/tree/de0c295ca1e8f37770ba7004b0b28c7076fd11ab/tools/slides) の色・図解・段階的な説明を参照。基盤への変更はありません。
- 図版 © 2026 LGUG-jp and contributors [研修イラスト集 v1.0](https://github.com/LGUG-jp/lg-security-lab/tree/de0c295ca1e8f37770ba7004b0b28c7076fd11ab/tools/slides/assets/people) の people/lead.svg、people/staff.svg、people/visitor.svg。SVG本体を使用し、CSSで表示寸法と周囲の背景を調整。原図の造形・色は維持。
- 本文・図版は [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。机、架空の市の図柄、会場案内図、アイコン、操作画面は本作で作成。実装は [MIT License](https://github.com/LGUG-jp/lg-security-lab/blob/de0c295ca1e8f37770ba7004b0b28c7076fd11ab/LICENSE)。ライセンス全文をHTML内に収録。
- 初版企画・制作 @yu-k5。制作支援 ChatGPT。個別団体での規程確認、法務面の最終判断、実機による運用確認、研修効果の評価は未実施。
