# 自治体向け 安全な AI 駆動開発・内製アプリ管理 様式セット（第1.3版）

> **配布元**：LGUG-jp「LG-Security-Lab」（[https://github.com/LGUG-jp/lg-security-lab](https://github.com/LGUG-jp/lg-security-lab)）
> **関連ガイド**：[自治体における安全な AI 駆動開発の実践研究ガイド（12）](../../research/ai-driven-dev/2026/12_safe-ai-driven-development-guide.md)
> **版・情報基準日**：第1.3版 ／ 2026年（令和8年）12月28日
> **ライセンス**：[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

本フォルダは、自治体が AI 駆動開発（ローカル LLM およびクラウド AI の併用を含む）と職員による内製アプリ運用を安全に回すための **開発ルール・ガイドラインひな形および最小運用様式** を収録しています。いずれも全国一律の規則ではなく、各自治体の情報セキュリティポリシー・体制・規模に合わせて `[自団体で設定]` 箇所を書き換えて使う前提です。

2026年12月28日改訂（第1.3版）。様式 01 に非信頼ディレクトリ起動禁止・メモリ書込み制限（第 8 条）および委託仕様のコスト上限・変更継続把握・高可用性時の代替切替（第 12 条）を追記しました（第1.2版で様式 01・02・04・05 へ反映した関数表・申請フォームの扱い、変更時の再検証、復帰訓練、停止後の再開判断を含む。様式 02・03・04・05 と台帳 CSV の 12 列は変更していません）。高リスクの個人利用は Stage 2 以上として扱います。旧版の台帳は、[様式 04 の記入手順](./04_inhouse-app-ledger-and-lifecycle.md#利用段階の記入と既存台帳の見直し)に沿って確認してください。

## 収録ファイル一覧

| ファイル名 | 内容 | 主な利用者 |
| :--- | :--- | :--- |
| [01_ai-driven-development-guideline-template.md](./01_ai-driven-development-guideline-template.md) | **AI 駆動開発・内製アプリ利用ガイドライン（ひな形）**（別表・委託開発仕様書条項案つき） | 情報政策部門・CAIO / CISO・調達担当 |
| [02_development-and-usage-triage-checklist.md](./02_development-and-usage-triage-checklist.md) | **開発・業務利用可否の判断フロー ＆ 業務利用前チェックリスト**（架空記入例つき） | 作成職員・業務主管課・管理職 |
| [03_ai-generated-code-security-review-criteria.md](./03_ai-generated-code-security-review-criteria.md) | **AI 生成コード セキュリティレビュー基準**（リスク段階別チェック・記録票） | 情報政策部門・開発担当者・受入担当 |
| [04_inhouse-app-ledger-and-lifecycle.md](./04_inhouse-app-ledger-and-lifecycle.md) | **内製アプリ管理台帳（最小項目）＆ 異動・廃止時確認票** | 情報政策部門・業務主管課・管理職 |
| [04_inhouse-app-ledger-template.csv](./04_inhouse-app-ledger-template.csv) | **内製アプリ管理台帳 CSV テンプレート**（架空記入例 2 件入り・UTF-8） | 情報政策部門・業務主管課 |
| [05_shadow-app-inventory-and-remediation-guide.md](./05_shadow-app-inventory-and-remediation-guide.md) | **既存野良アプリの棚卸し・是正手順**（周知文例・4 分類判断基準つき） | 情報政策部門・各課管理職 |

## 小規模自治体向けの最小導入パス（独自提案）

すべてを一度に導入する必要はありません。次の順で小さく始めると運用負担を抑えられます。

1. **ステップ 1（まず 1 週間）**：`02`（判断フロー・チェックリスト）と `04`（台帳 CSV）を使い、相談先と「試作から業務利用へ移る境界」を庁内周知する。
2. **ステップ 2（1〜2 か月）**：`05`（棚卸し手順）で既存の自作ツール・マクロを穏やかに把握し、台帳へ登録する。
3. **ステップ 3（規程・調達への定着）**：`01`（ガイドラインひな形）を自庁の情報セキュリティ実施手順または生成 AI 利用ガイドラインの別紙として整備し、`03`（レビュー基準）を庁内展開や委託開発の検収に適用する。
