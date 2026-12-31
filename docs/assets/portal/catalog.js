/**
 * Portal catalog loader, validator, and normalizer.
 * Single source of truth: docs/data/catalog.json
 */

export const DEFAULT_CATALOG_URL = "data/catalog.json";

function mapFormats(formats) {
  const out = [];
  if ((formats || []).includes("html-view")) out.push("html");
  if ((formats || []).includes("html-edit")) out.push("editable");
  if ((formats || []).includes("markdown")) out.push("markdown");
  return out;
}

/**
 * Validates required structure of catalog.json payload before rendering.
 * Throws descriptive Error on malformed or incomplete payloads.
 */
export function validateCatalogPayload(raw) {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    throw new Error("カタログJSONのルートがオブジェクトではありません");
  }
  if (!raw.taxonomies || typeof raw.taxonomies !== "object") {
    throw new Error("必須フィールド taxonomies が欠落しています");
  }
  if (!Array.isArray(raw.items)) {
    throw new Error("必須フィールド items が配列ではありません");
  }
  for (let i = 0; i < raw.items.length; i += 1) {
    const item = raw.items[i];
    if (!item || typeof item !== "object") {
      throw new Error(`items[${i}] がオブジェクトではありません`);
    }
    if (typeof item.id !== "string" || !item.id.trim()) {
      throw new Error(`items[${i}].id が欠落しています`);
    }
    if (typeof item.title !== "string" || !item.title.trim()) {
      throw new Error(`items[${i}].title が欠落しています`);
    }
    if (!item.primary_action || typeof item.primary_action.href !== "string") {
      throw new Error(`items[${i}].primary_action.href が欠落しています`);
    }
  }
  return raw;
}

function formatFiscalYearLabel(year, fiscalYear) {
  const num = Number(year);
  if (Number.isInteger(num) && num >= 2019) {
    return `令和${num - 2018}年度（${year}）`;
  }
  if (fiscalYear && /^R(\d+)$/i.test(fiscalYear.trim())) {
    const rNum = Number(fiscalYear.trim().slice(1));
    return year ? `令和${rNum}年度（${year}）` : `令和${rNum}年度`;
  }
  if (fiscalYear && year && !fiscalYear.includes(year)) {
    return `${fiscalYear}（${year}）`;
  }
  return String(fiscalYear || year || "");
}

/**
 * Normalizes validated catalog.json into view-ready structures.
 */
export function normalizeCatalog(raw) {
  validateCatalogPayload(raw);
  const tax = raw.taxonomies || {};
  const typeLabelMap = Object.fromEntries((tax.types || []).map((t) => [t.id, t.label]));
  const purposeLabelMap = Object.fromEntries((tax.purposes || []).map((p) => [p.id, p.label]));
  const themeLabelMap = Object.fromEntries((tax.themes || []).map((t) => [t.id, t.label]));
  const audienceLabelMap = Object.fromEntries((tax.audiences || []).map((a) => [a.id, a.label]));

  const yearLabelMap = {};
  const items = raw.items
    .filter((item) => item.published)
    .map((item) => {
      const year = item.year || String(item.updated_at || "").slice(0, 4);
      const fiscalYear = item.fiscal_year || "";
      if (year && !yearLabelMap[year]) {
        yearLabelMap[year] = formatFiscalYearLabel(year, fiscalYear);
      }
      return {
        id: item.id,
        purpose: item.purpose,
        type: item.type,
        typeLabel: typeLabelMap[item.type] || item.type,
        title: item.title,
        shortNote: item.short_note || themeLabelMap[item.theme] || "",
        description: item.summary || "",
        version: item.version || "",
        updatedAt: item.updated_at || "",
        referenceDate: item.meta && item.meta.notes
          ? `${item.reference_date || item.updated_at || ""}（${item.meta.notes}）`
          : (item.reference_date || item.updated_at || ""),
        year,
        fiscalYear,
        themeId: item.theme,
        themes: [themeLabelMap[item.theme] || item.theme],
        audiences: (item.audiences || []).map((id) => audienceLabelMap[id] || id),
        formats: mapFormats(item.formats),
        formatLabel: item.format_label || "",
        shortcuts: item.shortcuts || "",
        keywords: item.keywords || [],
        featured: Boolean(item.featured),
        cover: item.cover || null,
        primaryAction: {
          label: item.primary_action.label || "開く",
          url: item.primary_action.href,
        },
        secondaryActions: (item.secondary_actions || []).map((a) => ({
          label: a.label,
          sub: a.sub || "",
          url: a.href,
          download: a.download || "",
        })),
      };
    });

  // 横断特集には専属の資料がないため、絞り込み先ではなく特集ページへ案内する。
  const topicLinks = new Map((tax.themes || [])
    .filter((t) => !items.some((i) => i.themeId === t.id)
      && /^topics\/[a-z0-9-]+\/index\.html$/.test(t.topic_href))
    .map((t) => [t.id, t.topic_href]));
  const updates = (raw.changelog || []).map((u) => ({
    date: u.date,
    title: u.title || u.summary,
    note: u.title ? u.summary : u.label,
    itemId: u.item_id || null,
    topicHref: !u.item_id ? topicLinks.get(u.theme) : undefined,
    theme: u.theme ? (themeLabelMap[u.theme] || u.theme) : null,
  }));

  const collections = Array.isArray(raw.collections) ? raw.collections : [];

  return {
    items,
    updates,
    collections,
    taxonomies: tax,
    maps: { typeLabelMap, purposeLabelMap, themeLabelMap, audienceLabelMap, yearLabelMap },
  };
}

/**
 * Fetches and normalizes catalog.json using the provided fetch implementation.
 */
export async function fetchCatalog(url = DEFAULT_CATALOG_URL, fetchImpl = fetch) {
  const res = await fetchImpl(url, { cache: "no-cache" });
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  let raw;
  try {
    raw = await res.json();
  } catch (_) {
    throw new Error("JSONの解析に失敗しました");
  }
  return normalizeCatalog(raw);
}
