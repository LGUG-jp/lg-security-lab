/**
 * Portal filter/routing state, URL hash sync, and search/sort logic.
 */

export const LEGACY_HOME_ANCHORS = {
  "#categories": "purpose-heading",
  "#topics": "theme-heading",
  "#updates": "updates-section",
  "#howto": "howto-section",
  "#roadmap": "roadmap-section",
  "#contribute": "contribute-section",
};

export const LEGACY_ITEM_ANCHORS = {
  "#training-ai-vuln": { type: "training", itemId: "training-ai-vuln-2026" },
  "#guide-01": { type: "guide", itemId: "guide-01-ai-vuln-hearing" },
  "#guide-02": { type: "guide", itemId: "guide-02-ai-vuln-practical" },
  "#guide-03": { type: "guide", itemId: "guide-03-ai-vuln-low-cost" },
  "#guide-04": { type: "guide", itemId: "guide-04-ai-vuln-mic-13" },
  "#guide-05": { type: "guide", itemId: "guide-05-ai-vuln-ciso" },
  "#guide-06": { type: "research", itemId: "research-06-global-threats" },
  "#guide-07": { type: "guide", itemId: "guide-07-architecture" },
  "#guide-08": { type: "guide", itemId: "guide-08-governance" },
};

export function createInitialState() {
  return {
    page: "home",
    query: "",
    purpose: "all",
    type: "all",
    audience: "all",
    theme: "all",
    format: "all",
    year: "all",
    sort: "newest",
    layout: "list",
    showAllUpdates: false,
  };
}

export function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function normalizeSearch(value) {
  return String(value)
    .normalize("NFKC")
    .toLocaleLowerCase("ja")
    .replace(/情シス/g, "情報システム")
    .replace(/令和\s*8\s*年度/g, "令和8年度");
}

export function buildHash(state) {
  if (state.page === "home") return "#home";
  const params = new URLSearchParams();
  if (state.query) params.set("q", state.query);
  if (state.purpose !== "all") params.set("purpose", state.purpose);
  if (state.type !== "all") params.set("type", state.type);
  if (state.audience !== "all") params.set("audience", state.audience);
  if (state.theme !== "all") params.set("theme", state.theme);
  if (state.format !== "all") params.set("format", state.format);
  if (state.year !== "all") params.set("year", state.year);
  if (state.sort !== "newest") params.set("sort", state.sort);
  if (state.layout !== "list") params.set("view", state.layout);
  const qs = params.toString();
  return qs ? `#catalog?${qs}` : "#catalog";
}

export function applyHashToState(hash, state) {
  const rawHash = hash || "";
  if (rawHash === "#main") {
    return { scrollToId: "main", openItemId: null, preserveState: true, focusTargetId: "main" };
  }
  Object.assign(state, {
    page: "home",
    query: "",
    purpose: "all",
    type: "all",
    audience: "all",
    theme: "all",
    format: "all",
    year: "all",
    sort: "newest",
    layout: "list",
  });

  if (rawHash === "#training") {
    state.page = "catalog";
    state.purpose = "learn";
    state.type = "training";
    return { scrollToId: null, openItemId: null };
  }
  if (rawHash === "#guides") {
    state.page = "catalog";
    state.purpose = "research";
    state.type = "guide";
    return { scrollToId: null, openItemId: null };
  }
  if (LEGACY_ITEM_ANCHORS[rawHash]) {
    const target = LEGACY_ITEM_ANCHORS[rawHash];
    state.page = "catalog";
    state.type = target.type;
    return { scrollToId: null, openItemId: target.itemId };
  }
  if (LEGACY_HOME_ANCHORS[rawHash]) {
    return { scrollToId: LEGACY_HOME_ANCHORS[rawHash], openItemId: null };
  }
  if (!rawHash.startsWith("#catalog")) {
    return { scrollToId: null, openItemId: null };
  }
  state.page = "catalog";
  const idx = rawHash.indexOf("?");
  if (idx === -1) return { scrollToId: null, openItemId: null };
  const params = new URLSearchParams(rawHash.slice(idx + 1));
  state.query = params.get("q") || "";
  state.purpose = params.get("purpose") || "all";
  state.type = params.get("type") || "all";
  state.audience = params.get("audience") || "all";
  state.theme = params.get("theme") || "all";
  state.format = params.get("format") || "all";
  state.year = params.get("year") || "all";
  state.sort = params.get("sort") || "newest";
  state.layout = params.get("view") === "card" ? "card" : "list";
  return { scrollToId: null, openItemId: null };
}

export function filterAndSortItems(items, state) {
  const q = normalizeSearch(state.query).trim().split(/\s+/).filter(Boolean);
  const filtered = items.filter((item) => {
    if (state.purpose !== "all" && item.purpose !== state.purpose) return false;
    if (state.type !== "all" && item.type !== state.type) return false;
    if (state.audience !== "all" && !item.audiences.includes(state.audience)) return false;
    if (state.theme !== "all" && !item.themes.includes(state.theme)) return false;
    if (state.format !== "all" && !item.formats.includes(state.format)) return false;
    if (state.year !== "all" && item.year !== state.year) return false;
    if (q.length) {
      const hay = normalizeSearch([
        item.title,
        item.description,
        item.shortNote,
        item.typeLabel,
        item.version,
        item.themes.join(" "),
        item.audiences.join(" "),
        (item.keywords || []).join(" "),
      ].join(" "));
      if (!q.every((term) => hay.includes(term))) return false;
    }
    return true;
  });

  filtered.sort((a, b) => {
    if (state.sort === "title") {
      return a.title.localeCompare(b.title, "ja");
    }
    if (b.updatedAt !== a.updatedAt) {
      return b.updatedAt.localeCompare(a.updatedAt);
    }
    return a.title.localeCompare(b.title, "ja");
  });

  return filtered;
}
