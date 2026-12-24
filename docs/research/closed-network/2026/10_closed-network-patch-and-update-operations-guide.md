# 閉域環境のパッチ・更新運用 実践ガイド（第1版）

- **版数**：第 1 版
- **公開日**：2026年12月24日
- **情報基準日**：2026年12月24日
- **対象読者**：自治体の情報システム担当、インフラ運用担当、保守委託管理担当、管理職・CISO
- **関連資料**：[閉域環境セキュリティ実践研究ガイド（ガイド 09）](./09_closed-network-security-practical-guide.md) ／ [自治体ネットワーク・セキュリティアーキテクチャ 実務ガイド（ガイド 07）](../../../guides/architecture/07_local-government-security-architecture-guide.md) ／ [独立技術検証報告 01：閉域・オフライン環境における SBOM 生成と脆弱性 DB 持ち込み突合の検証](../../technical-validation/01_offline-sbom-vuln-matching.md)

> 本ガイドは、LGUG（Local Government Underground）の有志による自主的な研究資料です。特定の自治体や行政機関による公式見解ではありません。記載した設定・URL・手順は情報基準日時点の公開一次情報に基づいており、実運用にあたっては所属自治体の情報セキュリティポリシーおよび各製品ベンダーの最新公式ドキュメントを確認してください。

## 1. 本ガイドの位置づけと前提

[ガイド 09（閉域環境セキュリティ実践研究ガイド）](./09_closed-network-security-practical-guide.md) では、自治体の閉域環境におけるセキュリティ課題を「完全オフライン」「閉域網中継」「限定外部通信（LBO 等）」の 3 類型で俯瞰しました。

本ガイドは、そのうち現場の運用負荷と更新漏れリスクが最も集中する **パッチ・ソフトウェア・ファームウェアの更新運用** に焦点を絞った詳細手順編です。自治体の情報システム担当者が直面する次の 3 領域について、公開一次情報に基づく現実的な設計手順と確認観点を整理します。

1. **Windows OS の閉域更新**：WSUS（Windows Server Update Services）の非推奨化を踏まえた代替・共存設計。
2. **サードパーティ製クライアントソフトの更新**：Google Chrome・Adobe Acrobat Reader・7-Zip を代表例とした、LBO（ローカルブレイクアウト）許可リスト設計と資産管理ツール一括配布の使い分け。
3. **ネットワーク機器・サーバ BMC ファームウェアの更新**：閉域環境での脆弱性把握、署名検証、ロールバック手順、保守委託先との責任分界。

## 2. WSUS 非推奨化を踏まえた Windows 閉域更新の実践設計

### 2.1 WSUS 非推奨化の正確な意味とタイムライン

Microsoft は 2024 年 9 月に **WSUS（Windows Server Update Services）の非推奨化（deprecation）** を公式発表しました。非推奨化は「今すぐ使えなくなる」という意味ではありません。公式ブログの記載では、WSUS は Windows Server 2025 にも役割として残っており、既存機能のサポートは継続される一方、**新機能の開発・投資は終了**しています。

したがって、自治体の情報システム担当者は「直ちに WSUS を撤去する」のではなく、次の 2 段階で対応を計画するのが現実的です。

- **短期（現行 OS サポート期間中）**：完全オフライン環境や現行ドメイン環境では、切断ネットワーク構成の WSUS を保守しつつ、依存範囲（クライアント OS・サーバ OS・管理台帳）を棚卸しする。
- **中長期（次期端末・サーバ更改時）**：限定外部通信（α' モデルの LBO 等）が可能なセグメントから段階的にクラウド管理（Intune / Windows Autopatch / Azure Update Manager 等）またはオンプレミス資産管理ツール経由の配布へ移行する。

### 2.2 閉域 3 類型別の Windows 更新方式比較

| 閉域類型 | 主な更新方式 | 持ち込み・通信要件 | 長所 | 注意点・限界 |
| :--- | :--- | :--- | :--- | :--- |
| **完全オフライン**（マイナンバー系・スタンドアロン等） | 切断ネットワーク構成の WSUS（Export / Import） | インターネット側の WSUS サーバから `wsusutil.exe export` でメタデータと `WsusContent` フォルダを抽出し、無害化・媒体経由で閉域側 WSUS へ `wsusutil.exe import` | 既存 GPO で端末群を一括管理できる。複数台の適用状況を集計可能 | 切断側 WSUS は自律管理（レプリカ不可）が必要。メタデータは差分不可で毎回全体エクスポートとなり、媒体容量・無害化所要時間が大きい |
| **完全オフライン**（少台数・個別サーバ） | Microsoft Update Catalog からの手動取得（`.msu` / `.cab`）＋スクリプト適用 | 外部端末で累積更新プログラムを取得し、ハッシュ照合・無害化後に `wusa.exe` や `DISM` で適用 | WSUS サーバの構築・保守が不要。台数が少ない閉域サーバでは最も簡素 | 適用漏れの把握を台帳管理に依存する。前提更新（SSU 等）の抜けに注意が必要 |
| **閉域網中継**（LGWAN 接続系・庁内中継） | 庁内資産管理ツール（配布サーバ）または ConfigMgr（MECM）経由の配信 | 中継セグメント／DMZ 側で更新ファイルを取得・検査し、庁内配布サーバ経由で展開 | OS とサードパーティ製ソフトを同一基盤で配布・インベントリ集計できる | 資産管理製品の保守費用とパッケージ検証工数が必要 |
| **限定外部通信**（α' モデルの LBO 等） | Windows Update / Windows Autopatch / Azure Update Manager への限定通信 | プロキシまたは FW で Microsoft 公式エンドポイントのみを許可（2.3 節参照） | 媒体持ち込み・WSUS 運用負荷を大幅に削減できる。緊急パッチの適用遅延が短い | エンドポイント変更への追従、帯域集中（配信の最適化設計）、TLS インスペクション除外設定の保守が必要 |

### 2.3 切断ネットワーク WSUS と LBO 許可エンドポイントの実務要点

#### 切断ネットワーク WSUS の運用チェックポイント

Microsoft Learn の公式手順（Set Up a Disconnected Network）では、インターネット接続側のエクスポート WSUS と閉域側のインポート WSUS の間で次の 3 段階を踏みます。

1. **オプション一致の確認**：エクスポート側とインポート側で、対象製品・分類・言語の設定を揃える。
2. **更新ファイル本体のコピー**：`WsusContent` フォルダ配下のバイナリを複製する（ファイル本体は差分コピーが可能）。
3. **メタデータの移行**：`wsusutil.exe export` でデータベース全体のメタデータを出力し、閉域側で `wsusutil.exe import` を実行する（メタデータは部分移行できないため毎回全体出力となる）。

無害化ゲートウェイのファイルサイズ上限（例：100 MB や 1 GB 制限）がある自治体では、累積更新プログラムや `WsusContent` の分割搬入・ハッシュ検証手順を事前に手順書化しておく必要があります。

#### 限定外部通信（LBO）で Windows Update を許可する場合の主要エンドポイント

Microsoft Learn の「Manage connection endpoints for Windows 11 Enterprise」および「Allowlist for Microsoft Edge endpoints」では、OS・定義ファイル・Edge の更新通信に用いられるエンドポイントが公開されています。LBO 設計では、業務端末から一般インターネットへの通信を遮断したまま、次のような更新系エンドポイントに絞って許可リストを構成します。

- **Windows Update / 配信系**：`*.windowsupdate.com`、`*.dl.delivery.mp.microsoft.com`、`*.prod.do.dsp.mp.microsoft.com`、`*.api.cdp.microsoft.com`、`adl.windows.com`、`tsfe.trafficshaping.dsp.mp.microsoft.com`
- **定義ファイル更新系**：`definitionupdates.microsoft.com`
- **Microsoft Edge 更新系**：`msedge.api.cdp.microsoft.com`

エンドポイントは Microsoft の仕様変更により追加・変更されるため、プロキシ／FW の許可リストには **四半期ごとの公式ドキュメント照合日** と **更新失敗アラートの監視** を組み込みます。また、一斉ダウンロードによる回線逼迫を防ぐため、グループポリシーで配信の最適化（Delivery Optimization）の LAN ピア共有や帯域上限を設定します。

## 3. LBO 許可リスト設計とサードパーティ製クライアントソフト更新

自治体環境では、Windows OS や Microsoft Office は WSUS や資産管理ツールで一定水準の更新ができていても、**Web ブラウザ・PDF ビューア・圧縮解凍ソフトなどのサードパーティ製クライアントソフト**が旧版のまま放置されやすい傾向があります。

ここでは自治体端末での導入率が高く、更新特性が対照的な 3 製品（Google Chrome・Adobe Acrobat Reader・7-Zip）を取り上げ、**LBO による自動更新**と**資産管理ツールによる一括配布**の使い分けを整理します。

### 3.1 代表 3 製品の更新特性と企業向け配布方式

| ソフトウェア | 更新頻度（目安） | 自動更新の仕組み | 企業向けオフライン配布手段 | 自治体閉域環境での運用上の勘所 |
| :--- | :--- | :--- | :--- | :--- |
| **Google Chrome** | フル更新は約 2 週間ごと、セキュリティ更新は毎週（Chrome Enterprise 公式） | Google Update（Updater）によるバックグラウンド自動更新。GPO（ADMX）で制御可能 | Chrome Enterprise MSI バンドル（オフラインインストーラー）＋ ADMX テンプレート | ゼロデイ修正が極めて頻繁。手作業パッケージ配布だけでは追従が難しく、LBO 許可＋再起動強制通知（GPO）との相性が高い |
| **Adobe Acrobat Reader** | 四半期ごとの定例更新＋臨時の定例外セキュリティパッチ | 既定で自動更新有効。Customization Wizard・レジストリ・GPO で無効化／制御可能 | ベース MSI ＋累積 MSP パッチ、Customization Wizard（`.mst` 変換ファイル）、AIP（Administrative Installation Point） | 四半期更新は最新 MSI への累積、定例外パッチは直近四半期更新への累積となるため適用順序に制約がある。誤った順序で AIP へ適用するとエラーになるため、配布元ベース版の管理が必須 |
| **7-Zip** | 不定期（脆弱性修正を含むリリース） | **内蔵の自動更新機能なし** | 公式 MSI インストーラー（`msiexec /i ... /qn`）または EXE（`/S`）によるサイレントインストール | LBO で通信先を開けても自動更新されない。資産管理ツールによるバージョン棚卸しと一括配布（または不要端末からのアンインストール）が必須 |

### 3.2 LBO 許可リスト vs 資産管理ツール一括配布の判断基準

「すべてのソフトを LBO にする」ことも「すべてを資産管理ツールで手動配布する」ことも、効率性とリスクのバランスを崩します。次の 4 軸で対象ソフトごとに方式を選び分けます。

1. **自動更新機能の有無**：内蔵アップデーターを持たないソフト（7-Zip 等）は LBO では更新できないため、資産管理ツール一括配布（または OS 標準機能での代替による削減）一択となる。
2. **更新頻度とゼロデイ露出度**：毎週レベルでセキュリティ修正が出る Web ブラウザ（Chrome / Edge）は、手作業パッケージ配布では適用遅延が生じやすい。LBO が許容されるセグメント（α' 等）では、許可 FQDN を絞った自動更新を優先する。
3. **更新ファイルサイズと適用順序制約**：Adobe Acrobat Reader のように累積パッチが数百 MB（例：900 MB 超のベース／MSP）に及ぶ製品は、庁内帯域や適用順序（四半期更新 vs 定例外パッチ）の制御が必要となる。完全閉域では AIP または資産管理ツールでの段階展開が安定する。
4. **業務アプリとの互換性要件**：特定の Web システムや PDF 帳票連携でバージョン固定が必要な場合、LBO 自動更新をそのまま有効にすると業務停止リスクがある。GPO でバージョン固定（例：Chrome のロールアウト制御やターゲットバージョン設定）を併用するか、テスト端末群で検証後に資産管理ツールで展開する。

### 3.3 LBO 許可リスト設計の実務チェックリスト（Chrome 例）

Google Chrome Enterprise の公式ヘルプ（Manage Chrome updates / Set up a hostname allowlist）では、更新確認・ダウンロードに用いる URL として `https://www.google.com/dl/*`、`https://dl.google.com/*`、`https://google.com/dl/*`（拡張機能更新を含む場合は `clients2.googleusercontent.com/crx/blobs/*` 等）が案内されています。同時に、**ホスト名とパスは将来変更される可能性がある**旨も明記されています。

LBO 許可リストを安全に運用するため、プロキシ／FW 設計では以下を徹底します。

- **用途の分離**：更新専用プロキシルールを一般 Web 閲覧ルールと分離し、通信ログにホスト名・バイト数・端末 IP を記録する。
- **TLS インスペクションの事前検証**：Google 公式ドキュメントで TLS インスペクション除外が推奨されるホスト名や証明書ピンニング対象を確認し、更新失敗を防ぐ。
- **GPO による再起動誘導**：ブラウザはバックグラウンドで更新されても、職員がブラウザを閉じない限り旧版プロセスが動き続ける。GPO で「一定時間経過後の再起動推奨通知／自動再起動時間帯」を設定する。
- **不要ソフトの棚卸し（削減が最大の対策）**：更新コストを下げる最も確実な方法は、対象ソフトの種類を減らすことである。Windows 11 標準の ZIP/7z 展開機能やブラウザ標準 PDF 表示で足りる端末から、不要なサードパーティ製ソフトを整理する。

## 4. NW 機器・サーバ BMC ファームウェア更新の実運用チェック手順

スイッチ・ルータ・ファイアウォール・VPN 装置などのネットワーク機器や、物理サーバの BMC（Baseboard Management Controller：iLO / iDRAC / IPMI 等）は、OS 上の資産管理エージェントが入らないため、閉域環境で最も更新が滞りやすい領域です。

米国 NIST SP 800-193（Platform Firmware Resiliency Guidelines）は、プラットフォームファームウェアのレジリエンスを **保護（Protection：更新の真正性・完全性検証）**、**検知（Detection：改ざん・異常の検知）**、**復旧（Recovery：安全な状態への復元）** の 3 原則で整理しています。自治体の閉域運用では、この 3 原則を次の実運用チェック手順へ落とし込みます。

### 4.1 閉域 NW・BMC 更新の 5 ステップ標準手順

1. **資産・版数台帳の維持（事前準備）**
   - 機器名、設置セグメント（管理 VLAN を含む）、型番、現行ファームウェア版、EOSL（サポート終了日）、保守契約範囲を台帳化する。
   - BMC の管理インターフェースは業務 LAN から分離した専用管理セグメントへ収容し、アクセス元を管理端末に限定する。
2. **脆弱性情報の収集と影響判定（定期・臨時）**
   - JPCERT/CC の JVN・VRDA フィード、IPA の注意喚起、各機器ベンダーのセキュリティアドバイザリをインターネット側端末で定期確認する。
   - 「閉域だから外部から直接狙われない」と一律に除外せず、**境界機器・プロキシ・管理 VLAN 経由の横展開リスク**を踏まえて緊急度（緊急適用／次期メンテナンス適用／代替策で受容）を判定する。
3. **更新ファイルの取得・真正性検証・無害化搬入**
   - 必ずベンダー公式ポータルから取得し、公開されている **SHA-256 ハッシュ値およびデジタル署名** をインターネット側と閉域側の双方で照合する。
   - リリースノートで「中間バージョン経由の段階アップデート要件」や「設定フォーマット変更」の有無を確認する。
4. **事前バックアップ・ロールバック計画・検証適用**
   - 適用前に機器のランニングコンフィグ／スタートアップコンフィグおよび BMC 設定を外部保存し、旧版ファームウェアのイメージも手元に保持する。
   - 冗長構成（Active / Standby）の場合は待機系から適用して切替確認を行う。単独機器や BMC の場合は、現地コンソール接続（シリアル／KVM）で復旧できる要員・時間帯を確保したメンテナンス窓で実施する。
5. **適用後確認と台帳・監査証跡の更新**
   - 更新後の版数表示、起動ログ、主要通信・監視アラートの正常性を確認し、台帳のファームウェア版・適用日・作業者・検証結果を記録する。

### 4.2 保守委託先との責任分界チェック表

自治体では NW 機器やサーバの保守を外部事業者へ委託しているケースが多いため、更新漏れを防ぐには契約仕様書・定例会での確認項目を明確にしておく必要があります。

| 確認項目 | 委託先へ確認すべき内容 | 自治体側の判断・記録事項 |
| :--- | :--- | :--- |
| **脆弱性情報の通知責務** | 契約対象機器（BMC を含む）の重大脆弱性公表時、何営業日以内に自治体へ影響有無を通知するか | 通知対象に「閉域セグメント内機器」と「BMC」が含まれているか契約書で確認する |
| **ファームウェア適用の費用範囲** | セキュリティ修正目的のファームウェア適用は定額保守に含まれるか、都度見積（有償作業）か | 有償の場合の予算措置・決裁ルートを事前に整理する |
| **搬入媒体と真正性確認** | 作業員が持ち込む更新ファイルのハッシュ照合・ウイルス検査・持ち込み記録をどの手順で行うか | 庁内の媒体持ち込み規程と整合させ、作業報告書にハッシュ確認結果を残させる |
| **失敗時の切り戻し手順** | 適用失敗・起動不能時のロールバック手順、代替機手配時間（SLA）、現地対応要否は何か | 業務停止許容時間（RTO）内に収まるメンテナンス窓を設定する |

## 5. 明日から始める更新運用チェックリスト（独自提案）

すべての領域を一度に刷新する必要はありません。まずは庁内の 1 セグメント（例：LGWAN 接続系の業務端末群、または基幹系仮想基盤）を選び、次の 5 点を確認することから始められます。

1. **WSUS 棚卸し**：庁内 WSUS の稼働 OS 版・サポート期限・管理対象台数を一覧化し、次期更改時の移行先方針（切断 WSUS 継続／資産管理ツール統合／LBO 併用）をメモに起こす。
2. **サードパーティ製ソフトの 3 製品確認**：代表的な業務端末 1 台で Chrome・Acrobat Reader・7-Zip の現行バージョンと更新経路を確認し、自動更新不能または放置されているソフトを特定する。
3. **不要ソフトの削減検討**：全端末へ一律導入しているソフトのうち、OS 標準機能で代替できるものを次期マスターイメージ更新時の削除候補へ挙げる。
4. **LBO 許可リストの棚卸し**（α' 等を導入済みの場合）：許可 FQDN の根拠ドキュメント・最終確認日・ログ監視有無を点検する。
5. **NW・BMC 台帳の照合**：直近 1 年間にファームウェアを更新していない主要 NW 機器・サーバ BMC を抽出し、次回の保守定例会で委託先へ脆弱性確認と更新計画を照会する。

## 参考資料・権利表示

確認日はすべて 2026年12月24日 です。

- Microsoft Windows IT Pro Blog「Windows Server Update Services (WSUS) deprecation」`https://techcommunity.microsoft.com/blog/windows-itpro-blog/windows-server-update-services-wsus-deprecation/4250436`（該当箇所：WSUS 非推奨化の方針・Windows Server 2025 でのサポート継続、確認結果：新規開発終了と既存機能サポート継続を確認）
- Microsoft Learn「Set Up a Disconnected Network (Import and Export the Updates)」`https://learn.microsoft.com/ja-jp/security-updates/windowsupdateservices/21743274`（該当箇所：切断ネットワーク WSUS の 3 段階移行手順、確認結果：自律管理要件とメタデータ全体エクスポート要件を確認）
- Microsoft Learn「Manage connection endpoints for Windows 11 Enterprise」`https://learn.microsoft.com/en-us/windows/privacy/manage-windows-11-endpoints`（該当箇所：Windows Update / 定義ファイル更新エンドポイント一覧、確認結果：LBO 設計時の主要許可対象ホスト名を確認）
- Microsoft Learn「Allowlist for Microsoft Edge endpoints」`https://learn.microsoft.com/en-us/deployedge/microsoft-edge-security-endpoints`（該当箇所：Edge 更新用エンドポイント、確認結果：ブラウザ更新・拡張機能等の通信先分類を確認）
- Google Chrome Enterprise ヘルプ「Manage Chrome updates (Windows)」`https://support.google.com/chrome/a/answer/6350036?hl=en`（日本語版：`https://support.google.com/chrome/a/answer/6350036?hl=ja`、該当箇所：GPO 設定および Chrome 更新用 URL 一覧、確認結果：更新 URL の動的変更可能性と管理手順を確認）
- Google Chrome Enterprise ヘルプ「Chrome の更新を管理する（Chrome Enterprise Core）」`https://support.google.com/chrome/a/answer/9838774?hl=ja`（該当箇所：更新頻度・バージョン固定・再起動通知、確認結果：フル更新約 2 週間・セキュリティ更新毎週のサイクルと再起動制御を確認）
- Google Chrome Enterprise ヘルプ「Set up a hostname allowlist」`https://support.google.com/chrome/a/answer/6334001?hl=en`（該当箇所：プロキシ許可リスト・TLS インスペクション除外、確認結果：TLS インスペクション除外対象と許可ホスト設計の注意点を確認）
- Adobe Help Center「アップデートの管理と環境設定（Acrobat）」`https://helpx.adobe.com/jp/acrobat/kb/cq05121335.html`（該当箇所：アップデートモード・60 日以内展開推奨・Customization Wizard、確認結果：自動更新制御と企業展開の前提を確認）
- Adobe Help Center「Adobe Customization Wizard の概要」`https://helpx.adobe.com/jp/acrobat/kb/customization-wizard-jp.html`（該当箇所：`.msi` / `.mst` パッケージ作成手順、確認結果：組織内サイレント展開パッケージの生成手順を確認）
- Adobe Enterprise Toolkit「Administrative Installation Points (AIP)」`https://www.adobe.com/devnet-docs/acrobatetk/tools/DesktopDeployment/aip.html`（該当箇所：四半期累積更新と定例外パッチの適用順序制約、確認結果：AIP 適用順序エラーの原因と再構築手順を確認）
- 7-Zip 公式「Frequently Asked Questions (FAQ)」`https://www.7-zip.org/faq.html`（該当箇所：サイレントインストールオプション、確認結果：MSI `/q`・EXE `/S` による一括配布手順を確認）
- NIST「Special Publication 800-193: Platform Firmware Resiliency Guidelines」`https://csrc.nist.gov/pubs/sp/800/193/final`（該当箇所：Protection / Detection / Recovery 原則、確認結果：プラットフォームファームウェアの真正性検証と復旧要件を確認）
- IPA「脆弱性対処に向けた製品開発者向けガイド」`https://www.ipa.go.jp/security/guide/vuln/ug65p90000019bum-att/000085024.pdf`（該当箇所：アップデート機能および頒布・適用の運用維持、確認結果：機器・製品の更新体制確認観点を確認）
- JPCERT/CC「脆弱性対策情報（JVN・VRDA フィード）」`https://www.jpcert.or.jp/vh/top.html`（該当箇所：脆弱性情報の公開経路、確認結果：国内公的情報源としての活用方法を確認）
- 本ガイドの本文は [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) で公開します。各引用資料および製品名の権利はそれぞれの権利者に帰属します。
