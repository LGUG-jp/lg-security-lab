import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const QUIZ_DIR = path.resolve(__dirname, "../../docs/quiz");
const DATA_DIR = path.join(QUIZ_DIR, "data");
const JS_DIR = path.join(QUIZ_DIR, "js");

const exporterUrl = pathToFileURL(path.join(JS_DIR, "exporter.js")).href;
const {
  MAX_EXPORT_QUESTIONS,
  escapeJsonForInlineScript,
  escapeCssForInlineStyle,
  escapeJsForInlineScript,
  stripEsmSyntax,
  buildExportFilename,
  selectQuestionsForExport,
  buildStandaloneHtml,
} = await import(exporterUrl);

function loadProductionBank() {
  const manifest = JSON.parse(fs.readFileSync(path.join(DATA_DIR, "manifest.json"), "utf8"));
  const questions = [];
  for (const g of manifest.genres) {
    const payload = JSON.parse(fs.readFileSync(path.join(DATA_DIR, g.file), "utf8"));
    questions.push(...payload.questions);
  }
  return { manifest, questions };
}

function makeSeededRng(seed = 42) {
  let s = seed >>> 0;
  return () => {
    s = (1664525 * s + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

test("selectQuestionsForExport enforces 50-question upper cap and reports shortfall accurately", () => {
  const { questions } = loadProductionBank();

  // 合成65問プールで60問指定 → 上限50問にキャップされること
  const largePool = [];
  for (let i = 0; i < 65; i += 1) {
    const base = questions[i % questions.length];
    largePool.push({ ...base, id: `synth-${i}` });
  }
  const cappedRes = selectQuestionsForExport(largePool, {
    count: 60,
    rng: makeSeededRng(11),
  });
  assert.equal(cappedRes.actualCount, MAX_EXPORT_QUESTIONS);
  assert.equal(cappedRes.actualCount, 50);
  assert.equal(cappedRes.capped, true);
  assert.equal(cappedRes.shortfall, false);
  assert.equal(new Set(cappedRes.questions.map((q) => q.id)).size, 50);
  // displayOptions が含まれていない（配布先で毎回シャッフルされる）こと
  assert.ok(cappedRes.questions.every((q) => !("displayOptions" in q)));

  // 上限ちょうどと、候補が1問足りない場合を区別する。
  const exact = selectQuestionsForExport(largePool.slice(0, 50), {
    count: 50,
    rng: makeSeededRng(12),
  });
  assert.equal(exact.actualCount, 50);
  assert.equal(exact.shortfall, false);
  assert.equal(exact.capped, false);

  const shortfallRes = selectQuestionsForExport(largePool.slice(0, 49), {
    count: 50,
    rng: makeSeededRng(12),
  });
  assert.equal(shortfallRes.actualCount, 49);
  assert.equal(shortfallRes.shortfall, true);
  assert.equal(shortfallRes.capped, false);
});

test("配布用の抽出ではテーマが違っても同じ目標を避け、全件指定なら重複する目標も残す", () => {
  const pool = [
    ["管理", "報告"], ["管理", "確認"], ["運用", "報告"], ["運用", "報告"],
  ].map(([genre, goal], i) => ({
    id: `q${i}`, status: "approved", genre, learning: { theme: genre, goal },
  }));
  const sample = selectQuestionsForExport(pool, { count: 2, rng: () => 0.99 });
  assert.deepEqual(sample.questions.map((q) => q.genre).sort(), ["管理", "運用"]);
  assert.deepEqual(sample.questions.map((q) => q.learning.goal).sort(), ["報告", "確認"]);

  const all = selectQuestionsForExport(pool, { count: pool.length, rng: makeSeededRng() });
  assert.deepEqual(all.questions.map((q) => q.id).sort(), ["q0", "q1", "q2", "q3"]);
  assert.equal(all.shortfall, false);
});

test("escapeJsonForInlineScript neutralizes script-closing tags, HTML comments, and line separators", () => {
  const dangerous = {
    prompt: "</script><script>alert(1)</script><!-- comment -->\u2028\u2029&<>",
  };
  const escaped = escapeJsonForInlineScript(dangerous);
  assert.ok(!escaped.includes("</script"));
  assert.ok(!escaped.includes("<!--"));
  assert.ok(!escaped.includes("-->"));
  assert.ok(!escaped.includes("\u2028"));
  assert.ok(!escaped.includes("\u2029"));
  assert.deepEqual(JSON.parse(escaped), dangerous);
});

test("escapeCssForInlineStyle and escapeJsForInlineScript neutralize closing tags", () => {
  assert.ok(!escapeCssForInlineStyle("body{content:'</STYLE>'}").toLowerCase().includes("</style"));
  assert.ok(!escapeJsForInlineScript("const s = '</SCRIPT>';").toLowerCase().includes("</script"));
});

test("buildExportFilename formats local date as security-quiz-YYYYMMDD.html", () => {
  const dt = new Date(2026, 11, 22, 10, 30, 0);
  assert.equal(buildExportFilename(dt), "security-quiz-20261222.html");
});

test("buildStandaloneHtml bundles real quiz.css, engine.js, app.js cleanly with valid JS syntax and CSP", () => {
  const { manifest, questions } = loadProductionBank();
  const cssText = fs.readFileSync(path.join(QUIZ_DIR, "quiz.css"), "utf8");
  const engineCode = fs.readFileSync(path.join(JS_DIR, "engine.js"), "utf8");
  const appCode = fs.readFileSync(path.join(JS_DIR, "app.js"), "utf8");

  const selection = selectQuestionsForExport(questions, {
    count: 10,
    rng: makeSeededRng(99),
  });

  const html = buildStandaloneHtml({
    manifest,
    questions: selection.questions,
    config: {
      mode: "test",
      audience: "all",
      genres: manifest.genres.map((g) => g.id),
      difficulty: "all",
      requestedCount: selection.requestedCount,
      poolCount: selection.poolCount,
      shortfall: selection.shortfall,
    },
    cssText,
    engineCode,
    appCode,
    exportedAt: new Date(2026, 11, 22, 12, 0, 0),
  });

  // 外部スクリプト・外部スタイルシートを含まないこと
  assert.ok(!/<script[^>]+src=/i.test(html));
  assert.ok(!/<link[^>]+rel=["']stylesheet["']/i.test(html));
  assert.ok(!html.includes("portal-header.js"));
  assert.ok(!html.includes("portal-header.css"));
  assert.ok(!html.includes('id="file-protocol-notice"'));
  assert.ok(html.includes('http-equiv="Content-Security-Policy"'));
  const license = fs.readFileSync(path.resolve(QUIZ_DIR, "../../LICENSE"), "utf8");
  assert.ok(html.includes(license.trim().replace(/\r\n/g, "\n")));
  assert.ok(html.includes("window.__LG_QUIZ_STANDALONE__ ="));
  assert.ok(html.includes('value="test" checked'));

  // バンドル済みJSに import/export が残らず、JS構文エラーがないこと
  const bundled = `(function () {\n"use strict";\n${stripEsmSyntax(engineCode)}\n${stripEsmSyntax(appCode)}\n})();`;
  assert.ok(!/^\s*import\s+/m.test(bundled));
  assert.ok(!/^\s*export\s+/m.test(bundled));
  assert.doesNotThrow(() => new Function(bundled));
});

test("buildStandaloneHtml rejects empty or >50 question sets", () => {
  const { manifest, questions } = loadProductionBank();
  assert.throws(() => buildStandaloneHtml({ manifest, questions: [] }));

  const over50 = Array.from({ length: 51 }, (_, i) => ({ ...questions[0], id: `q-${i}` }));
  assert.throws(() => buildStandaloneHtml({ manifest, questions: over50 }));
});


test("1ジャンルだけ配布しても選択外を未測定と表示できるよう全ジャンルの名称を収録する", () => {
  const { manifest, questions } = loadProductionBank();
  const selected = questions.filter(q => q.genre === "governance").slice(0, 5);
  const html = buildStandaloneHtml({
    manifest, questions: selected,
    config: { genres: ["governance"], mode: "test" },
  });
  const script = html.match(/window\.__LG_QUIZ_STANDALONE__ = (.*?);\s*<\/script>/s);
  assert.ok(script);
  const payload = JSON.parse(script[1]);
  assert.deepEqual(payload.manifest.genres.map(g => g.id), manifest.genres.map(g => g.id));
  assert.deepEqual(payload.config.genres, ["governance"]);
  assert.equal(payload.questions.length, 5);
  assert.ok(payload.questions.every(q => q.genre === "governance"));
  assert.match(html, /id="genre-radar"/);
});

test("資料付き23問と通常問題を混ぜて配布しても各問の資料2点の行と順序を保持する", () => {
  const { manifest, questions } = loadProductionBank();
  const ids = [
    "gov-016", "arch-024", "gov-096",
    ...Array.from({ length: 15 }, (_, i) => `gov-${107 + i}`),
    ...Array.from({ length: 5 }, (_, i) => `arch-0${43 + i}`),
  ];
  const pool = ids.map(id => questions.find(q => q.id === id));
  for (const q of pool) assert.equal(q.exhibits.length, 2, q.id);
  pool.push(questions.find(q => !q.exhibits));
  const selected = selectQuestionsForExport(pool, { count: pool.length, rng: makeSeededRng() });
  const html = buildStandaloneHtml({ manifest, questions: selected.questions });
  const script = html.match(/window\.__LG_QUIZ_STANDALONE__ = (.*?);\s*<\/script>/s);
  const payload = JSON.parse(script[1]);
  for (const original of pool) {
    const bundled = payload.questions.find(q => q.id === original.id);
    assert.deepEqual(bundled.exhibits, original.exhibits);
    assert.equal(bundled.displayOptions, undefined);
  }
});
