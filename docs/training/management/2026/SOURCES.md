# 管理職向け研修 標準版 v1.2　出典と講師用補足

照合日 2026年12月17日。対象は普通地方公共団体の執行機関を想定した研修。地方自治法上の義務主体と個人情報保護法の適用主体は異なる。議会等で使用する際は適用法令・条例を別途確認する。以下のページ番号は本文の番号。

## 標準版 v1.2 の演習と図版（2026年12月31日改訂）

本文07・11・16・17・20の相談、名簿の閲覧権限、声かけ、分担、指示は架空の例です。担当者や期限は所属先で決めてください。法令・統計等の基準日は変更していません。

研修イラスト集 v1.0（© 2026 LGUG-jp and contributors、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)）から次の図を使用しました。本文で状況を説明するため、各図の説明を省き、装飾用に変更しました。

- 本文07：[資料を手にした相談](https://github.com/LGUG-jp/lg-security-lab/blob/45c2d95a65d9794d69b98dfa4cd75b04c592dadd/tools/slides/assets/scenes/consult.svg)
- 本文11：前任者に[名札を着けた職員](https://github.com/LGUG-jp/lg-security-lab/blob/45c2d95a65d9794d69b98dfa4cd75b04c592dadd/tools/slides/assets/people/staff.svg)、中央に[氏名欄のある名簿](https://github.com/LGUG-jp/lg-security-lab/blob/45c2d95a65d9794d69b98dfa4cd75b04c592dadd/tools/slides/assets/documents/list.svg)、後任者に[資料を読み合わせる人](https://github.com/LGUG-jp/lg-security-lab/blob/45c2d95a65d9794d69b98dfa4cd75b04c592dadd/tools/slides/assets/people/reader.svg)

## 02　AIの利用と対応時間

- [IPA『AIセキュリティ短信』2026年11月号 p.7](https://www.ipa.go.jp/digital/ai/security/rcu1hd0000007gji-att/2026-5_1113.pdf#page=7) と [12月号 p.5](https://www.ipa.go.jp/digital/ai/security/rcu1hd0000007gji-att/2026-6_1211.pdf#page=5) の本文を確認。脆弱性発見の迅速化や複数組織を狙ったAIツール利用の報告がある。自動化の程度には不確実性がある。すべての攻撃が自動化されたとは言えない。代理担当を決めるのは実務上の提案。
- 旧版の国家サイバー統括室「AI性能の高度化を踏まえたサイバーセキュリティ対策の強化について」（2026年5月18日）は各府省庁向け。検索結果で表題・宛先と一部を確認したが、PDFの直接取得を再現できず本版の参照先から外した。自治体への直接の義務とは扱わない。

## 03　PHPの被害事例

[IPAの注意喚起](https://www.ipa.go.jp/security/security-alert/2024/alert_20240705.html)（2024年7月5日公開、同月12日更新）で、CVE-2024-4577を悪用した攻撃による被害の確認を明記。対象はPHP全般ではない。[脆弱性情報](https://github.com/advisories/GHSA-vxpp-6299-mxw3)では、Windows上のApacheとPHP-CGIの組合せで、特定のバージョン・文字コード設定等が関係する。個別の該当判定は最新のベンダー情報に基づき保守担当と行う。市民講座等の例は架空で、当該業務で実被害があったという意味ではない。

## 04　地方自治法と施行規則

[地方自治法](https://laws.e-gov.go.jp/law/322AC0000000067)の条文と[令和6年法律第65号](https://www.shugiin.go.jp/internet/itdb_housei.nsf/html/housei/21320240626065.htm)の改正文・附則第1条、第3条を照合。旧出典表の一括した施行日を分ける。

| 時点 | 根拠 | 管理職に伝える点 |
|---|---|---|
| 2024年9月26日施行 | 第244条の5第2項。改正法附則第1条本文・第3条 | 普通地方公共団体が情報システムの適正利用のために必要な措置を講じる。 |
| 2026年4月1日施行 | 第244条の6第1・2項。改正法附則第1条第2号 | 議会、長その他の執行機関がそれぞれ方針を策定し、必要な措置を講じる。策定・変更後は遅滞なく方針を公表する。個々の課長に独立の公表義務を課す規定ではない。 |
| 2027年7月1日施行予定 | [令和8年総務省令第80号の新旧対照表等 pp.2–4](https://public-comment.e-gov.go.jp/pcm/download?seqNo=0000316475#page=2) 第16条の3第1項、附則第1・2項 | 8項目の細目。施行時に現存する情報システム等と実施中の業務委託について、第5号と第7号は従前の例による。既存の義務や他の6項目まで免除されるわけではない。 |

第1項ただし書の適用除外と附則の経過措置は別。所定のネットワークに直接・間接に接続されず、かつ個人情報を多量に保有しない普通地方公共団体及び公安委員会についてはただし書を参照。個別判断は法務・情報システム担当と行う。[将来施行版](https://laws.e-gov.go.jp/document?lawid=322M40000008029_20270701_508M60000008080)の動的表示は本文取得ができず、総務省の改正資料で照合した。

## 09・10・17　個人情報と初動

[個人情報保護法](https://laws.e-gov.go.jp/law/415AC0000000057)の関係規定は個人情報保護委員会事務局『個人情報の保護に関する法律についての事務対応ガイド（行政機関等向け）』令和8年12月一部改正版の掲載条文・解説で確認。以下は冊子のページ番号。PDF表示上は表紙を含めて1ページ進む。

- **09**　[4-1、pp.66–68](https://www.ppc.go.jp/files/pdf/261201_koutekibumon_jimutaiou_guide.pdf#page=67)（法第61条）と[4-8-5、pp.148–150](https://www.ppc.go.jp/files/pdf/261201_koutekibumon_jimutaiou_guide.pdf#page=149)（安全管理措置）。事務の遂行に必要な場合に限り、目的をできる限り特定し、必要な範囲を超えて保有しない。保存期間満了だけで廃棄を確定しない。保存延長、移管、廃棄の決定権者は自団体の規程で確認する。
- **10**　[4-8-9、pp.155–156](https://www.ppc.go.jp/files/pdf/261201_koutekibumon_jimutaiou_guide.pdf#page=156)（法第66条）。再委託の条件、定期報告・監査、事故時の対応、契約終了時の消去・返却に関する事項を確認。利用者一覧との照合や改善期限の設定は研修上の実践例。確認する資料は契約に応じて決める。
- **17**　[4-8-11、pp.157–158](https://www.ppc.go.jp/files/pdf/261201_koutekibumon_jimutaiou_guide.pdf#page=158)。疑いを認識したら時間のかかる調査に先立って内部報告し、被害拡大防止に当たる。3役への分担は研修用の例であり、自団体の規程、連絡経路と権限を優先する。
- **16から17への講師補足**　[4-4-1、p.94](https://www.ppc.go.jp/files/pdf/261201_koutekibumon_jimutaiou_guide.pdf#page=95) と [4-4-2、pp.99–100](https://www.ppc.go.jp/files/pdf/261201_koutekibumon_jimutaiou_guide.pdf#page=100)。行政機関等の保有個人情報について、本人が100人を超える漏えい等又はそのおそれは報告対象の一類型。500人分の名簿の事例では、添付の有無や情報の性質、保護措置等を確認し、法第68条に基づく委員会報告と原則必要な本人通知の手続を速やかに所管部署へつなぐ。例外・代替措置は要件を確認する。100人以下でも他の類型に該当し得る。人数で内部報告を遅らせない。公表判断は別に行う。

## その他のページ

01・05〜08・11〜16・18〜20は架空事例・実演・実務上の提案。14は模擬実演。コピーだけで安全と判断せず、正式な公開手順を確認する。外部リンクの実機での到達性、法令の施行状況、各団体の権限・手順は研修の実施前にも確認する。

[旧版 v0.2 の出典・確認状況](https://github.com/LGUG-jp/lg-security-lab/blob/49ba6a671cafc49be19517b4dc0608c596eb4a85/docs/training/management/2026/SOURCES.md) ／ [旧版 v0.1 の出典・確認状況](https://github.com/LGUG-jp/lg-security-lab/blob/ac3d411945eaad3dab6ec406bd5286493ae1f348/docs/training/management/2026/SOURCES.md)
