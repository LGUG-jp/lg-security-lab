import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DOCS_DIR = path.resolve(__dirname, "../../docs");
const PORTAL_JS_DIR = path.join(DOCS_DIR, "assets/portal");
const CATALOG_PATH = path.join(DOCS_DIR, "data/catalog.json");

async function importEsmFile(filename) {
  const code = fs.readFileSync(path.join(PORTAL_JS_DIR, filename), "utf8");
  const url = `data:text/javascript;base64,${Buffer.from(code, "utf8").toString("base64")}`;
  return import(url);
}

const catalogMod = await importEsmFile("catalog.js");
const stateMod = await importEsmFile("state.js");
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
