import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DOCS_DIR = path.resolve(__dirname, "../../docs");
const PORTAL_JS_DIR = path.join(DOCS_DIR, "assets/portal");
const CATALOG_PATH = path.join(DOCS_DIR, "data/catalog.json");

async function importEsmFile(filename, depMap = {}) {
  let code = fs.readFileSync(path.join(PORTAL_JS_DIR, filename), "utf8");
  for (const [spec, dataUrl] of Object.entries(depMap)) {
    code = code.replaceAll(`"${spec}"`, `"${dataUrl}"`).replaceAll(`'${spec}'`, `'${dataUrl}'`);
  }
  const url = `data:text/javascript;base64,${Buffer.from(code, "utf8").toString("base64")}`;
  return { mod: await import(url), url };
}

const { mod: catalogMod, url: catalogUrl } = await importEsmFile("catalog.js");
const { mod: stateMod, url: stateUrl } = await importEsmFile("state.js");
const { mod: renderMod } = await importEsmFile("render.js", {
  "./state.js": stateUrl,
});
const { mod: topicSyncMod } = await importEsmFile("topic-sync.js", {
  "./catalog.js": catalogUrl,
  "./state.js": stateUrl,
});
const prodRaw = JSON.parse(fs.readFileSync(CATALOG_PATH, "utf8"));

/**
 * 固定件数の挙動検証に使う専用テストデータ。
 * 実カタログ（docs/data/catalog.json）に教材を追加してもテストが壊れないように分離する。
 */
const FIXTURE_CATALOG = {
  taxonomies: {
    purposes: [
      { id: "learn", label: "学ぶ" },
      { id: "research", label: "調べる" },
      { id: "practice", label: "実務に使う" },
      { id: "trends", label: "研究・動向" },
    ],
    types: [
      { id: "training", label: "研修" },
      { id: "quiz", label: "理解度テスト" },
      { id: "guide", label: "ガイド" },
      { id: "tool", label: "Webツール" },
      { id: "research", label: "研究" },
    ],
    audiences: [
      { id: "all_staff", label: "全職員" },
      { id: "it_staff", label: "情シス担当" },
      { id: "manager", label: "管理職" },
    ],
    themes: [
      { id: "ai-vulnerability", label: "AI脆弱性診断" },
      { id: "governance", label: "法制度・ガバナンス" },
      { id: "global-threats", label: "国際脅威動向" },
    ],
    formats: [
      { id: "html_slide", label: "HTMLスライド" },
      { id: "web_app", label: "Webアプリ" },
      { id: "html_guide", label: "HTMLガイド" },
    ],
  },
  items: [
    {
      id: "training-general-2026",
      published: true,
      type: "training",
      purpose: "learn",
      title: "テスト研修A（全職員）",
      summary: "全職員向けテスト研修",
      theme: "governance",
      themes: ["governance"],
      audiences: ["all_staff"],
      formats: ["html_slide"],
      year: "2026",
      fiscal_year: "令和8年度",
      version: "v1.0",
      updated_at: "2026-12-20",
      primary_action: { label: "スライドを開く", href: "training/general/2026/view.html" },
    },
    {
      id: "training-ai-vuln-2026",
      published: true,
      type: "training",
      purpose: "learn",
      title: "テスト研修B（AI脆弱性診断）",
      summary: "AI脆弱性診断の実践研修",
      theme: "ai-vulnerability",
      themes: ["ai-vulnerability"],
      audiences: ["it_staff"],
      formats: ["html_slide"],
      year: "2026",
      fiscal_year: "令和8年度",
      version: "v1.1",
      updated_at: "2026-12-19",
      primary_action: { label: "閲覧用スライドを開く", href: "training/topics/ai-vulnerability/2026/ai-vulnerability-training_view.html" },
    },
    {
      id: "quiz-lg-security-2026",
      published: true,
      type: "quiz",
      purpose: "learn",
      title: "テスト理解度テスト",
      summary: "理解度チェック",
      theme: "governance",
      themes: ["governance"],
      audiences: ["all_staff"],
      formats: ["web_app"],
      year: "2026",
      fiscal_year: "令和8年度",
      version: "v1.0",
      updated_at: "2026-12-20",
      primary_action: { label: "テストを始める", href: "quiz/index.html" },
    },
    {
      id: "guide-01-ai-vuln-hearing",
      published: true,
      type: "guide",
      purpose: "research",
      title: "テストガイド01（AI診断ヒアリング）",
      summary: "ヒアリングガイド",
      theme: "ai-vulnerability",
      themes: ["ai-vulnerability"],
      audiences: ["it_staff"],
      formats: ["html_guide"],
      year: "2026",
      fiscal_year: "令和8年度",
      version: "v2.0",
      updated_at: "2026-12-18",
      primary_action: { label: "ガイドを読む", href: "guides/ai-vulnerability/01_initial-hearing-and-adoption-guide.html" },
    },
    {
      id: "tool-ai-vuln-hearing",
      published: true,
      type: "tool",
      purpose: "practice",
      title: "テストWebツール（ヒアリング）",
      summary: "ヒアリングWebツール",
      theme: "ai-vulnerability",
      themes: ["ai-vulnerability"],
      audiences: ["it_staff"],
      formats: ["web_app"],
      year: "2026",
      fiscal_year: "令和8年度",
      version: "v2.1",
      updated_at: "2026-12-18",
      primary_action: { label: "Webツールを開く", href: "tools/ai-vulnerability/hearing/index.html" },
    },
    {
      id: "research-06-global-threats",
      published: true,
      type: "research",
      purpose: "trends",
      title: "テスト研究レポート",
      summary: "国際脅威動向",
      theme: "global-threats",
      themes: ["global-threats"],
      audiences: ["manager"],
      formats: ["html_guide"],
      year: "2026",
      fiscal_year: "令和8年度",
      version: "v1.0",
      updated_at: "2026-12-17",
      primary_action: { label: "レポートを読む", href: "guides/global-threats/06.html" },
    },
    {
      id: "draft-hidden-item",
      published: false,
      type: "guide",
      purpose: "research",
      title: "非公開ドラフト",
      summary: "公開されない項目",
      theme: "governance",
      themes: ["governance"],
      audiences: ["it_staff"],
      formats: ["html_guide"],
      year: "2026",
      fiscal_year: "令和8年度",
      version: "v0.1",
      updated_at: "2026-12-20",
      primary_action: { label: "開く", href: "guides/draft.html" },
    },
  ],
  changelog: [
    { date: "2026-12-20", title: "テスト更新", item_id: "training-general-2026" },
  ],
};

test("fetchCatalog loads and normalizes production docs/data/catalog.json without hardcoded counts", async () => {
  const fakeFetch = async () => ({
    ok: true,
    status: 200,
    json: async () => prodRaw,
  });
  const loaded = await catalogMod.fetchCatalog("data/catalog.json", fakeFetch);
  const expectedPublished = prodRaw.items.filter((i) => i.published).length;
  assert.equal(loaded.items.length, expectedPublished);
  assert.ok(loaded.items.length > 0);
  assert.equal(loaded.updates.length, (prodRaw.changelog || []).length);
  for (const item of loaded.items) {
    assert.ok(item.id && item.title && item.purpose && item.type);
    assert.ok(item.primaryAction && item.primaryAction.url);
    if (item.year) {
      assert.ok(loaded.maps.yearLabelMap[item.year], `missing yearLabelMap for ${item.year}`);
    }
  }
});

test("fetchCatalog normalizes fixture catalog and excludes draft items", async () => {
  const fakeFetch = async () => ({
    ok: true,
    status: 200,
    json: async () => FIXTURE_CATALOG,
  });
  const loaded = await catalogMod.fetchCatalog("data/catalog.json", fakeFetch);
  assert.equal(loaded.items.length, 6);
  const learnItems = loaded.items.filter((i) => i.purpose === "learn");
  assert.equal(learnItems.length, 3);
  assert.equal(learnItems.filter((i) => i.type === "training").length, 2);
  assert.equal(learnItems.filter((i) => i.type === "quiz").length, 1);
});

test("fetchCatalog rejects HTTP 404 cleanly and succeeds on retry (P2-2)", async () => {
  let attempt = 0;
  const flakyFetch = async () => {
    attempt += 1;
    if (attempt === 1) return { ok: false, status: 404, json: async () => ({}) };
    return { ok: true, status: 200, json: async () => FIXTURE_CATALOG };
  };
  await assert.rejects(() => catalogMod.fetchCatalog("data/catalog.json", flakyFetch), /HTTP 404/);
  const recovered = await catalogMod.fetchCatalog("data/catalog.json", flakyFetch);
  assert.equal(recovered.items.length, 6);
});

test("fetchCatalog rejects malformed JSON cleanly and succeeds on retry (P2-2)", async () => {
  let attempt = 0;
  const flakyFetch = async () => {
    attempt += 1;
    if (attempt === 1) {
      return {
        ok: true,
        status: 200,
        json: async () => { throw new SyntaxError("Unexpected token"); },
      };
    }
    return { ok: true, status: 200, json: async () => FIXTURE_CATALOG };
  };
  await assert.rejects(() => catalogMod.fetchCatalog("data/catalog.json", flakyFetch), /JSONの解析に失敗/);
  const recovered = await catalogMod.fetchCatalog("data/catalog.json", flakyFetch);
  assert.equal(recovered.items.length, 6);
});

test("validateCatalogPayload rejects missing required fields cleanly (P2-2)", () => {
  assert.throws(() => catalogMod.validateCatalogPayload(null), /オブジェクトではありません/);
  assert.throws(() => catalogMod.validateCatalogPayload({}), /taxonomies/);
  assert.throws(() => catalogMod.validateCatalogPayload({ taxonomies: {} }), /items/);
  assert.throws(
    () => catalogMod.validateCatalogPayload({ taxonomies: {}, items: [{ id: "x", title: "T" }] }),
    /primary_action\.href/,
  );
});

test("state hash routing & filtering support purpose=learn, type=training/quiz, and #main skip-link preservation", () => {
  const { items } = catalogMod.normalizeCatalog(FIXTURE_CATALOG);
  const st = stateMod.createInitialState();

  stateMod.applyHashToState("#catalog?purpose=learn&q=AI", st);
  assert.equal(st.page, "catalog");
  assert.equal(st.purpose, "learn");
  assert.equal(st.query, "AI");
  assert.equal(stateMod.filterAndSortItems(items, st).length, 1);

  // P2: 「本文へ移動」(#main) ではカタログ画面・検索語・絞り込みを維持する
  const mainRoute = stateMod.applyHashToState("#main", st);
  assert.equal(mainRoute.preserveState, true);
  assert.equal(mainRoute.scrollToId, "main");
  assert.equal(mainRoute.focusTargetId, "main");
  assert.equal(st.page, "catalog");
  assert.equal(st.purpose, "learn");
  assert.equal(st.query, "AI");

  stateMod.applyHashToState("#catalog?purpose=learn", st);
  assert.equal(stateMod.filterAndSortItems(items, st).length, 3);
  assert.equal(stateMod.buildHash(st), "#catalog?purpose=learn");

  stateMod.applyHashToState("#catalog?purpose=learn&type=training", st);
  assert.equal(stateMod.filterAndSortItems(items, st).length, 2);

  stateMod.applyHashToState("#catalog?purpose=learn&type=quiz", st);
  assert.equal(stateMod.filterAndSortItems(items, st).length, 1);

  stateMod.applyHashToState("#training", st);
  assert.equal(st.purpose, "learn");
  assert.equal(st.type, "training");
  assert.equal(stateMod.filterAndSortItems(items, st).length, 2);
});

test("catalog normalization generates dynamic yearLabelMap without hardcoding fiscal year", () => {
  const sample = structuredClone(FIXTURE_CATALOG);
  sample.items.push({
    ...structuredClone(FIXTURE_CATALOG.items[0]),
    id: "future-2027-item",
    year: "2027",
    fiscal_year: "令和9年度",
    updated_at: "2027-04-01",
  });
  const normalized = catalogMod.normalizeCatalog(sample);
  assert.equal(normalized.maps.yearLabelMap["2026"], "令和8年度（2026）");
  assert.equal(normalized.maps.yearLabelMap["2027"], "令和9年度（2027）");
});

test("topic-sync computes per-theme counts and preserves AI hub anchor IDs (#guide-01, #tool-hearing, #training-ai-vuln)", () => {
  const { items } = catalogMod.normalizeCatalog(FIXTURE_CATALOG);
  const ai = topicSyncMod.computeTopicCounts(items, "ai-vulnerability");
  assert.equal(ai.counts.total, 3);
  assert.equal(ai.counts.guide, 1);
  assert.equal(ai.counts.tool, 1);
  assert.equal(ai.counts.training, 1);

  const guideItem = ai.items.find((i) => i.id === "guide-01-ai-vuln-hearing");
  const toolItem = ai.items.find((i) => i.id === "tool-ai-vuln-hearing");
  const trainingItem = ai.items.find((i) => i.id === "training-ai-vuln-2026");

  const guideRow = topicSyncMod.renderHubIndexRow(guideItem, "../../");
  assert.ok(guideRow.includes('id="guide-01"'));
  assert.ok(guideRow.includes('data-item-id="guide-01-ai-vuln-hearing"'));
  assert.ok(topicSyncMod.renderHubIndexRow(toolItem, "../../").includes('id="tool-hearing"'));
  assert.ok(topicSyncMod.renderHubIndexRow(trainingItem, "../../").includes('id="training-ai-vuln"'));

  // 複数の配布物を持つ研修スライドは2ボタン（主操作＋詳細・配布物モーダル）に集約し、テーマページ自身のリンクは含めない
  const { items: prodItems } = catalogMod.normalizeCatalog(prodRaw);
  const prodTraining = prodItems.find((i) => i.id === "training-ai-vuln-2026");
  const hubTrainingRow = topicSyncMod.renderHubIndexRow(prodTraining, "../../", "training-ai-vuln", "ai-vulnerability");
  assert.ok(!hubTrainingRow.includes("topics/ai-vulnerability/index.html"), "self topic link should be omitted on the same topic page");
  assert.ok(hubTrainingRow.includes('data-open-detail="training-ai-vuln-2026"'), "multi-action hub row should open detail modal");
  assert.ok(hubTrainingRow.includes("詳細・配布物"));
  assert.ok(!prodRaw.items.some((i) => (i.secondary_actions || []).some((a) => a.label === "テーマページを見る")), "catalog.json should not include redundant topic page buttons");

  const gov = topicSyncMod.computeTopicCounts(items, "governance");
  assert.equal(gov.counts.total, 2);
  const cardHtml = topicSyncMod.renderTopicCard(gov.items[0], "../../");
  assert.ok(cardHtml.includes('class="card resource-card"'));
  assert.ok(cardHtml.includes('href="../../'));
});

test("syncTopicPage clears stale cards on valid 0-item fetch, but preserves fallback on fetch failure", async () => {
  const makeFakeDoc = (themeId) => {
    const countEl = { dataset: { topicCount: "guide", topicFmt: "実務ガイド（{n}本）" }, textContent: "実務ガイド（2本）" };
    const listEl = {
      dataset: { topicList: "guide", topicListStyle: "topic-card" },
      innerHTML: '<article class="card resource-card"><a href="../../guides/stale.html">古い資料</a></article>',
      querySelectorAll: () => [],
    };
    return {
      body: { dataset: { topicTheme: themeId, topicRoot: "../../" } },
      countEl,
      listEl,
      querySelectorAll(selector) {
        if (selector === "[data-topic-count]") return [countEl];
        if (selector === "[data-topic-list]") return [listEl];
        return [];
      },
    };
  };

  // Case 1: 正常取得で該当テーマの公開資料が 0 件 -> 「0本」に更新し、古い資料カード・リンクを消す
  const emptyCatalog = structuredClone(FIXTURE_CATALOG);
  emptyCatalog.items = emptyCatalog.items.filter((i) => i.theme !== "ai-vulnerability");
  const docZero = makeFakeDoc("ai-vulnerability");
  const okZero = await topicSyncMod.syncTopicPage(docZero, async () => ({
    ok: true,
    status: 200,
    json: async () => emptyCatalog,
  }));
  assert.equal(okZero, true);
  assert.equal(docZero.countEl.textContent, "実務ガイド（0本）");
  assert.ok(!docZero.listEl.innerHTML.includes("stale.html"));
  assert.ok(!docZero.listEl.innerHTML.includes("resource-card"));
  assert.ok(docZero.listEl.innerHTML.includes("現在公開中の資料はありません"));

  // Case 2: 取得失敗 -> 既存の静的フォールバック HTML を維持する
  const docFail = makeFakeDoc("ai-vulnerability");
  const okFail = await topicSyncMod.syncTopicPage(docFail, async () => ({
    ok: false,
    status: 500,
    json: async () => ({}),
  }));
  assert.equal(okFail, false);
  assert.equal(docFail.countEl.textContent, "実務ガイド（2本）");
  assert.ok(docFail.listEl.innerHTML.includes("stale.html"));
});

test("renderHomeFeatured outputs grid-compatible featured-row markup matching portal-home.css", () => {
  const { items } = catalogMod.normalizeCatalog(prodRaw);
  const fakeEl = { homeFeaturedGrid: { innerHTML: "" } };
  renderMod.renderHomeFeatured(fakeEl, items);
  const html = fakeEl.homeFeaturedGrid.innerHTML;
  assert.ok(html.includes('<article class="featured-row">'));
  assert.ok(html.includes('<div class="featured-info">'));
  assert.ok(html.includes('<div class="featured-kicker">'));
  assert.ok(html.includes('class="btn btn-ghost btn-sm" data-open-detail='));
  assert.ok(!html.includes("featured-row-head"), "featured-row-head wrapper collapses the 2-column grid");
  assert.ok(!html.includes("btn-detail-link"), "undefined btn-detail-link class breaks button styling");
});

test("topic-sync resolves cross-theme collection hub (course-emergency-package)", async () => {
  const { items, collections, updates } = catalogMod.normalizeCatalog(prodRaw);
  const topic = prodRaw.taxonomies.themes.find((t) => t.id === "emergency-package");
  const news = updates.find((u) => u.theme === topic.label && !u.itemId);
  assert.equal(news.topicHref, "topics/emergency-package/index.html");
  const res = topicSyncMod.computeCollectionCounts(items, collections, "course-emergency-package");
  assert.ok(res.counts.total >= 10);
  assert.ok(res.counts.guide >= 1);
  assert.ok(res.counts.research >= 1);
  assert.ok(res.counts.tool >= 1);
  assert.ok(res.counts.training >= 1);

  const countEl = { dataset: { topicCount: "total", topicFmt: "全{n}点" }, textContent: "" };
  const listEl = {
    dataset: { topicList: "research", topicListStyle: "hub-index" },
    innerHTML: "",
    querySelectorAll: () => [],
  };
  const fakeDoc = {
    body: { dataset: { topicTheme: "emergency-package", topicCollection: "course-emergency-package", topicRoot: "../../" } },
    querySelectorAll(selector) {
      if (selector === "[data-topic-count]") return [countEl];
      if (selector === "[data-topic-list]") return [listEl];
      return [];
    },
  };
  const ok = await topicSyncMod.syncTopicPage(fakeDoc, async () => ({
    ok: true,
    status: 200,
    json: async () => prodRaw,
  }));
  assert.equal(ok, true);
  assert.equal(countEl.textContent, `全${res.counts.total}点`);
  assert.ok(listEl.innerHTML.includes("研究レポート"));
});

test("実務に使うから対策計画の様式を検索し、各参照資料の詳細から戻れる", () => {
  const { items } = catalogMod.normalizeCatalog(prodRaw);
  const guide = items.find((item) => item.id === "guide-19-security-action-plan");
  for (const query of ["予算要求 様式", "台帳 CSV", "仕様書 契約", "ベンダー 幹部"]) {
    const state = { ...stateMod.createInitialState(), purpose: "practice", query };
    assert.ok(stateMod.filterAndSortItems(items, state).includes(guide), query);
  }
  const forms = guide.secondaryActions.filter((a) => a.url.startsWith("templates/action-plan/"));
  assert.equal(forms.length, 3);
  for (const form of forms) assert.equal(form.download, path.basename(form.url));

  const source = guide.primaryAction.url;
  const html = fs.readFileSync(path.join(DOCS_DIR, source), "utf8");
  const linked = new Set([...html.matchAll(/href="([^"]+\.html)"/g)]
    .map(([, href]) => path.posix.join(path.posix.dirname(source), href)));
  assert.ok(linked.size >= 20);
  for (const url of linked) {
    const item = items.find((i) => i.primaryAction.url === url);
    assert.ok(item?.secondaryActions.some((a) => a.url === source), url);
  }
});
