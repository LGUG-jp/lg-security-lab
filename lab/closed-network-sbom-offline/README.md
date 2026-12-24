# 閉域・オフライン環境における SBOM 生成および脆弱性 DB 持ち込み突合検証（再現手順）

本ディレクトリには、Issue #83 の第 2 部（独立技術検証）で使用した合成データ生成スクリプト、事前確定正解表、およびオフライン実行スクリプトを収録しています（[lab/methodology/README.md](../methodology/README.md) 準拠）。
実在の自治体システムや実データは一切含みません。

## 収録ファイル

- [ground_truth.json](ground_truth.json)：実行前に確定した 8 ケース（`C01`〜`C08`）の正解表（`v1.0.0`）
- [setup_fixtures.py](setup_fixtures.py)：8 ケースの合成データ（`cases/`）を初期化するスクリプト
- [run_offline_validation.py](run_offline_validation.py)：更新確認と利用統計送信を抑止する設定で CycloneDX SBOM 生成と脆弱性突合を条件 A・条件 B で実行するスクリプト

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

実行前に検証環境側で外部通信を遮断し、遮断設定と通信ログを記録してください。遮断を確認できない場合は開始せず、想定外の通信があれば停止して記録を保全します。初回観測後に `--skip-version-check` と `--disable-telemetry` を追加し（[Trivy 公式資料](https://trivy.dev/docs/latest/guide/advanced/telemetry/)、2026年12月23日確認）、隔離環境（`unshare -rn` + `iptables`）で両条件各 2 回の再実測を完了しています（詳細は検証報告を参照）。

持ち込んだ `trivy-db-bundle.tar.gz` のハッシュを照合して展開したうえで、閉域側で条件 A（`trivy fs` 一律実行）および条件 B（Debian ケースのみ一時コピーへ `/etc/debian_version` を付与し `trivy rootfs` 実行）を各 2 回実行します。

```bash
sha256sum /tmp/trivy-db-bundle.tar.gz
# オンライン側で記録した値と別経路で照合し、不一致なら展開せず中止する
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

## 第 1.2 版 追加検証（`C03` 2×2 切り分け・実サーバ規模ベンチマーク）

`run_phase2_benchmark.py` は、`C03` の 2×2 要因切り分け（`fs` vs `rootfs` × `/etc/debian_version` 有無）および 500 / 1,500 / 3,000 パッケージの合成 Debian 12 + Python + Node サーバ構成に対する処理時間・プロセス単位最大 RSS メモリ（`os.wait4`）・再現性を計測します。

```sh
python3 lab/closed-network-sbom-offline/setup_fixtures.py
python3 lab/closed-network-sbom-offline/run_phase2_benchmark.py \
  --cache-dir /path/to/trivy-cache \
  --runs 2 \
  --scales 500,1500,3000
```

第1.3版では、いずれかの処理が失敗した場合は失敗として記録し、再現性は判定保留（`null`）とします。1回のみの場合も判定保留です。2回以上の成功結果が一致した場合だけ `true` とします。件数は重複を含む検出行数です。実行時は前節と同じ通信遮断と確認手順を適用してください。
