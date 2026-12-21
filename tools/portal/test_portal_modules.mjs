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
const { mod: topicSyncMod } = await importEsmFile("topic-sync.js", {
  "./catalog.js": catalogUrl,
  "./state.js": stateUrl,
});
const prodRaw = JSON.parse(fs.readFileSync(CATALOG_PATH, "utf8"));

test("fetchCatalog loads and normalizes production docs/data/catalog.json", async () => {
  const fakeFetch = async () => ({
    ok: true,
    status: 200,
    json: async () => prodRaw,
  });
  const loaded = await catalogMod.fetchCatalog("data/catalog.json", fakeFetch);
  assert.equal(loaded.items.length, 15);
  assert.ok(loaded.updates.length >= 15);
  const learnItems = loaded.items.filter((i) => i.purpose === "learn");
  assert.equal(learnItems.length, 4);
  assert.ok(learnItems.some((i) => i.type === "quiz"));
  assert.equal(learnItems.filter((i) => i.type === "training").length, 3);
});

test("fetchCatalog rejects HTTP 404 cleanly and succeeds on retry (P2-2)", async () => {
  let attempt = 0;
  const flakyFetch = async () => {
    attempt += 1;
    if (attempt === 1) return { ok: false, status: 404, json: async () => ({}) };
    return { ok: true, status: 200, json: async () => prodRaw };
  };
  await assert.rejects(() => catalogMod.fetchCatalog("data/catalog.json", flakyFetch), /HTTP 404/);
  const recovered = await catalogMod.fetchCatalog("data/catalog.json", flakyFetch);
  assert.equal(recovered.items.length, 15);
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
    return { ok: true, status: 200, json: async () => prodRaw };
  };
  await assert.rejects(() => catalogMod.fetchCatalog("data/catalog.json", flakyFetch), /JSONの解析に失敗/);
  const recovered = await catalogMod.fetchCatalog("data/catalog.json", flakyFetch);
  assert.equal(recovered.items.length, 15);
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

test("state hash routing & filtering support purpose=learn, type=training/quiz, and legacy anchors", () => {
  const { items } = catalogMod.normalizeCatalog(prodRaw);
  const st = stateMod.createInitialState();

  stateMod.applyHashToState("#catalog?purpose=learn", st);
  assert.equal(st.page, "catalog");
  assert.equal(st.purpose, "learn");
  assert.equal(st.type, "all");
  assert.equal(stateMod.filterAndSortItems(items, st).length, 4);
  assert.equal(stateMod.buildHash(st), "#catalog?purpose=learn");

  stateMod.applyHashToState("#catalog?purpose=learn&type=training", st);
  assert.equal(stateMod.filterAndSortItems(items, st).length, 3);

  stateMod.applyHashToState("#catalog?purpose=learn&type=quiz", st);
  assert.equal(stateMod.filterAndSortItems(items, st).length, 1);

  stateMod.applyHashToState("#training", st);
  assert.equal(st.purpose, "learn");
  assert.equal(st.type, "training");
  assert.equal(stateMod.filterAndSortItems(items, st).length, 3);
});

test("catalog normalization generates dynamic yearLabelMap without hardcoding fiscal year", () => {
  const sample = structuredClone(prodRaw);
  sample.items.push({
    ...structuredClone(prodRaw.items[0]),
    id: "future-2027-item",
    year: "2027",
    fiscal_year: "令和9年度",
    updated_at: "2027-04-01",
  });
  const normalized = catalogMod.normalizeCatalog(sample);
  assert.equal(normalized.maps.yearLabelMap["2026"], "令和8年度（2026）");
  assert.equal(normalized.maps.yearLabelMap["2027"], "令和9年度（2027）");
});

test("topic-sync computes accurate per-theme counts and renders links from catalog.json", () => {
  const { items } = catalogMod.normalizeCatalog(prodRaw);
  const ai = topicSyncMod.computeTopicCounts(items, "ai-vulnerability");
  assert.equal(ai.counts.total, 9);
  assert.equal(ai.counts.guide, 5);
  assert.equal(ai.counts.tool, 3);
  assert.equal(ai.counts.training, 1);

  const gov = topicSyncMod.computeTopicCounts(items, "governance");
  assert.equal(gov.counts.total, 3);
  assert.equal(gov.counts.guide, 1);
  assert.equal(gov.counts.training, 2);

  const rowHtml = topicSyncMod.renderHubIndexRow(ai.items[0], "../../");
  assert.ok(rowHtml.includes('class="index-row"'));
  assert.ok(rowHtml.includes('href="../../'));

  const cardHtml = topicSyncMod.renderTopicCard(gov.items[0], "../../");
  assert.ok(cardHtml.includes('class="card resource-card"'));
  assert.ok(cardHtml.includes('href="../../'));
});
