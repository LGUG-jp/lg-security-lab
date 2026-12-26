# 三層分離における AI 生成コードの持ち込み前静的ガードレール検証（再現手順）

本ディレクトリには、Issue #118 の Phase 2（独立技術検証 02）で使用した合成データ生成スクリプト、事前確定正解表、および完全オフライン静的ガードレール検証スクリプトを収録しています（[lab/methodology/README.md](../methodology/README.md) 準拠）。
実在の自治体システム・実業務データ・認証情報は一切含みません。

## 収録ファイル

- [ground_truth.json](ground_truth.json)：初回の正解表 v1.0.0 に必要ファイル一覧と C12 の説明修正を反映した v1.0.1（12 ケースの期待判定は変更なし）
- [setup_fixtures.py](setup_fixtures.py)：12 ケースの合成データ（`cases/`）を初期化するスクリプト
- [run_guardrails_validation.py](run_guardrails_validation.py)：Python 標準ライブラリのみで条件 A（単純正規表現スキャン）と条件 B（AST・HTML 解析＋`.txt` 偽装・難読化・品質検査）を各 2 回実行するスクリプト
- [test_guardrails_validation.py](test_guardrails_validation.py)：フィクスチャ生成・集計不変条件・再現性を確認する単体テスト

## 安全に再現する手順

以下のコマンドはすべて **リポジトリルート** で実行します。本スクリプトは Python 3 標準ライブラリのみを使用し、外部通信や対象外ディレクトリへの書き込みを行いません。

### 1. 事前確認と隔離

- 実行対象が合成データ（`lab/ai-generated-code-guardrails/cases/`）のみであることを確認してください。
- 通信遮断が可能な環境では、外部通信を遮断した隔離環境（例：`unshare -rn` 等）で実行してください。想定外のエラーや異常出力が生じた場合は直ちに処理を停止し、出力ディレクトリを保全して原因を確認します。

### 2. 合成データの初期化とオフライン実行

```bash
python3 lab/ai-generated-code-guardrails/setup_fixtures.py
python3 lab/ai-generated-code-guardrails/run_guardrails_validation.py \
  --condition both \
  --runs 2 \
  --out-dir /tmp/ai-guardrails-validation-runs
```

必要なファイルが欠落または空の場合は集計前に終了コード 2 で停止します。前回の JSON が残っていても採用しないでください。初期化時は cases/ 配下を削除して再生成するため、合成データ以外は置かないでください。

### 3. 単体テストの実行

```bash
python3 -m unittest discover -s lab/ai-generated-code-guardrails -p "test_*.py" -v
```

検証結果・三層分離での無害化除外（例外持込）に関する整理・適用限界の詳細は [独立技術検証報告 02](../../docs/research/technical-validation/02_ai-generated-code-guardrails-validation.md) を参照してください。
