# 自治体向け サイバー攻撃想定 ICT-BCP 最小構成ひな型セット（第1.0版）

> **配布元**：LGUG-jp「LG-Security-Lab」（[https://github.com/LGUG-jp/lg-security-lab](https://github.com/LGUG-jp/lg-security-lab)）  
> **関連ガイド**：[サイバー攻撃想定 ICT-BCP 策定・運用 実務ガイド（17）](../../guides/governance/17_cyber-ict-bcp-minimum-and-template-guide.md) ／ [自治体CSIRT 立ち上げ・運用 実務ガイド（14）](../../guides/governance/14_municipal-csirt-setup-and-operation-guide.md)  
> **版・情報基準日**：第1.0版 ／ 2026年（令和8年）12月31日  
> **ライセンス**：[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

本フォルダは、少人数・兼務体制の自治体がランサムウェア等のサイバー攻撃を想定した **最小構成のICT-BCP（業務継続計画）** を短期間で立ち上げるためのひな型および台帳テンプレートを収録しています。いずれも全国一律の法定様式ではなく、各自治体の体制・システム構成・全庁BCPに合わせて `[自団体で設定]` 箇所を書き換えて使う前提です。

## 収録ファイル一覧

| ファイル名 | 内容 | 主な利用者 |
| :--- | :--- | :--- |
| [01_cyber-ict-bcp-minimum-template.md](./01_cyber-ict-bcp-minimum-template.md) | **サイバー攻撃想定 ICT-BCP 最小構成ひな型（本紙）**（発動基準、体制、初動〜復旧タイムライン、紙代替・二重登録防止ルール、クリーン復旧チェックリスト、年次見直し・訓練記録欄つき） | 情報システム担当・CISO・総務／防災担当 |
| [02_critical-systems-rto-rpo-ledger.csv](./02_critical-systems-rto-rpo-ledger.csv) | **重要業務・重要情報システム RTO/RPO・バックアップ・代替運用台帳 CSV**（架空記入例3件入り・UTF-8） | 情報システム担当・各業務主管課 |

## 最小導入の進め方（実務提案）

1. **ステップ1（まず1週間）**：`02_critical-systems-rto-rpo-ledger.csv` を開き、住民生活・生命・財産・公金管理に直結する重要システム上位5〜10件のRTO/RPO、隔離バックアップ有無、保守緊急連絡先、紙代替手段を書き出す。
2. **ステップ2（2〜3週間）**：`01_cyber-ict-bcp-minimum-template.md` の `[自団体で設定]` 箇所を埋め、CISO・統括情報セキュリティ責任者・主要主管課長と発動基準および紙代替の連番ルールを合意する。
3. **ステップ3（定着）**：完成した本紙と台帳CSVを紙に印刷して施錠保管し、年1回・60分の机上訓練と4月異動直後の連絡先更新を定例化する。
