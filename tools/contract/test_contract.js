'use strict';

const assert = require('assert');
const fs = require('fs');
const path = require('path');

const contractDir = path.resolve(__dirname, '../../docs/tools/ai-vulnerability/contract');
const L = require(path.join(contractDir, 'contract-logic.js'));

let passed = 0;
function test(name, fn) {
  fn();
  passed += 1;
}

test('マスタ件数が仕様（4レイヤー・18契約項目・13比較項目）と一致する', () => {
  assert.strictEqual(L.DELIVERY_TYPES.length, 5);
  assert.strictEqual(L.DEMARCATION_LAYERS.length, 4);
  assert.strictEqual(L.CONTRACT_DOMAINS.length, 6);
  assert.strictEqual(L.CONTRACT_ITEMS.length, 18);
  assert.strictEqual(L.COMPARISON_ITEMS.length, 13);
  assert.strictEqual(L.MAX_CANDIDATES, 5);

  const cntIds = new Set(L.CONTRACT_ITEMS.map((x) => x.id));
  const cmpIds = new Set(L.COMPARISON_ITEMS.map((x) => x.id));
  assert.strictEqual(cntIds.size, 18);
  assert.strictEqual(cmpIds.size, 13);
});

test('初期状態のサマリー集計が整合する', () => {
  const st = L.createEmptyState();
  const s = L.computeSummary(st);
  assert.deepStrictEqual(s.contract, {
    total: 18,
    confirmed: 0,
    inProgress: 0,
    action: 0,
    excluded: 0,
    unanswered: 18
  });
  assert.strictEqual(s.demarcation.total, 4);
  assert.strictEqual(s.demarcation.confirmed, 0);
  assert.strictEqual(s.candidates.total, 2);
  assert.strictEqual(s.requirements.must + s.requirements.desired, 13);
});

test('契約確認18項目の判定と対象外理由必須ルールが機能する', () => {
  assert.strictEqual(L.evaluateContractItem('CNT-001', '', ''), '未回答');
  assert.strictEqual(L.evaluateContractItem('CNT-001', '確認済', ''), '確認済');
  assert.strictEqual(L.evaluateContractItem('CNT-001', '確認中', ''), '確認中');
  assert.strictEqual(L.evaluateContractItem('CNT-001', '未確認', ''), '要確認');
  assert.strictEqual(L.evaluateContractItem('CNT-001', '対象外', ''), '個別確認要');
  assert.strictEqual(L.evaluateContractItem('CNT-001', '対象外', '   '), '個別確認要');
  assert.strictEqual(L.evaluateContractItem('CNT-001', '対象外', '円建て契約のため為替対象外'), '対象外');
});

test('条件適合方式：必須条件の×のみで除外し、？は問い合わせ対象、希望条件は点数化・順位化しない', () => {
  const st = L.createEmptyState();
  // 全必須項目を○にした候補1
  const c1 = st.candidates[0];
  c1.name = '架空サービスA';
  L.COMPARISON_ITEMS.forEach((item) => {
    const lv = st.requirements[item.id].level;
    if (lv === '必須') c1.facts[item.id].fact = '○';
    else c1.facts[item.id].fact = '×'; // 希望条件がすべて×でも除外されない
  });
  const ev1 = L.evaluateCandidate(c1, st.requirements);
  assert.strictEqual(ev1.judgment, '必須条件適合');
  assert.strictEqual(ev1.mustUnmet, 0);
  assert.strictEqual(ev1.desiredUnmet, 5);
  assert.strictEqual('totalScore' in ev1, false);
  assert.strictEqual('rank' in ev1, false);

  // 必須条件に？がある候補2 → 除外ではなく確認待ち（問い合わせ対象）
  const c2 = st.candidates[1];
  c2.name = '架空サービスB';
  L.COMPARISON_ITEMS.forEach((item) => {
    c2.facts[item.id].fact = '○';
  });
  c2.facts['CMP-009'].fact = '？';
  c2.facts['CMP-009'].evidence = '自動修復機能の処理リージョンを事業者へ照会中';
  const ev2 = L.evaluateCandidate(c2, st.requirements);
  assert.strictEqual(ev2.judgment, '確認待ち（問い合わせ対象）');
  assert.strictEqual(ev2.mustUnknown, 1);
  assert.strictEqual(ev2.inquiryItems.length, 1);
  assert.strictEqual(ev2.inquiryItems[0].id, 'CMP-009');

  // 必須条件に×が1件でもあれば対象外
  const c3 = L.createCandidate(3);
  c3.name = '架空サービスC';
  L.COMPARISON_ITEMS.forEach((item) => {
    c3.facts[item.id].fact = '○';
  });
  c3.facts['CMP-001'].fact = '×';
  const ev3 = L.evaluateCandidate(c3, st.requirements);
  assert.strictEqual(ev3.judgment, '対象外（必須不適合）');
  assert.deepStrictEqual(ev3.unmetMustIds, ['CMP-001']);
});

test('架空データでのJSON保存・復元が往復完全一致する', () => {
  const st = L.createEmptyState();
  st.meta.reviewDate = '2026-12-20';
  st.meta.caseTitle = '架空B市 公開Webシステム診断調達';
  st.meta.systemName = '架空電子申請システム';
  st.meta.deliveryType = 'scratch';
  st.meta.department = '情報政策課';
  st.meta.reviewer = '担当A';
  st.demarcation['LAY-01'].primaryOwner = '委託先・事業者';
  st.demarcation['LAY-01'].approvalStatus = '確認済';
  st.demarcation['LAY-01'].memo = '仕様書第5条に明記';
  st.contract['CNT-001'].status = '確認済';
  st.contract['CNT-001'].evidence = '税抜JPY一律見積を確認';
  st.contract['CNT-003'].status = '対象外';
  st.contract['CNT-003'].exclusionReason = '通常価格のみ利用';
  st.requirements['CMP-007'].level = '必須';
  st.candidates[0].name = '架空事業者X';
  st.candidates[0].facts['CMP-007'].fact = '？';
  st.candidates[0].facts['CMP-007'].evidence = 'AI機能分の対象範囲を照会中';

  const raw = L.serializeState(st);
  const restored = L.validateAndNormalizeImport(raw);
  assert.strictEqual(restored.ok, true);
  assert.strictEqual(restored.warnings.length, 0);
  assert.deepStrictEqual(restored.state, st);
});

test('異常系JSON（不正構文・別ツール・未定義値・BiDi・Prototype Pollution）を安全に処理する', () => {
  assert.strictEqual(L.validateAndNormalizeImport('').ok, false);
  assert.strictEqual(L.validateAndNormalizeImport('{broken').ok, false);
  assert.strictEqual(L.validateAndNormalizeImport('[]').ok, false);
  assert.strictEqual(L.validateAndNormalizeImport(JSON.stringify({ tool: 'other-tool', schemaVersion: '1.0', data: {} })).ok, false);

  const malformed = JSON.stringify({
    tool: L.TOOL_ID,
    schemaVersion: '1.0',
    data: {
      __proto__: { polluted: true },
      meta: {
        reviewDate: '2026/12/20',
        caseTitle: '架空\u202E市<script>alert(1)</script>',
        deliveryType: 'invalid-type'
      },
      contract: {
        'CNT-001': { status: '不正状態', evidence: 'ok\u0000text' }
      },
      candidates: [
        { name: 'A', facts: { 'CMP-001': { fact: '△' } } },
        { name: 'B' }, { name: 'C' }, { name: 'D' }, { name: 'E' }, { name: 'F' }
      ]
    }
  });
  const res = L.validateAndNormalizeImport(malformed);
  assert.strictEqual(res.ok, true);
  assert.strictEqual(({}).polluted, undefined);
  assert.strictEqual(res.state.meta.reviewDate, '');
  assert.strictEqual(res.state.meta.caseTitle, '架空市<script>alert(1)</script>');
  assert.strictEqual(res.state.meta.deliveryType, '');
  assert.strictEqual(res.state.contract['CNT-001'].status, '');
  assert.strictEqual(res.state.contract['CNT-001'].evidence, 'oktext');
  assert.strictEqual(res.state.candidates.length, 5);
  assert.strictEqual(res.state.candidates[0].facts['CMP-001'].fact, '');
  assert.ok(res.warnings.length >= 4);
});


test('HTML・CSS・JSのオフライン完結・CSP・XSS防止・無断永続化禁止ルールを満たす', () => {
  const html = fs.readFileSync(path.join(contractDir, 'index.html'), 'utf8');
  const css = fs.readFileSync(path.join(contractDir, 'contract.css'), 'utf8');
  const appJs = fs.readFileSync(path.join(contractDir, 'contract-app.js'), 'utf8');
  const logicJs = fs.readFileSync(path.join(contractDir, 'contract-logic.js'), 'utf8');

  // Strict CSP
  assert.ok(html.includes("default-src 'none'"), 'CSP default-src none missing');
  assert.ok(html.includes("script-src 'self'"), 'CSP script-src self missing');
  assert.ok(html.includes("style-src 'self'"), 'CSP style-src self missing');
  assert.ok(html.includes("base-uri 'none'"), 'CSP base-uri none missing');
  assert.ok(html.includes("form-action 'none'"), 'CSP form-action none missing');

  // No inline script/event handlers
  assert.strictEqual(/\son[a-z]+\s*=/i.test(html), false, 'Inline event handler detected in HTML');
  assert.strictEqual(/<script(?![^>]*\bsrc=)/i.test(html), false, 'Inline script tag detected in HTML');

  // No external resources in CSS/JS
  assert.strictEqual(/https?:\/\//i.test(css), false, 'External URL detected in CSS');
  assert.strictEqual(/https?:\/\//i.test(appJs), false, 'External URL detected in contract-app.js');
  assert.strictEqual(/https?:\/\//i.test(logicJs), false, 'External URL detected in contract-logic.js');

  // No innerHTML, outerHTML, insertAdjacentHTML, document.write, eval, Function, localStorage, sessionStorage, fetch, XMLHttpRequest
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
    assert.strictEqual(pat.test(appJs), false, `Forbidden pattern ${pat} found in contract-app.js`);
    assert.strictEqual(pat.test(logicJs), false, `Forbidden pattern ${pat} found in contract-logic.js`);
  }

  // Print-expand rule & thumbnail existence
  assert.ok(css.includes('.step-panel[hidden]'), 'Print expansion rule missing in CSS');
  assert.ok(css.includes('.domain-group[hidden]'), 'Print domain-group expansion rule missing in CSS');
  const thumbPath = path.resolve(__dirname, '../../docs/assets/thumbnails/tool-ai-vuln-contract.svg');
  assert.ok(fs.existsSync(thumbPath), 'Thumbnail SVG missing');
});

console.log(`ALL ${passed} CONTRACT LOGIC TESTS PASSED`);
