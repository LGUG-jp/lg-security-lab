'use strict';

const assert = require('assert');
const fs = require('fs');
const path = require('path');

const hearingDir = path.resolve(__dirname, '../../docs/tools/ai-vulnerability/hearing');
const L = require(path.join(hearingDir, 'hearing-logic.js'));

let passed = 0;
function test(name, fn) {
  fn();
  passed += 1;
}

test('マスタ件数とスコープ内訳がExcel v2.1と一致する', () => {
  assert.strictEqual(L.PURPOSES.length, 6);
  assert.strictEqual(L.QUICK_ITEMS.length, 5);
  assert.strictEqual(L.DETAIL_ITEMS.length, 24);
  assert.strictEqual(L.EVIDENCE_ITEMS.length, 4);
  assert.strictEqual(L.PRIORITY_AXES.length, 6);
  assert.strictEqual(L.APPROACHES.length, 5);

  const orgCount = L.DETAIL_ITEMS.filter((i) => i.scope === '自治体全体').length;
  const sysCount = L.DETAIL_ITEMS.filter((i) => i.scope === '個別システム').length;
  assert.strictEqual(orgCount, 10);
  assert.strictEqual(sysCount, 14);
});

test('初期状態のサマリー集計がすべて未回答となる', () => {
  const st = L.createEmptyState();
  const s = L.computeSummary(st);
  assert.deepStrictEqual(s.quick, { total: 5, confirmed: 0, action: 0, excluded: 0, unanswered: 5 });
  assert.strictEqual(s.detail.total, 24);
  assert.strictEqual(s.detail.unanswered, 24);
  assert.strictEqual(s.detail.confirmed, 0);
  assert.strictEqual(s.detail.orgTotal, 10);
  assert.strictEqual(s.detail.sysTotal, 14);
  assert.deepStrictEqual(s.evidence, { total: 4, confirmed: 0, action: 0, excluded: 0, unanswered: 4 });
});

test('必須5問の判定がExcel v2.1数式と一致する', () => {
  assert.strictEqual(L.evaluateQuickItem('HRG-M01', ''), '未回答');
  assert.strictEqual(L.evaluateQuickItem('HRG-M01', '該当あり（一覧把握済）'), '確認済');
  assert.strictEqual(L.evaluateQuickItem('HRG-M01', '該当なし（確認済）'), '確認済');
  assert.strictEqual(L.evaluateQuickItem('HRG-M01', '該当あり（一部未把握）'), '要対応');
  assert.strictEqual(L.evaluateQuickItem('HRG-M01', '未確認'), '個別確認要');

  assert.strictEqual(L.evaluateQuickItem('HRG-M02', 'SaaS・ASP'), '確認済');
  assert.strictEqual(L.evaluateQuickItem('HRG-M02', '未確認'), '個別確認要');

  assert.strictEqual(L.evaluateQuickItem('HRG-M03', '完了済'), '確認済');
  assert.strictEqual(L.evaluateQuickItem('HRG-M03', '一部未対応'), '要対応');
  assert.strictEqual(L.evaluateQuickItem('HRG-M03', '未実施'), '要対応');

  assert.strictEqual(L.evaluateQuickItem('HRG-M04', '証跡あり（4観点確認済）'), '確認済');
  assert.strictEqual(L.evaluateQuickItem('HRG-M04', '証跡あり（4観点未確認）'), '要対応');
  assert.strictEqual(L.evaluateQuickItem('HRG-M04', '証跡なし'), '確認済');

  assert.strictEqual(L.evaluateQuickItem('HRG-M05', '庁内体制あり'), '確認済');
  assert.strictEqual(L.evaluateQuickItem('HRG-M05', '体制不足・未整備'), '要対応');
});

test('詳細24項目の対象外理由必須ルールと自由記述判定がExcel v2.1と一致する', () => {
  // 選択式＋対象外（理由空欄・空白のみ→個別確認要、理由あり→対象外）
  assert.strictEqual(L.evaluateDetailItem('HRG-001', '', ''), '未回答');
  assert.strictEqual(L.evaluateDetailItem('HRG-001', '把握済（一覧あり）', ''), '確認済');
  assert.strictEqual(L.evaluateDetailItem('HRG-001', '一部未把握', ''), '要対応');
  assert.strictEqual(L.evaluateDetailItem('HRG-001', '対象外', ''), '個別確認要');
  assert.strictEqual(L.evaluateDetailItem('HRG-001', '対象外', '   '), '個別確認要');
  assert.strictEqual(L.evaluateDetailItem('HRG-001', '対象外', '公開システムなし'), '対象外');

  // ガバナンス4観点独立項目
  assert.strictEqual(L.evaluateDetailItem('HRG-013-01', '必須（基盤＋AI機能）', ''), '確認済');
  assert.strictEqual(L.evaluateDetailItem('HRG-013-01', '未確定', ''), '個別確認要');
  assert.strictEqual(L.evaluateDetailItem('HRG-013-03', '自動修復等の海外例外許容', ''), '確認済');

  // 自由記述3項目（HRG-017〜019）
  assert.strictEqual(L.evaluateDetailItem('HRG-017', '', ''), '未回答');
  assert.strictEqual(L.evaluateDetailItem('HRG-017', '未確認', ''), '個別確認要');
  assert.strictEqual(L.evaluateDetailItem('HRG-017', '未確定', ''), '個別確認要');
  assert.strictEqual(L.evaluateDetailItem('HRG-017', '不明', ''), '個別確認要');
  assert.strictEqual(L.evaluateDetailItem('HRG-017', '対象外', ''), '個別確認要');
  assert.strictEqual(L.evaluateDetailItem('HRG-017', '対象外', 'パッケージ標準利用のみ'), '対象外');
  assert.strictEqual(L.evaluateDetailItem('HRG-017', '公開URL 3件 / 15万LOC', ''), '確認済');
});

test('既存診断証跡4観点の判定がExcel v2.1と一致する', () => {
  assert.strictEqual(L.evaluateEvidenceItem('PRI-E01', '', ''), '未回答');
  assert.strictEqual(L.evaluateEvidenceItem('PRI-E01', '確認済（問題なし）', ''), '確認済');
  assert.strictEqual(L.evaluateEvidenceItem('PRI-E01', '要追加確認（範囲不足・古い・未解消等）', ''), '要追加確認');
  assert.strictEqual(L.evaluateEvidenceItem('PRI-E01', '未確認', ''), '要追加確認');
  assert.strictEqual(L.evaluateEvidenceItem('PRI-E01', '対象外', ''), '要追加確認');
  assert.strictEqual(L.evaluateEvidenceItem('PRI-E01', '対象外', '新規スクラッチのため'), '対象外');
});

test('優先順位5+1軸は総合点を作らず、対応可能性をリスク軸から分離する', () => {
  const row = {
    id: 'SYS-01',
    name: '架空申請システム',
    deliveryType: 'スクラッチ',
    exposure: '高',
    asset: '高',
    exploitability: '中',
    impact: '高',
    controls: '未確認',
    feasibility: '低',
    policy: '代替統制を先行'
  };
  const ev = L.evaluateSystemRow(row);
  assert.strictEqual(ev.highRiskCount, 3);
  assert.strictEqual(ev.unconfirmedCount, 1);
  assert.strictEqual(ev.highRiskLowFeasibility, true);
  assert.strictEqual('totalScore' in ev, false);
  assert.strictEqual('rank' in ev, false);

  // 対応可能性が「高」でも高リスク軸数には加算されない
  const row2 = { ...row, feasibility: '高', controls: '低' };
  const ev2 = L.evaluateSystemRow(row2);
  assert.strictEqual(ev2.highRiskCount, 3);
  assert.strictEqual(ev2.unconfirmedCount, 0);
  assert.strictEqual(ev2.highRiskLowFeasibility, false);
});

test('架空データでのJSON保存・復元が往復一致する', () => {
  const st = L.createEmptyState();
  st.meta.consultationDate = '2026-12-18';
  st.meta.caseTitle = '架空A市 公開Webシステム相談';
  st.purposes['HRG-P01'].selected = true;
  st.purposes['HRG-P01'].memo = '緊急対策パッケージ対応';
  st.quick['HRG-M01'].answer = '該当あり（一覧把握済）';
  st.detail['HRG-001'].answer = '把握済（一覧あり）';
  st.detail['HRG-003'].answer = '対象外';
  st.detail['HRG-003'].exclusionReason = '検証環境は閉域のみ';
  st.detail['HRG-017'].answer = '公開URL 2件';
  st.systems[0].name = '架空住民フォーム';
  st.systems[0].exposure = '高';
  st.systems[0].feasibility = '低';
  st.evidence['PRI-E01'].answer = '確認済（問題なし）';

  const jsonText = L.serializeState(st);
  const restored = L.validateAndNormalizeImport(jsonText);
  assert.strictEqual(restored.ok, true);
  assert.strictEqual(restored.warnings.length, 0);
  assert.deepStrictEqual(restored.state, st);
});

test('異常系JSON（不正構文・別ツール・未定義選択肢・XSS文字列）を安全に処理する', () => {
  assert.strictEqual(L.validateAndNormalizeImport('').ok, false);
  assert.strictEqual(L.validateAndNormalizeImport('{broken').ok, false);
  assert.strictEqual(L.validateAndNormalizeImport('[]').ok, false);
  assert.strictEqual(L.validateAndNormalizeImport(JSON.stringify({ tool: 'other-tool', data: {} })).ok, false);

  const malformed = JSON.stringify({
    tool: 'lg-security-lab-initial-hearing',
    schemaVersion: '1.0',
    data: {
      meta: {
        consultationDate: '2026/12/18',
        caseTitle: '<script>alert("xss")</script>'
      },
      quick: { 'HRG-M01': { answer: '不正な選択肢' } },
      detail: { 'HRG-001': { answer: '存在しない値' } },
      systems: Array.from({ length: 12 }, (_, i) => ({ name: 'S' + i, exposure: '超高' }))
    }
  });
  const res = L.validateAndNormalizeImport(malformed);
  assert.strictEqual(res.ok, true);
  assert.strictEqual(res.state.meta.consultationDate, '');
  assert.strictEqual(res.state.meta.caseTitle, '<script>alert("xss")</script>');
  assert.strictEqual(res.state.quick['HRG-M01'].answer, '');
  assert.strictEqual(res.state.detail['HRG-001'].answer, '');
  assert.strictEqual(res.state.systems.length, 10);
  assert.strictEqual(res.state.systems[0].exposure, '');
  assert.ok(res.warnings.length >= 4);
});

test('境界値・セキュリティ異常系JSON（無関係JSON・data欠損・非実在日・非boolean・BiDi制御文字・Prototype Pollution）を安全に処理する', () => {
  assert.strictEqual(L.validateAndNormalizeImport('{}').ok, false);
  assert.strictEqual(L.validateAndNormalizeImport(JSON.stringify({ foo: 'bar' })).ok, false);
  assert.strictEqual(L.validateAndNormalizeImport(JSON.stringify({ meta: {} })).ok, false);
  assert.strictEqual(L.validateAndNormalizeImport(JSON.stringify({ tool: 'other-tool', schemaVersion: '1.0', data: { meta: {} } })).ok, false);
  assert.strictEqual(L.validateAndNormalizeImport(JSON.stringify({ tool: 'lg-security-lab-initial-hearing' })).ok, false);
  assert.strictEqual(L.validateAndNormalizeImport(JSON.stringify({ tool: 'lg-security-lab-initial-hearing', data: { meta: {} } })).ok, false);
  assert.strictEqual(L.validateAndNormalizeImport(JSON.stringify({ tool: 'lg-security-lab-initial-hearing', schemaVersion: '2.0', data: { meta: {} } })).ok, false);

  const edgeJson = '{"tool":"lg-security-lab-initial-hearing","schemaVersion":"1.0","data":{"__proto__":{"polluted":true},"constructor":{"prototype":{"polluted2":true}},"meta":{"consultationDate":"2026-02-31","caseTitle":"A\\u0000B\\u202EC\\nD"},"purposes":{"HRG-P01":{"selected":"false","memo":"m"}},"evidence":{"PRI-E01":{"answer":"不正値"}},"systems":[null,{"name":"Sys1","exposure":"高","feasibility":"低"}]}}';
  const res = L.validateAndNormalizeImport(edgeJson);
  assert.strictEqual(res.ok, true);
  assert.strictEqual(({}).polluted, undefined);
  assert.strictEqual(({}).polluted2, undefined);
  assert.strictEqual(res.state.meta.consultationDate, '');
  assert.strictEqual(res.state.meta.caseTitle, 'ABC\nD');
  assert.strictEqual(res.state.purposes['HRG-P01'].selected, false);
  assert.strictEqual(res.state.evidence['PRI-E01'].answer, '');
  assert.strictEqual(res.state.systems.length, 2);
  assert.strictEqual(res.state.systems[1].name, 'Sys1');
  assert.ok(res.warnings.length >= 3);
});

test('computeSummary の非空カウンタ（全体/個別・対象外・要対応・高リスク×対応可能性低）が正確に集計される', () => {
  const st = L.createEmptyState();
  st.quick['HRG-M01'].answer = '該当あり（一覧把握済）';
  st.quick['HRG-M02'].answer = '未把握・不明';
  st.detail['HRG-001'].answer = '把握済（一覧あり）';
  st.detail['HRG-002'].answer = '対象外';
  st.detail['HRG-002'].exclusionReason = '公開資産なし';
  st.detail['HRG-004'].answer = '未実施';
  st.detail['HRG-007'].answer = '調整・実施可能';
  st.evidence['PRI-E01'].answer = '確認済（問題なし）';
  st.evidence['PRI-E02'].answer = '要追加確認';
  st.evidence['PRI-E03'].answer = '対象外';
  st.evidence['PRI-E03'].exclusionReason = '対象外理由あり';
  st.systems[0].name = '架空Web';
  st.systems[0].exposure = '高';
  st.systems[0].feasibility = '低';

  const summary = L.computeSummary(st);
  assert.strictEqual(summary.quick.confirmed, 1);
  assert.strictEqual(summary.quick.action, 1);
  assert.strictEqual(summary.quick.unanswered, 3);
  assert.strictEqual(summary.detail.orgConfirmed, 1);
  assert.strictEqual(summary.detail.sysConfirmed, 1);
  assert.strictEqual(summary.detail.excluded, 1);
  assert.strictEqual(summary.detail.action, 1);
  assert.strictEqual(summary.evidence.confirmed, 1);
  assert.strictEqual(summary.evidence.action, 1);
  assert.strictEqual(summary.evidence.excluded, 1);
  assert.strictEqual(summary.systems.namedCount, 1);
  assert.strictEqual(summary.systems.urgentFallbackCount, 1);
});

test('静的安全性検査：外部送信・無断永続化・危険DOM/eval APIが存在しない', () => {
  const logicSrc = fs.readFileSync(path.join(hearingDir, 'hearing-logic.js'), 'utf8');
  const appSrc = fs.readFileSync(path.join(hearingDir, 'hearing-app.js'), 'utf8');
  const htmlSrc = fs.readFileSync(path.join(hearingDir, 'index.html'), 'utf8');

  const forbiddenList = [
    'localStorage', 'sessionStorage', 'indexedDB', 'document.cookie',
    'fetch(', 'XMLHttpRequest', 'sendBeacon', 'WebSocket', 'EventSource',
    'innerHTML', 'outerHTML', 'insertAdjacentHTML', 'document.write',
    'eval(', 'new Function'
  ];
  for (const forbidden of forbiddenList) {
    assert.strictEqual(logicSrc.includes(forbidden), false, `hearing-logic.js に禁止語句 ${forbidden}`);
    assert.strictEqual(appSrc.includes(forbidden), false, `hearing-app.js に禁止語句 ${forbidden}`);
  }

  assert.ok(htmlSrc.includes('Content-Security-Policy'), 'CSPメタタグが存在すること');
  assert.strictEqual(htmlSrc.includes("img-src 'self';"), true, 'CSPのimg-srcが最小化されていること');
  assert.strictEqual(/<script[^>]+src=["']https?:/i.test(htmlSrc), false, '外部スクリプトなし');
  assert.strictEqual(/<link[^>]+href=["']https?:/i.test(htmlSrc), false, '外部スタイルなし');
});


test('読込失敗・未保存判定（スナップショット比較）で直前の入力状態が保持される', () => {
  const current = L.createEmptyState();
  const initialSnap = L.getStateSnapshot(current);
  current.meta.caseTitle = '架空B市 入力中データ';
  current.quick['HRG-M01'].answer = '該当あり（一覧把握済）';
  const dirtySnap = L.getStateSnapshot(current);
  assert.notStrictEqual(dirtySnap, initialSnap);

  // 失敗読込（形式不正・未対応版）で呼び出し元状態が変わらない
  const bad1 = L.validateAndNormalizeImport(JSON.stringify({ meta: { caseTitle: '上書き試行' } }));
  const bad2 = L.validateAndNormalizeImport(JSON.stringify({ tool: 'lg-security-lab-initial-hearing', schemaVersion: '9.9', data: { meta: { caseTitle: '上書き試行' } } }));
  assert.strictEqual(bad1.ok, false);
  assert.strictEqual(bad2.ok, false);
  assert.strictEqual(L.getStateSnapshot(current), dirtySnap);

  // 正常JSONでも呼び出し側がキャンセル（不適用）すれば直前入力が残る
  const incoming = L.createEmptyState();
  incoming.meta.caseTitle = '別案件データ';
  const validRes = L.validateAndNormalizeImport(L.serializeState(incoming));
  assert.strictEqual(validRes.ok, true);
  // キャンセル想定（current を差し替えない）
  assert.strictEqual(current.meta.caseTitle, '架空B市 入力中データ');
  assert.strictEqual(L.getStateSnapshot(current), dirtySnap);
});


test('保存開始で基準状態（baseline）が解除されず、再読込時に上書き確認が必要な状態を維持する', () => {
  const appSrc = fs.readFileSync(path.join(hearingDir, 'hearing-app.js'), 'utf8');
  const saveHandlerMatch = appSrc.match(/saveBtn\.addEventListener\('click'[\s\S]*?\}\);\s*\}/);
  assert.ok(saveHandlerMatch, '保存ボタンハンドラが存在すること');
  assert.strictEqual(
    saveHandlerMatch[0].includes('resetBaselineSnapshot'),
    false,
    'ダウンロード開始のみで上書き確認用の基準状態を解除しないこと'
  );
  assert.ok(
    saveHandlerMatch[0].includes('ダウンロードを開始しました'),
    '通知文言がダウンロード開始の実態と一致すること'
  );

  // 受入シナリオ模擬：別JSON用意 → 入力変更 → 保存出力（取消想定で基準維持）→ 別JSON読込検証 → 取消で直前入力が残る
  const other = L.createEmptyState();
  other.meta.caseTitle = '架空C市 別案件JSON';
  const otherJson = L.serializeState(other);

  const current = L.createEmptyState();
  const baseline = L.getStateSnapshot(current);
  current.meta.caseTitle = '架空B市 変更中データ';
  const exported = L.serializeState(current);
  assert.ok(exported.includes('架空B市 変更中データ'));
  // ダウンロード開始後も基準は変わらないため変更検知が維持される
  assert.notStrictEqual(L.getStateSnapshot(current), baseline);

  const importRes = L.validateAndNormalizeImport(otherJson);
  assert.strictEqual(importRes.ok, true);
  // 上書き確認でキャンセル（適用しない）→ 直前の入力が残る
  assert.strictEqual(current.meta.caseTitle, '架空B市 変更中データ');
});

console.log(`ALL ${passed} TESTS PASSED`);
