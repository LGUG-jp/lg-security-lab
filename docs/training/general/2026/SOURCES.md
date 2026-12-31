# 出典・確認状況（令和8年度 一般職員向け研修）

## 現行版の出典（全国自治体共通版 v1.4）

本文13・14・20は、[研修イラスト集 v1.0](https://github.com/LGUG-jp/lg-security-lab/tree/abdd262e292b7c970f9e81431da1e94667960e5b/tools/slides/assets)の documents/folder.svg、devices/phone.svg、scenes/call.svg を使用。© 2026 LGUG-jp and contributors、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本文に説明があるため装飾用に変更した。やり取りは研修用の架空の例。

本文01は2026年12月30日に再照合。その他の行は下記の従来の確認記録を引き継ぐ。

確認・取得試行日：2026年12月16日。実装環境で取得制限があった資料は、別環境で原文を照合できた範囲を「別環境確認」として追記した。確認できなかった事項は各行に明記した。資料との照合は責任者による承認を意味しない。研修上の行動例、所属先の規程、法的義務を区別する。

|本文ページ|主張・基準日|資料と該当箇所|照合結果と残る確認|
|---|---|---|---|
|01|上場企業とその子会社が公表した個人情報の漏えい・紛失事故。2026年1〜11月、全原因。|[東京商工リサーチ TSRデータインサイト「止まらない情報漏えい、問われるデータの「持ち方」＝2026年を振り返って（4）」](https://www.tsr-net.co.jp/data/detail/1203679_1527.html)（2026年12月28日公表）、図「情報漏えい・紛失 2026年 件数推移」|1月から順に9、11、12、13、13、8、13、11、18、112、369件。1〜11月計589件は月別値の合算（教材側で算出、年間確定値ではない）。10月は[11月9日の速報](https://www.tsr-net.co.jp/data/detail/1203409_1527.html)の109件から、12月28日公表図の112件に更新。漏えいした情報の件数や人数ではなく、自治体の事故発生率も示さない。|
|02|複数組織への攻撃でのAI利用と一部自動化の報告|[IPA「AIセキュリティ短信」2026年12月号 p.5](<https://www.ipa.go.jp/digital/ai/security/rcu1hd0000007gji-att/2026-6_1211.pdf#page=5>)|別環境確認。複数組織を標的としたAIツールの利用例と、攻撃の一部を自動化したとの報告を確認。自動化の程度には不確実性がある。不審なメール・通知の早期報告は研修上の推奨。|
|03|PHP実行環境の脆弱性、特定条件での影響、提供の前倒し|[PHP公式 2026-10-21](<https://github.com/php/web-php/blob/f6d1f0861dd7c81cde3ebfa859de78c57077b08d/public/archive/entries/2026-10-21-5.xml>) 冒頭・Who is at risk、[The PHP Foundation 同日](<https://github.com/ThePHPF/thephp.foundation/blob/47abe7f11c7e1d537077a330d71230bab49b384a/source/_posts/2026-10-21-todays-php-security-release-and-how-were-strengthening-php-security.md>) Leak and disrupted disclosure、[IPA「PHP2shell」](https://www.ipa.go.jp/security/security-alert/2026/alert20261022.html)、[JPCERT-AT-2026-0033](https://www.jpcert.or.jp/at/2026/at260033.html) 概要|発行元原稿確認。Web要求を処理する実行環境、修正版公開の予定を10月22日から21日へ1日前倒し。機器メーカーの提供日とは別。別環境確認。IPAの呼称とJPCERT/CCの注意喚起番号、両者の対象（CVE-2026-109618、CVE-2026-109619）を確認。|
|03|PHP使用率67.3％（教材の基準は2026年12月）|[W3Techs PHP](<https://w3techs.com/technologies/details/pl-php>) Usage|別環境確認。2026年12月16日閲覧時、サーバー側の言語が判明したサイトに占めるPHPの使用率は67.3％。日次更新のため、全サイトの比率や脆弱性の影響を受けた割合として扱わない。調査方法の詳細は未確認。|
|03|悪用の確認|[米CISA KEV 2026.12.11版](<https://github.com/cisagov/kev-data/blob/1f882a9b12d36d6d3d0d29e6b0a02ddba7b501cb/known_exploited_vulnerabilities.json>) CVE-2026-109618、109619|両項目の登録日は2026-10-26。実際の悪用は確認できるが、個別製品の被害時期や地域を示す資料ではない。|
|03|製品別の事例。2026年10月23日の修正提供から10月30日の観測開始まで7日間|[Check Point社公式発表](<https://blog.checkpoint.com/security/security-advisory-active-exploitation-of-php2shell-and-local-privilege-escalation/amp/>) 対象製品・修正提供日・観測時系列|別環境確認。Observed Attacks 等で同社製品の修正提供10月23日、攻撃観測開始10月30日、未適用機器への侵入を確認。PHP本体の公開日とは別。観測開始を最初の被害日とはせず、地域・漏えいは推定しない。|
|04|改正前のガイドライン、2026-04-01施行、主体別の方針策定・措置・公表|[地方自治法](<https://laws.e-gov.go.jp/law/322AC0000000067>) 第244条の5第2項・第244条の6、[国の会議資料 p.5](<https://www.cyber.go.jp/pdf/council/cs/cs_expert/04/04reference1-3.pdf#page=5>)|別環境確認。改正前のガイドラインは技術的助言。第244条の5第2項は適正利用に必要な措置、第244条の6は議会・長その他の執行機関ごとの方針策定、方針に基づく措置、策定・変更後の遅滞ない公表を規定。2026年12月16日、別環境で[衆議院掲載・令和6年法律第65号](https://www.shugiin.go.jp/internet/itdb_housei.nsf/html/housei/21320240626065.htm)附則第1条・第3条を確認。第244条の5第2項は一般施行日（2024年9月26日）から適用。第244条の6に係る改正規定は附則第1条第2号により2026年4月1日施行。|
|05|2027-07-01施行予定、8項目と取組例|[地方自治法施行規則・将来施行版](<https://laws.e-gov.go.jp/document?lawid=322M40000008029_20270701_508M60000008080>) 第16条の3第1項、[文部科学省資料 p.20](<https://gkz781swok1ivzu2.www.mext.go.jp/content/20261006-mxt_jogai02-000050817_04.pdf#page=20>)|別環境確認。文部科学省資料p.20で2027年7月1日施行予定、8項目、⑤・⑦の経過措置を確認。右側の取組例は教材上の例。|
|05|⑤技術的対策・⑦委託等の経過措置|令和8年総務省令第80号附則、上記施行規則・説明資料|別環境確認（文部科学省資料p.20）。施行時に現存する情報システム等及び実施中の業務委託は⑤・⑦について従前の例による。同資料の第1にある対象団体等の適用除外と、第3の経過措置を区別する。2026年12月16日、別環境で[総務省公表資料](<https://public-comment.e-gov.go.jp/pcm/1040?CLASSNAME=PCM1040&Mode=1&id=145210706>)の[令和8年総務省令第80号新旧対照表](<https://public-comment.e-gov.go.jp/pcm/download?seqNo=0000316475>) pp.2〜4を確認。第16条の3第1項の8項目、附則第1項の2027年7月1日施行、同第2項の⑤・⑦の経過措置を確認。対策不要とはならない。第16条の3第1項ただし書の適用除外は、所定のネットワークに直接にも間接にも接続されず、かつ個人情報を多量に保有しない普通地方公共団体及び公安委員会。|
|08|2026-11-06 総行サ第94号「ウェブシステム等に対する不正アクセス事案を踏まえた対応について」1（3）・（5）|[滝沢市公開抜粋](<https://www.city.takizawa.iwate.jp/uploads/public/pages_0000006122_00/%E6%B0%B4%E9%81%93%E6%96%99%E9%87%91%E5%BE%B4%E5%8F%8E%E6%A5%AD%E5%8B%99%E3%83%97%E3%83%AD%E3%83%9D%E3%83%BC%E3%82%B6%E3%83%AB%EF%BC%88R8%EF%BC%89/%E8%B3%AA%E5%95%8F%E3%81%AB%E5%AF%BE%E3%81%99%E3%82%8B%E5%9B%9E%E7%AD%94%E6%9B%B8%EF%BC%88R8.12.9%EF%BC%89/%E5%8F%82%E8%80%83%E8%B3%87%E6%96%99%EF%BC%88%E7%B7%8F%E8%A1%8C%E3%82%B5%E7%AC%AC94%E5%8F%B7%E3%83%BB%E9%96%A2%E4%BF%82%E9%83%A8%E5%88%86%E6%8A%9C%E7%B2%8B%EF%BC%89.pdf>)|別環境確認。公開抜粋の1（3）で対象条件、診断・修正と新規調達時の二択、1（5）で委託先提供分への適用を確認。新規調達の条件は対象システムに限定。|
|08|旧版の参照履歴・関連資料|v1.0は上記に加えて「注2」を参照。[緊急対策パッケージ p.3](https://www.mhlw.go.jp/content/001767068.pdf#page=3) は関連資料|注2は別環境で照合済み。公開抜粋で確認できない定義は教材に掲載しない。関連資料は通知本文の代用にしない。非公開原本は登録しない。|
|07、09〜13、15、19、20|利用承認、棚卸し、照会、最小化、権限解除、管理者ID、報告|[NIST SP 800-53 Rev.5 5.2.0](<https://github.com/usnistgov/oscal-content/blob/5006f18c8047643eaa70e35dd0d20a58bcc41856/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json>) 2026-10-22版 AC-20、CM-8、SI-2、SI-12、AC-2、AC-6(2)、IA-2、AC-7、IR-6|一般的な管理策との対応を確認。自治体に対する法的根拠ではない。回答期限、途中報告、相談先、業務データの入力可否などは所属先の手順で確定する。|
|13〜15|権限の見直し・管理者IDの保護|[IPA「中小企業の情報セキュリティ対策ガイドライン」第4.0版 PDF 33〜34ページ](<https://www.ipa.go.jp/security/guide/sme/ug65p90000019cbk-att/sme_guideline_v4.0.pdf#page=33>)|別環境確認。PDF 33ページでIDの発行・変更・削除と異動時の権限見直し、34ページで多要素認証、管理者権限でのリモート接続等の接続元制限・端末要件、ログオン試行回数の制限を確認。管理者IDと日常用IDの使い分けは上記AC-6(2)を参照。|
|14|多要素認証・不審通知|[Microsoft 認証要素](<https://github.com/MicrosoftDocs/entra-docs/blob/4d5ae24bc0e7250519985840a65535e7073daac4/docs/identity/authentication/concept-mfa-howitworks.md>) 2025-03-04、[Microsoft 設定](<https://learn.microsoft.com/ja-jp/entra/identity/authentication/howto-mfa-mfasettings>) の[公式英語原稿](https://github.com/MicrosoftDocs/entra-docs/blob/main/docs/identity/authentication/howto-mfa-mfasettings.md) 2026-02-27 Report suspicious activity|知識・所持・生体の区分と身に覚えのない要求の報告機能を公式原稿で確認。日本語ページは未取得。情報システム担当への報告は研修上の手順例。端末の指紋解除のみでサービスの多要素認証が成立するとは限らない。|
|16、19|墨消しの適用、非表示情報の確認・削除|[Adobe Acrobat 公式手順](<https://helpx.adobe.com/jp/acrobat/using/removing-sensitive-content-pdfs.html>)、[PyMuPDF 1.26.5 Page.apply_redactions](<https://github.com/pymupdf/PyMuPDF/blob/024872a922b7e0c153dd55919ae86fe2936af022/docs/page.rst>)、[Document.scrub](<https://github.com/pymupdf/PyMuPDF/blob/264747cac7ef8c590137b26d8c2d6364645fa77e/docs/document.rst>)、[Adobe「第5章 PDFの保護」](https://helpx.adobe.com/jp/acrobat/using/hayawakari-005.html)|別環境確認。Adobeの解説で墨消しの適用、非表示情報の確認・削除と保存を確認。PyMuPDFでも指定と適用は別の処理。画像部分は目視も必要。利用製品で保存後に再確認する。|
|17、18|廃止・再取得の注意と過去の案内|[JPRS「ドメイン名の廃止に関する注意」](<https://jprs.jp/registration/suspended/>)|別環境確認。「ドメイン名を廃止する前に」で、廃止後一定期間を経て第三者が登録できること、外部リンク等が残るリスクを確認。QRコード・SNS等は教材の確認例。更新日と個別ドメインの再登録可能日は未確認。|

表紙は番号なし、06は研修内容の整理。第三者アイコンの来歴・ライセンスは[変更履歴](CHANGELOG.md)と両HTMLの「出典・ライセンス」に記載。

## v1.0 の初期台帳（参照履歴）

本台帳は初期収録済みのHTMLに記載された主な出典を転記した確認用の初期版です。記載されている数値・法令・資料名・日付・リンク先が正確であることを独立に確認したものではありません。教材全体の網羅的な照合は [Issue #2](https://github.com/LGUG-jp/lg-security-lab/issues/2) で行います。

| 該当箇所（見出し・内容） | HTML内の出典表記 | URL（HTMLに記載済みのもののみ） | 基準日等（HTML記載） | 確認日・状況 |
| --- | --- | --- | --- | --- |
| 個人情報漏えいの統計 | 東京商工リサーチ「上場企業『個人情報漏えい』、過去最悪を更新」 | 未記録 | 2026年1〜10月速報値 | 未確認 |
| PHP・脆弱性情報 | W3Techs、The PHP Foundation、IPA「PHP2shell」、JPCERT-AT-2026-0033 | 未記録 | W3Techs：2026年12月、The PHP Foundation：10月21日 | 未確認 |
| 地方自治法改正 | 地方自治法第244条の5第2項・第244条の6、総務省「地方自治法改正の概要（サイバーセキュリティ関係）」 | 未記録 | 未記録 | 未確認 |
| 地方自治法施行規則 | 地方自治法第244条の5第2項、地方自治法施行規則第16条の3第1項、令和8年総務省令第80号附則 | 未記録 | 未記録 | 未確認 |
| 総務省通知・関連資料 | 総務省通知（令和8年11月6日付け総行サ第94号）1（3）・（5）、注2／関連資料「サイバーセキュリティ緊急対策パッケージ」 | [HTMLに記載された関連資料リンク](https://www.mhlw.go.jp/content/001767068.pdf#page=3)（通知そのもののURLは未記録） | 令和8年11月6日（通知の表記） | 未確認 |

## 更新方法

- 教材の全ページを確認し、出典が必要な主張・数値・事例を追加する。複数の根拠は必要に応じて行を分け、スライド番号、資料名、URL、公表日・施行日・調査時点、確認日と結果を記録する。
- 一次情報を優先し、参照できない場合や根拠と本文が一致しない場合は未確認・要修正として扱う。
- 引用・第三者素材の利用条件も確認し、必要な権利表示を保持する。教材を更新した際は変更履歴と両版を整合させる。
