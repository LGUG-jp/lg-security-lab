'use strict';

const assert = require('assert');
const fs = require('fs');
const path = require('path');

const lowcostDir = path.resolve(__dirname, '../../docs/tools/ai-vulnerability/lowcost');
const L = require(path.join(lowcostDir, 'lowcost-logic.js'));

let passed = 0;
function test(name, fn) {
  fn();
  passed += 1;
}

test('マスタ件数が仕様（常に必須7・条件付き必須3・推奨2・TCO5区分）と一致する', () => {
  assert.strictEqual(L.EXEC_ENVIRONMENTS.length, 5);
  assert.strictEqual(L.APPROACH_TYPES.length, 4);
  assert.strictEqual(L.CONDITION_FLAGS.length, 3);
  assert.strictEqual(L.CHECK_ITEMS.length, 12);
  assert.strictEqual(L.CHECK_ITEMS.filter((x) => x.tier === 'always').length, 7);
  assert.strictEqual(L.CHECK_ITEMS.filter((x) => x.tier === 'conditional').length, 3);
  assert.strictEqual(L.CHECK_ITEMS.filter((x) => x.tier === 'recommended').length, 2);
  assert.strictEqual(L.TCO_CATEGORIES.length, 5);
});

test('セルフチェック：未回答・除外根拠未記入・常に必須の対象外を遮断し、全充足でも責任者確認待ちに留める', () => {
  const st = L.createEmptyState();
  // 初期状態は未回答のため要確認
  let res = L.evaluateSelfCheck(st);
  assert.strictEqual(res.judgment, '要確認（未回答・条件未確定あり）');
  assert.strictEqual(res.requiredCleared, 0);

  // 常に必須7項目を充足
  L.CHECK_ITEMS.filter((x) => x.tier === 'always').forEach((item) => {
    st.checks[item.id].status = '充足';
  });
  // 条件付き必須：すべて「いいえ」だが除外根拠が空欄 → 遮断（除外根拠未記入）
  L.CONDITION_FLAGS.forEach((f) => {
    st.conditions[f.id].answer = 'いいえ';
    st.conditions[f.id].exclusionBasis = '';
  });
  res = L.evaluateSelfCheck(st);
  assert.strictEqual(res.judgment, '要確認（未回答・条件未確定あり）');
  assert.strictEqual(res.itemResults['CHK-C01'], '除外根拠未記入');

  // 除外根拠を記入しても、実行環境・アプローチが未選択なら確認待ち（P2-1）
  L.CONDITION_FLAGS.forEach((f) => {
    st.conditions[f.id].exclusionBasis = '完全ローカル静的解析のみ実施するため該当しない';
  });
  res = L.evaluateSelfCheck(st);
  assert.strictEqual(res.judgment, '要確認（未回答・条件未確定あり）');
  assert.strictEqual(res.metaIssues.length, 2);

  // 実行環境（ローカルモデル）とアプローチを選択すればクリアし、「適用条件充足（責任者確認待ち）」になる
  st.meta.execEnv = 'local-model';
  st.meta.approach = 'inhouse-oss';
  res = L.evaluateSelfCheck(st);
  assert.strictEqual(res.judgment, '適用条件充足（責任者確認待ち）');
  assert.strictEqual(res.requiredCleared, 10);

  // 常に必須に「対象外」を入れられた場合は遮断（適用見送り）
  st.checks['CHK-M03'].status = '対象外';
  res = L.evaluateSelfCheck(st);
  assert.strictEqual(res.itemResults['CHK-M03'], '除外不可（必須）');
  assert.strictEqual(res.judgment, '適用見送り（必須未充足・外部委託等を検討）');
});

test('P2-1回帰：実行環境・アプローチと外部AI実態フラグの矛盾を検知して充足判定を保留する', () => {
  const st = L.createEmptyState();
  st.meta.execEnv = 'local-ext-ai';
  st.meta.approach = 'hybrid';
  L.CHECK_ITEMS.filter((x) => x.tier === 'always').forEach((item) => {
    st.checks[item.id].status = '充足';
  });
  L.CONDITION_FLAGS.forEach((f) => {
    st.conditions[f.id].answer = 'いいえ';
    st.conditions[f.id].exclusionBasis = 'テスト除外根拠';
  });

  // local-ext-ai なのに usesExternalAI = いいえ → 矛盾検知で保留
  let res = L.evaluateSelfCheck(st);
  assert.strictEqual(res.conflicts.length, 1);
  assert.strictEqual(res.itemResults['CHK-C01'], '実行環境と矛盾（要確認）');
  assert.strictEqual(res.judgment, '要確認（未回答・条件未確定あり）');

  // cloud-payg なのに usesExternalAI = いいえ → 矛盾検知
  st.meta.execEnv = 'local-model';
  st.meta.approach = 'cloud-payg';
  res = L.evaluateSelfCheck(st);
  assert.strictEqual(res.conflicts.length, 1);
  assert.strictEqual(res.judgment, '要確認（未回答・条件未確定あり）');

  // closed-lgwan なのに usesExternalAI = はい → 矛盾検知
  st.meta.execEnv = 'closed-lgwan';
  st.meta.approach = 'inhouse-oss';
  st.conditions.usesExternalAI.answer = 'はい';
  st.checks['CHK-C01'].status = '充足';
  res = L.evaluateSelfCheck(st);
  assert.strictEqual(res.conflicts.length, 1);
  assert.strictEqual(res.judgment, '要確認（未回答・条件未確定あり）');
});

test('TCO試算：簡易90万円仮定モデルがガイド03 3.2と完全一致し、算入済みフラグの初期値はfalse（P2-2）', () => {
  const st = L.createEmptyState();
  assert.strictEqual(st.tco.simpleModelIncludedInTco, false);
  Object.assign(st.tco.simpleModel, {
    systems: String(L.SIMPLE_MODEL_PRESET.systems),
    runsPerYear: String(L.SIMPLE_MODEL_PRESET.runsPerYear),
    toolCostPerRun: String(L.SIMPLE_MODEL_PRESET.toolCostPerRun),
    hoursPerRun: String(L.SIMPLE_MODEL_PRESET.hoursPerRun),
    hourlyWage: String(L.SIMPLE_MODEL_PRESET.hourlyWage),
    envAnnualCost: String(L.SIMPLE_MODEL_PRESET.envAnnualCost)
  });
  const t = L.evaluateTco(st.tco);
  assert.strictEqual(t.simpleModel.status, 'valid');
  assert.strictEqual(t.simpleModel.totalRuns, 20);
  assert.strictEqual(t.simpleModel.totalHours, 120);
  assert.strictEqual(t.simpleModel.toolAnnual, 200000);
  assert.strictEqual(t.simpleModel.laborAnnual, 600000);
  assert.strictEqual(t.simpleModel.envAnnual, 100000);
  assert.strictEqual(t.simpleModel.totalAnnual, 900000);
});

test('TCO異常系・年度別状態（P2-3）：未入力・負値・非数値・二重計上リスク・初年度のみ入力時の翌年度未入力判定', () => {
  const st = L.createEmptyState();
  // 未入力はemptyCellsとして検知（0扱いしない）
  let t = L.evaluateTco(st.tco);
  assert.strictEqual(t.tcoStatus, 'empty');
  assert.strictEqual(t.year1Status, 'empty');
  assert.strictEqual(t.year2Status, 'empty');
  assert.strictEqual(t.emptyCells, 10);

  // 初年度のみ入力、翌年度はすべて未入力 → year1=partial, year2=empty（0円扱いにしない）
  st.tco.categories.initial.year1 = '150000';
  st.tco.categories.fixed.year1 = '100000';
  t = L.evaluateTco(st.tco);
  assert.strictEqual(t.year1Status, 'partial');
  assert.strictEqual(t.year1Empty, 3);
  assert.strictEqual(t.year2Status, 'empty');
  assert.strictEqual(t.year2Empty, 5);
  assert.strictEqual(t.twoYearStatus, 'partial');

  // 負値・非数値を遮断
  st.tco.categories.initial.year1 = '-10000';
  st.tco.categories.fixed.year1 = 'abc';
  t = L.evaluateTco(st.tco);
  assert.strictEqual(t.tcoStatus, 'invalid');
  assert.strictEqual(t.year1Status, 'invalid');
  assert.strictEqual(t.year2Status, 'empty');
  assert.strictEqual(t.invalidCells.length, 2);

  // 二重計上警告：簡易モデル入力済み＋TCO固定費入力済み＋算入済みフラグOFF
  st.tco.categories.initial.year1 = '150000';
  st.tco.categories.fixed.year1 = '100000';
  st.tco.simpleModelIncludedInTco = false;
  Object.assign(st.tco.simpleModel, {
    systems: '5', runsPerYear: '4', toolCostPerRun: '10000',
    hoursPerRun: '6', hourlyWage: '5000', envAnnualCost: '100000'
  });
  t = L.evaluateTco(st.tco);
  assert.strictEqual(t.doubleCountRisk, true);
  assert.ok(t.doubleCountWarning.includes('二重計上'));
  // 簡易モデルの90万円がTCO合計へ自動合算されていないことを確認
  assert.strictEqual(t.year1Total, 250000);
});

test('P3回帰：責任者判断の記録不完全検知と承認後の条件変更による再確認フラグ', () => {
  const st = L.createEmptyState();
  st.meta.execEnv = 'local-model';
  st.meta.approach = 'inhouse-oss';
  st.approval.decision = '試行実施を承認';
  st.approval.checkedSnapshot = L.computeSelfCheckFingerprint(st);

  // 確認者氏名・確認日が未入力 → 記録不完全
  let sum = L.computeSummary(st);
  assert.strictEqual(sum.approval.recorded, true);
  assert.strictEqual(sum.approval.incomplete, true);
  assert.deepStrictEqual(sum.approval.missingFields, ['確認者氏名・担当', '確認日']);
  assert.strictEqual(sum.approval.needsReconfirm, false);

  // 確認者氏名・確認日を入力 → 記録完了
  st.approval.approverName = '情報政策課 確認者';
  st.approval.approvalDate = '2026-12-20';
  sum = L.computeSummary(st);
  assert.strictEqual(sum.approval.complete, true);
  assert.strictEqual(sum.approval.incomplete, false);

  // 承認後にセルフチェック項目を変更 → 再確認フラグが立つ
  st.checks['CHK-M01'].status = '未充足';
  sum = L.computeSummary(st);
  assert.strictEqual(sum.approval.needsReconfirm, true);
});

test('架空データでのJSON保存・復元往復一致および異常系・不完全JSON拒否・上限切り詰め警告', () => {
  const st = L.createEmptyState();
  st.meta.reviewDate = '2026-12-20';
  st.meta.caseTitle = '架空C市 低コスト診断試行検討';
  st.meta.execEnv = 'local-ext-ai';
  st.meta.approach = 'hybrid';
  st.conditions.usesExternalAI = { answer: 'はい', exclusionBasis: '' };
  st.checks['CHK-M01'] = { status: '充足', evidence: '庁内DX担当＋開発ベンダー体制確認済', owner: '情報政策課' };
  st.tco.categories.initial = { year1: '200000', year2: '0', note: '検証環境・手順書整備' };
  st.approval = {
    decision: '試行実施を承認',
    approverRole: 'CISO',
    approverName: '担当部長',
    approvalDate: '2026-12-20',
    note: '非本番1システム限定で試行',
    checkedSnapshot: L.computeSelfCheckFingerprint(st)
  };

  const raw = L.serializeState(st);
  const restored = L.validateAndNormalizeImport(raw);
  assert.strictEqual(restored.ok, true);
  assert.strictEqual(restored.warnings.length, 0);
  assert.deepStrictEqual(restored.state, st);

  // 不完全JSON拒否
  assert.strictEqual(L.validateAndNormalizeImport(JSON.stringify({ tool: L.TOOL_ID, schemaVersion: '1.0', data: { meta: {} } })).ok, false);

  // 上限超過・負値・常に必須の対象外・Prototype Pollution・BiDi
  const bad = L.createEmptyState();
  bad.meta.caseTitle = '架空\u202EC市';
  bad.checks['CHK-M01'].status = '対象外';
  bad.checks['CHK-M01'].evidence = 'あ'.repeat(L.FIELD_LIMITS.checkEvidence + 5);
  bad.tco.categories.fixed.year1 = '-500';
  const badJson = JSON.stringify({
    tool: L.TOOL_ID,
    schemaVersion: '1.0',
    data: Object.assign({ __proto__: { polluted: true } }, bad)
  });
  const res = L.validateAndNormalizeImport(badJson);
  assert.strictEqual(res.ok, true);
  assert.strictEqual(({}).polluted, undefined);
  assert.strictEqual(res.state.meta.caseTitle, '架空C市');
  assert.strictEqual(res.state.checks['CHK-M01'].status, '');
  assert.strictEqual(res.state.checks['CHK-M01'].evidence.length, L.FIELD_LIMITS.checkEvidence);
  assert.strictEqual(res.state.tco.categories.fixed.year1, '');
  assert.ok(res.warnings.some((w) => w.includes('切り詰め')));
  assert.ok(res.warnings.some((w) => w.includes('不正な数値')));
});

test('静的検証：CSP・オフライン設計・インラインスタイル禁止・文字数上限・初期チェック状態・印刷ミラー・サムネイル存在', () => {
  const html = fs.readFileSync(path.join(lowcostDir, 'index.html'), 'utf8');
  const css = fs.readFileSync(path.join(lowcostDir, 'lowcost.css'), 'utf8');
  const appJs = fs.readFileSync(path.join(lowcostDir, 'lowcost-app.js'), 'utf8');
  const logicJs = fs.readFileSync(path.join(lowcostDir, 'lowcost-logic.js'), 'utf8');

  // Strict CSP
  assert.ok(html.includes("default-src 'none'"), 'CSP default-src none missing');
  assert.ok(html.includes("script-src 'self'"), 'CSP script-src self missing');
  assert.ok(html.includes("style-src 'self'"), 'CSP style-src self missing');
  assert.ok(html.includes("base-uri 'none'"), 'CSP base-uri none missing');
  assert.ok(html.includes("form-action 'none'"), 'CSP form-action none missing');

  // P2-2: chk-simple-included must NOT default to checked
  assert.ok(html.includes('<input type="checkbox" id="chk-simple-included">'), 'chk-simple-included should not default to checked');

  // No inline script, event handlers, or inline style attributes/mutations
  assert.strictEqual(/\son[a-z]+\s*=/i.test(html), false, 'Inline event handler detected in HTML');
  assert.strictEqual(/\sstyle\s*=/i.test(html), false, 'Inline style attribute detected in HTML');
  assert.strictEqual(/<script(?![^>]*\bsrc=)/i.test(html), false, 'Inline script tag detected in HTML');
  assert.strictEqual(/\bstyle\s*:/.test(appJs), false, 'Inline style attr in lowcost-app.js');
  assert.strictEqual(/\.style\./.test(appJs), false, 'Direct .style.* mutation in lowcost-app.js');

  // maxlength attributes in HTML & JS
  assert.ok(html.includes('id="meta-case" maxlength="200"'));
  assert.ok(html.includes('id="meta-note" maxlength="2000"'));
  assert.ok(html.includes('id="app-note" maxlength="2000"'));
  assert.ok(appJs.includes('L.FIELD_LIMITS.checkEvidence'));

  // No external resources in CSS/JS
  assert.strictEqual(/https?:\/\//i.test(css), false, 'External URL detected in CSS');
  assert.strictEqual(/https?:\/\//i.test(appJs), false, 'External URL detected in lowcost-app.js');
  assert.strictEqual(/https?:\/\//i.test(logicJs), false, 'External URL detected in lowcost-logic.js');

  // Forbidden DOM/storage/network APIs
  const forbiddenPatterns = [
    /\binnerHTML\b/,
    /\bouterHTML\b/,
    /\binsertAdjacentHTML\b/,
    /\bdocument\.write\b/,
    /\beval\s*\(/,
    /\bnew\s+Function\b/,
    /\blocalStorage\b/,
    /\bsessionStorage\b/,
    /\bindexedDB\b/,
    /\bfetch\s*\(/,
    /\bXMLHttpRequest\b/,
    /\bsendBeacon\b/
  ];
  for (const pat of forbiddenPatterns) {
    assert.strictEqual(pat.test(appJs), false, `Forbidden pattern ${pat} found in lowcost-app.js`);
    assert.strictEqual(pat.test(logicJs), false, `Forbidden pattern ${pat} found in lowcost-logic.js`);
  }

  // Print full-text mirror rules & thumbnail SVG
  assert.ok(css.includes('.step-panel[hidden]'), 'Print expansion rule missing in CSS');
  assert.ok(css.includes('.print-only-block'), 'Print block mirror rule missing in CSS');
  assert.ok(css.includes('.print-only-value'), 'Print value mirror rule missing in CSS');
  assert.ok(css.includes('table-layout: fixed'), 'Print fixed table layout missing in CSS');
  const thumbPath = path.resolve(__dirname, '../../docs/assets/thumbnails/tool-ai-vuln-lowcost.svg');
  assert.ok(fs.existsSync(thumbPath), 'Thumbnail SVG missing');
});

console.log(`ALL ${passed} LOWCOST TCO LOGIC TESTS PASSED`);
