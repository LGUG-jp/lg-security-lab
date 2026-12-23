# 閉域・オフライン環境における SBOM 生成および脆弱性 DB 持ち込み突合検証（再現手順）

本ディレクトリには、Issue #83 の第 2 部（独立技術検証）で使用した合成データ生成スクリプト、事前確定正解表、およびオフライン実行スクリプトを収録しています（[lab/methodology/README.md](../methodology/README.md) 準拠）。
実在の自治体システムや実データは一切含みません。

## 収録ファイル

- [ground_truth.json](ground_truth.json)：実行前に確定した 8 ケース（`C01`〜`C08`）の正解表（`v1.0.0`）
- [setup_fixtures.py](setup_fixtures.py)：8 ケースの合成データ（`cases/`）を初期化するスクリプト
- [run_offline_validation.py](run_offline_validation.py)：完全オフラインオプションで CycloneDX SBOM 生成と脆弱性突合を条件 A・条件 B で実行するスクリプト

## 安全に再現する手順

以下のコマンドはすべて **リポジトリルート** で実行します。

### 1. 準備フェーズ（オンライン側想定）

Trivy（検証時は `v0.77.0`）を導入し、公開脆弱性 DB をローカルキャッシュへ取得してアーカイブを作成します。

```bash
trivy image --download-db-only --cache-dir /tmp/trivy-offline-cache
tar -czf /tmp/trivy-db-bundle.tar.gz -C /tmp/trivy-offline-cache db
sha256sum /tmp/trivy-db-bundle.tar.gz /tmp/trivy-offline-cache/db/trivy.db
```

### 2. DB 展開・合成データ初期化・オフライン実行（閉域側想定）

持ち込んだ `trivy-db-bundle.tar.gz` のハッシュを照合して展開したうえで、外部通信を行わないオフラインモードで条件 A（`trivy fs` 一律実行）および条件 B（Debian ケースのみ一時コピーへ `/etc/debian_version` を付与し `trivy rootfs` 実行）を各 2 回実行します。

```bash
mkdir -p /tmp/trivy-offline-cache
tar -xzf /tmp/trivy-db-bundle.tar.gz -C /tmp/trivy-offline-cache

python3 lab/closed-network-sbom-offline/setup_fixtures.py
python3 lab/closed-network-sbom-offline/run_offline_validation.py \
  --condition both \
  --runs 2 \
  --cache-dir /tmp/trivy-offline-cache \
  --out-dir /tmp/closed-network-sbom-runs
```

`trivy` が `PATH` 上にない場合は `--trivy-bin /path/to/trivy` で明示指定してください（未指定時は `PATH` 上の `trivy`、見つからない場合は `~/.local/bin/trivy` を参照します）。
検証結果の詳細は [独立技術検証報告 01](../../docs/research/technical-validation/01_offline-sbom-vuln-matching.md) を参照してください。
