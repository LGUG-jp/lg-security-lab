# 自治体職員のための ICT・情報セキュリティ基礎研修　全国共通版の出典

フル版、短縮版、要点版の巻末で使う出典の正本です。
表紙の盾と若葉は、初版企画・制作の @yu-k5 による[原案の序章](https://github.com/LGUG-jp/lg-security-lab/blob/d2028d994e3a0fbecc2a1f65dbdfaaeb284c7991/tools/slides/newcomer/slides/序章.html)の図を、共通基盤の表紙に合わせて配置しました。
32「外部サービスの利用相談」の図は、研修イラスト集 v1.0 の[相談場面](https://github.com/LGUG-jp/lg-security-lab/blob/d7c4e7561654ae01fc30275380f903503f112ce5/tools/slides/assets/scenes/consult.svg)（© 2026 LGUG-jp and contributors、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)）です。本文で状況を説明するため、図の説明を省き、装飾用に変更しました。
番号はページ順ではなく本編の管理番号です。
本編に該当項目を収録しない版でも、同じ参考資料を参照できます。
資料の閲覧にはインターネット接続が必要です。

## 基準日と照合範囲

- [原案 v0.1](https://github.com/LGUG-jp/lg-security-lab/blob/d2028d994e3a0fbecc2a1f65dbdfaaeb284c7991/tools/slides/newcomer/SOURCES.md)の内容基準日は令和 8 年 12 月 27 日、原案での照合日は同月 27〜28 日です。
- 令和 8 年 12 月 29 日に原案の巻末 8 区分、管理番号 01〜38 の台帳と比較試作 v0.6 を照合し、下記の公開資料の該当箇所を確認しました。
  総務省 PDF の 106 頁（機密性・完全性・可用性の定義）と 107 頁（情報資産の範囲）は、通しページで確認しました。
  31 の漫画「SNS への投稿」は、写真の背景から場所が分かる例と投稿前の確認を参照しました。教材の写真と場面は研修用の作例です。
  製品の実機操作、個別の事例と原資料の対応、各団体の規程や設定は確認対象外です。
- 「総務省 PDF」は総務省『[地方公共団体における情報セキュリティポリシーに関するガイドライン](https://www.soumu.go.jp/main_content/001068239.pdf)』令和 8 年 3 月版（3 月 27 日改定）の通しページです。
  原案に加え、比較試作が参照した 12・13 の 60 頁と 156〜161 頁、13 の J-LIS 資料、34・35 の 68 頁を併記しました。
- 個人情報保護委員会の行政機関等編は個人情報保護法が令和 8 年 12 月、特定個人情報が令和 7 年 6 月の一部改正版です。
  職場内の第一報と、組織が法令に基づいて行う外部報告は別です。
  ガイドラインの例文、調達例、研修用の手順は全国一律の法令上の義務ではありません。
  分類、報告経路、外部サービスの利用は所属先の規程と手順に従ってください。
- Windows、Excel、Outlook 等の操作は基準日時点の例です。
  製品の版や管理設定によって手順は異なります。

## 制作と利用条件

初版企画・制作：@yu-k5（[原案 PR #146](https://github.com/LGUG-jp/lg-security-lab/pull/146)）。
配布元：[LGUG-jp「LG-Security-Lab」](https://github.com/LGUG-jp/lg-security-lab)。
共通基盤への移行にあたり、教材の作成者が原案の文章、図、演習の進め方を編集し、説明と解説を複数のページに分けました。

- 12・13 の模式図と 19 の表は教材の作成者が総務省 PDF を基に再構成しました。
  19 は 56、132〜133 頁の図表 22 や注 1 を基に分類を要約し、研修用の例を加えました。
  重要性Ⅲの「微妙な影響」は 133 頁の表現です。
  [総務省の利用条件と適用除外](https://www.soumu.go.jp/menu_kyotsuu/policy/tyosaku.html)、[公共データ利用規約（第 1.0 版）](https://www.digital.go.jp/resources/open_data/public_data_license_v1.0)を参照してください。
- 20 の執務室は生成 AI で作成した架空の画像です。
  32〜36 の標準事例は複数の公表資料を基に、業務、人数、会話などを組み替えた架空の場面です。
  団体の特定を避けるため個別の出典は掲載せず、各事例を原資料と直接照合することはできません。
  下記は制度や操作などの参考資料です。
- Copyright (c) 2026 LGUG-jp and contributors。本文、講師ノート、図解、画像のうち LGUG-jp と寄稿者が許諾できる部分は [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) で利用できます。
  再利用時は著作者、出典、ライセンスへのリンク、変更の有無を示し、既存の変更表示を残してください。
  コードは MIT License です。再配布時は著作権表示と許諾文を残してください。
  第三者の資料、商標、フォント、各団体が追加した内容にはそれぞれの利用条件が適用されます。

## 01　PC の機器・マウス・キー操作

- 機器の図と操作例は研修用です。
- [Windows のキーボード ショートカット](https://support.microsoft.com/ja-jp/accessibility/windows/keyboard-shortcuts-in-windows)

## 02　拡張子・二重拡張子

- [Windows の一般的なファイル名拡張子](https://support.microsoft.com/ja-jp/windows/experience/storage-filemanagement/common-file-name-extensions-in-windows)

## 03　CSV と Excel

- [ブックをテキスト形式で保存する](https://support.microsoft.com/ja-jp/excel/save-a-workbook-to-text-format-txt-or-csv)
- [先頭のゼロおよび大きい数値の保持](https://support.microsoft.com/ja-jp/excel/keeping-leading-zeros-and-large-numbers)

## 04　ショートカット

- [Windows のキーボード ショートカット](https://support.microsoft.com/ja-jp/accessibility/windows/keyboard-shortcuts-in-windows)
- [クリップボードの使用](https://support.microsoft.com/ja-jp/windows/apps/using-the-clipboard)

## 05　障害の連絡

- [総務省 PDF 68](https://www.soumu.go.jp/main_content/001068239.pdf#page=68)

## 06　情報セキュリティ・機密性・完全性・可用性

- [総務省 PDF 45](https://www.soumu.go.jp/main_content/001068239.pdf#page=45)
- [総務省 PDF 106](https://www.soumu.go.jp/main_content/001068239.pdf#page=106)
- [IPA 重要情報を扱うシステムの要求策定ガイド・用語一覧](https://www.ipa.go.jp/digital/kaihatsu/t6hhco0000006s3t-att/system-youkyu-guide.pdf#page=43)

## 07　ポリシーの文書体系

- [総務省 PDF 17](https://www.soumu.go.jp/main_content/001068239.pdf#page=17)

## 08　手順省略の習慣化

- [IPA NEWS Vol.66（令和 6 年 5 月号）：内部不正・持ち出しの対策と多忙時の注意力](https://www.ipa.go.jp/about/ipanews/ipanews202405.html)

## 09　名簿の誤掲載・第一報

- [総務省 PDF 68](https://www.soumu.go.jp/main_content/001068239.pdf#page=68)
- [個人情報保護委員会 個人情報保護法ガイドライン（行政機関等編）5-4](https://www.ppc.go.jp/personalinfo/legal/guidelines_administrative/)

## 10　LGWAN・LGWAN-ASP

- [J-LIS 総合行政ネットワーク](https://www.j-lis.go.jp/lgwan/cms_15.html)
- [J-LIS「LGWAN-ASPの種類」](https://www.j-lis.go.jp/lgwan/asp/kinds/cms_15353441.html)

## 11　自治体情報セキュリティクラウド

- [総務省 PDF 154](https://www.soumu.go.jp/main_content/001068239.pdf#page=154)

## 12　三層分離と特定通信

- [総務省 PDF 139](https://www.soumu.go.jp/main_content/001068239.pdf#page=139)
- [総務省 PDF 140](https://www.soumu.go.jp/main_content/001068239.pdf#page=140)
- [厚生労働省 合同WT第2回資料5（2023年11月）8頁・PMH連携例](https://www.mhlw.go.jp/content/12512000/001189082.pdf#page=8)
- [総務省 PDF 60](https://www.soumu.go.jp/main_content/001068239.pdf#page=60)

## 13　４モデルと配置例

- [総務省 PDF 146](https://www.soumu.go.jp/main_content/001068239.pdf#page=146)
- [総務省 PDF 154](https://www.soumu.go.jp/main_content/001068239.pdf#page=154)
- [総務省 PDF 159](https://www.soumu.go.jp/main_content/001068239.pdf#page=159)
- [総務省 PDF 161](https://www.soumu.go.jp/main_content/001068239.pdf#page=161)
- [内閣府掲載資料（2023年4月）2頁・α、β、β′の比較](https://www8.cao.go.jp/kisei-kaikaku/kisei/meeting/wg/2210_05common/230420/common09_0202.pdf#page=2)
- [総務省 PDF 156〜161](https://www.soumu.go.jp/main_content/001068239.pdf#page=156)
- [J-LIS「LGWAN-ASP について」（令和 6 年 3 月 28 日更新）](https://www.j-lis.go.jp/lgwan/asp/cms_15041.html)

## 14　３つの業務環境

- [総務省 PDF 60](https://www.soumu.go.jp/main_content/001068239.pdf#page=60)
- [総務省 PDF 145](https://www.soumu.go.jp/main_content/001068239.pdf#page=145)
- [e-Gov 監査項目案 67頁・画面転送の例](https://public-comment.e-gov.go.jp/pcm/download?seqNo=0000288615#page=67)

## 15　画面転送と無害化

- [総務省 PDF 145](https://www.soumu.go.jp/main_content/001068239.pdf#page=145)
- [総務省 PDF 146（画面転送）](https://www.soumu.go.jp/main_content/001068239.pdf#page=146)

## 16　メール無害化の４例

- [総務省 PDF 145](https://www.soumu.go.jp/main_content/001068239.pdf#page=145)
- [統計センター 入札説明書（2024年12月）89頁](https://www.nstac.go.jp/sys/files/nyusatsus20241204.pdf#page=89)
- [同91頁（5）添付除去・URL通知の調達例](https://www.nstac.go.jp/sys/files/nyusatsus20241204.pdf#page=91)

## 17　情報資産とリスク

- [総務省 PDF 46](https://www.soumu.go.jp/main_content/001068239.pdf#page=46)
- [総務省 PDF 107](https://www.soumu.go.jp/main_content/001068239.pdf#page=107)
- [総務省 PDF 108（印刷物）](https://www.soumu.go.jp/main_content/001068239.pdf#page=108)

## 18　氏名のない受付一覧

- [個人情報保護委員会 個人情報保護法ガイドライン（行政機関等編）4-2-1（定義）・5-4（漏えい等）](https://www.ppc.go.jp/personalinfo/legal/guidelines_administrative/)
- [特定個人情報の適正な取扱いに関するガイドライン（行政機関等編）用語の定義](https://www.ppc.go.jp/legal/policy/my_number_guideline_gyosei/)

## 19　機密性・重要性

- [総務省 PDF 56](https://www.soumu.go.jp/main_content/001068239.pdf#page=56)
- [総務省 PDF 132](https://www.soumu.go.jp/main_content/001068239.pdf#page=132)
- [総務省 PDF 133](https://www.soumu.go.jp/main_content/001068239.pdf#page=133)

## 20　執務室の間違い探し

- [総務省 PDF 66](https://www.soumu.go.jp/main_content/001068239.pdf#page=66)
- [総務省 PDF 69](https://www.soumu.go.jp/main_content/001068239.pdf#page=69)
- [IPA 情報漏えい対策のしおり](https://www.ipa.go.jp/security/guide/ps6vr70000007pkg-att/05_roei.pdf#page=8)
- [総務省 PDF 197（メモの保管）](https://www.soumu.go.jp/main_content/001068239.pdf#page=197)

## 21　書類と端末の扱い

- [総務省 PDF 59](https://www.soumu.go.jp/main_content/001068239.pdf#page=59)
- [総務省 PDF 66](https://www.soumu.go.jp/main_content/001068239.pdf#page=66)
- [総務省 PDF 69](https://www.soumu.go.jp/main_content/001068239.pdf#page=69)
- [Windows のキーボード ショートカット](https://support.microsoft.com/ja-jp/accessibility/windows/keyboard-shortcuts-in-windows)

## 22　私物機器とソフトウェア

- [総務省 PDF 65〜66](https://www.soumu.go.jp/main_content/001068239.pdf#page=65)
- [総務省 PDF 74](https://www.soumu.go.jp/main_content/001068239.pdf#page=74)
- [地方公共団体における情報セキュリティポリシーに関するガイドライン](https://www.soumu.go.jp/main_content/001068239.pdf)

## 23　個人 ID とパスワード

- [総務省 PDF 69〜70](https://www.soumu.go.jp/main_content/001068239.pdf#page=69)
- [総務省 PDF 197](https://www.soumu.go.jp/main_content/001068239.pdf#page=197)

## 24　多要素認証と報告

- [総務省 PDF 65](https://www.soumu.go.jp/main_content/001068239.pdf#page=65)
- [総務省 PDF 68](https://www.soumu.go.jp/main_content/001068239.pdf#page=68)
- [多段階認証、多要素認証](https://www.ipa.go.jp/security/10threats/ps6vr7000000auzz-att/yougoyashikumi_2022.pdf#page=6)
- [リスク検出とは](https://learn.microsoft.com/ja-jp/entra/id-protection/concept-identity-protection-risks)

## 25　業務メール

- [従来の Outlook でメール メッセージに返信または転送する](https://support.microsoft.com/ja-jp/outlook/reply-to-or-forward-an-email-message)

## 26　To・Cc・Bcc

- [Outlook for Windows の Bcc 欄](https://support.microsoft.com/ja-jp/outlook/mail/show-hide-and-view-the-bcc-blind-carbon-copy-field-in-outlook-for-windows)
- [総務省 PDF 74（複数人への送信）](https://www.soumu.go.jp/main_content/001068239.pdf#page=74)

## 27　不審メール

- [メールの見かけ上の送信元情報を安易に信じないで](https://www.ipa.go.jp/security/anshin/attention/2021/mgdayori20210921.html)
- [情報セキュリティ10大脅威 2023 解説書（PDF 62ページ）](https://www.ipa.go.jp/security/10threats/ps6vr70000009r2f-att/kaisetsu_2023.pdf#page=62)
- [総務省ガイドライン（令和８年３月版 ⅱ-28）](https://www.soumu.go.jp/main_content/001068239.pdf#page=68)

## 28　共有先と必要な情報

- [行政機関等による保有個人情報の適正な取扱いのためのポイント（PDF 13ページ）](https://www.ppc.go.jp/files/pdf/PD_point.pdf#page=13)

## 29　非表示と削除

- [行・列の表示と非表示](https://support.microsoft.com/ja-jp/excel/get-started/hide-or-show-rows-or-columns)
- [ワークシートの表示と非表示](https://support.microsoft.com/ja-jp/excel/hide-or-unhide-worksheets)
- [PDFの墨消しと非表示情報の削除](https://helpx.adobe.com/jp/acrobat/desktop/protect-documents/redact-pdfs/redacting-sanitizing.html)
- [一般職員向け研修（確認時v1.2）→ 目次 → 16「PDFの黒塗り漏れ（実演）」](https://lgug-jp.github.io/lg-security-lab/training/general/2026/R8_security_common_view.html)

## 30　生成 AI の入力・出力

- [生成 AI サービスの利用に関する注意喚起等（令和 5 年 6 月 2 日）（行政機関等の項）](https://www.ppc.go.jp/files/pdf/230602_alert_generative_AI_service.pdf#page=2)
- [行政の進化と革新のための生成 AI の調達・利活用に係るガイドラインの概要（2.0 版、令和 8 年 6 月）](https://www.digital.go.jp/assets/contents/node/basic_page/field_ref_resources/8b8d1635-cea3-4d36-bb9a-bac732779d1e/a493c7f4/20260612_meeting_executive_guideline_08.pdf#page=4)

## 31　SNS の写り込み

- [個人情報保護委員会「SNSへの投稿」](https://www.ppc.go.jp/files/pdf/comic_literacy02.pdf#page=1)
- [個人情報保護委員会「プライバシー啓発資料」（写真・位置情報）](https://www.ppc.go.jp/news/privacy_awareness_week/PAW2021/)

## 32　画像の利用条件・外部サービス

- [文化庁『AIと著作権』46〜47頁（生成と公表）](https://www.bunka.go.jp/seisaku/chosakuken/pdf/93903601_01.pdf#page=47)
- [インターネットの安全・安心ハンドブック 第７章 シャドーIT](https://security-portal.cyber.go.jp/guidance/pdf/handbook/handbook-07.pdf#page=6)
- [文化庁「他人の著作物を利用したい場合など」](https://www.bunka.go.jp/seisaku/chosakuken/seidokaisetsu/chosakukensha_fumei/)

## 33　業務外の閲覧

- 業務に必要な範囲での利用とアクセス権限について、所属先の個人情報取扱規程とシステム利用手順を参照。
- [個人情報保護委員会｜ガイドライン（行政機関等編）](https://www.ppc.go.jp/personalinfo/legal/guidelines_administrative/)

## 34　誤送信・サポート詐欺の初動

- [IPA：偽警告への対応（令和 7 年 4 月 3 日更新）](https://www.ipa.go.jp/security/anshin/attention/2024/mgdayori20241119.html)
- [IPA：従業員の初動対応の規定（令和 8 年 5 月 14 日更新）](https://www.ipa.go.jp/security/economics/practices_navi/practice228.html)
- [総務省 PDF 68](https://www.soumu.go.jp/main_content/001068239.pdf#page=68)

## 35　事故の第一報

- [IPA：従業員の初動対応の規定（令和 8 年 5 月 14 日更新）](https://www.ipa.go.jp/security/economics/practices_navi/practice228.html)
- [個人情報保護委員会 個人情報保護法ガイドライン（行政機関等編）5-4](https://www.ppc.go.jp/personalinfo/legal/guidelines_administrative/)
- 職場内の第一報の連絡先・手順は所属先で確認。外部への法定報告の判断とは区別する。
- [総務省 PDF 68](https://www.soumu.go.jp/main_content/001068239.pdf#page=68)

## 36　電話での本人確認

- 本人・代理人の確認方法、電話で回答できる範囲は所属先の窓口応対手順と個人情報取扱規程を参照。

## 37　自団体の事例（任意）

- 標準は振り返り用。変更する際は、研修で利用できる資料を選び、出典と利用条件を確認し、実施団体で記録する。

## 38　普段からの心構え

- 所属先の情報セキュリティポリシー、事故対応手順、報告先と不在時の連絡経路を確認。
