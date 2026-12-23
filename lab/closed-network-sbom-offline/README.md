# 閉域・オフライン環境における SBOM 生成および脆弱性 DB 持ち込み突合検証（再現手順）

本ディレクトリには、Issue #83 の第2部（独立技術検証）で使用した合成データ生成スクリプト、事前確定正解表、およびオフライン実行スクリプトを収録しています（`lab/methodology/README.md` 準拠）。実在の自治体システムや実データは一切含みません。

## 収録ファイル

- `ground_truth.json`：実行前に確定した 8 ケース（`C01`〜`C08`）の正解表（`v1.0.0`）
- `setup_fixtures.py`：8 ケースの合成データ（`cases/`）を初期化するスクリプト
- `run_offline_validation.py`：完全オフラインオプションで CycloneDX SBOM 生成と脆弱性突合を 2 回実行するスクリプト

## 安全に再現する手順

### 1. 準備フェーズ（オンライン側想定）
Trivy（検証時は `v0.77.0`）を導入し、公開脆弱性 DB をローカルキャッシュへ取得します。

```bash
trivy image --download-db-only --cache-dir /tmp/trivy-offline-cache
tar -czf /tmp/trivy-db-bundle.tar.gz -C /tmp/trivy-offline-cache db
sha256sum /tmp/trivy-db-bundle.tar.gz /tmp/trivy-offline-cache/db/trivy.db
```

### 2. 合成データの初期化とオフライン実行（閉域側想定）
持ち込んだ `trivy-db-bundle.tar.gz` を検証環境の `/tmp/trivy-offline-cache` に展開したうえで、外部通信を行わないオフラインモードで実行します。

```bash
python3 lab/closed-network-sbom-offline/setup_fixtures.py
python3 lab/closed-network-sbom-offline/run_offline_validation.py \
  --trivy-bin "$HOME/.local/bin/trivy" \
  --cache-dir /tmp/trivy-offline-cache \
  --out-dir /tmp/closed-network-sbom-runs \
  --runs 2
```

検証結果の詳細は `docs/research/technical-validation/01_offline-sbom-vuln-matching.md` を参照してください。
