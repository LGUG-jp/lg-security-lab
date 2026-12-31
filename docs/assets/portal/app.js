/**
 * Portal main application entry point (ES Module).
 * Binds UI event listeners strictly once (idempotent on retry) and loads
 * docs/data/catalog.json dynamically with graceful file:// and HTTP error handling.
 */

import { DEFAULT_CATALOG_URL, fetchCatalog } from "./catalog.js";
import { createHeroArt } from "./hero-art.js";
import {
  populateFilterOptions,
  renderCatalog,
  renderDetailModal,
  renderDynamicCounts,
  renderHomeFeatured,
  renderUpdates,
  updateNavHighlight,
} from "./render.js";
import { applyHashToState, buildHash, createInitialState } from "./state.js";

const state = createInitialState();
let catalogItems = [];
let updates = [];
let catalogMaps = {};
let eventsBound = false;
let initialized = false;
let toastTimer = null;
let lastDialogTrigger = null;

const el = {
  viewHome: document.getElementById("view-home"),
  viewCatalog: document.getElementById("view-catalog"),
  fileNotice: document.getElementById("portal-file-protocol-notice"),
  loadError: document.getElementById("portal-load-error"),
  loadErrorMsg: document.getElementById("portal-load-error-message"),
  retryLoadBtn: document.getElementById("portal-retry-load-btn"),
  catalogHeading: document.getElementById("catalog-heading"),
  homeFeaturedGrid: document.getElementById("home-featured-grid"),
  updatesTimeline: document.getElementById("updates-timeline"),
  toggleUpdatesBtn: document.getElementById("toggle-updates-btn"),
  heroSearchForm: document.getElementById("hero-search-form"),
  heroSearchInput: document.getElementById("hero-search-input"),
  catalogSearchInput: document.getElementById("catalog-search-input"),
  filterType: document.getElementById("filter-type"),
  filterAudience: document.getElementById("filter-audience"),
  filterTheme: document.getElementById("filter-theme"),
  filterFormat: document.getElementById("filter-format"),
  filterYear: document.getElementById("filter-year"),
  sortSelect: document.getElementById("sort-select"),
  viewListBtn: document.getElementById("view-list-btn"),
  viewCardBtn: document.getElementById("view-card-btn"),
  resultCount: document.getElementById("result-count"),
  activeChips: document.getElementById("active-chips"),
  catalogResults: document.getElementById("catalog-results"),
  dialog: document.getElementById("detail-dialog"),
  dialogTags: document.getElementById("dialog-tags"),
  dialogTitle: document.getElementById("dialog-title"),
  dialogBody: document.getElementById("dialog-body"),
  toast: document.getElementById("toast"),
};

const heroArt = createHeroArt(
  document.getElementById("network-art"),
  () => Boolean(el.viewHome && !el.viewHome.hidden),
);

function showToast(message) {
  el.toast.textContent = message;
  el.toast.classList.add("is-visible");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    el.toast.classList.remove("is-visible");
  }, 2400);
}

function closeMobileDrawer() {
  if (window.LGPortalHeader && typeof window.LGPortalHeader.close === "function") {
    window.LGPortalHeader.close();
  }
}

function syncUrlHash(push = false) {
  try {
    const nextHash = buildHash(state);
    if (nextHash === "#home") {
      history[push && location.hash !== "#home" ? "pushState" : "replaceState"]({}, "", "#home");
      return;
    }
    history[push && location.hash !== nextHash ? "pushState" : "replaceState"]({}, "", nextHash);
  } catch (_) {
    // Ignore restricted history API contexts
  }
}

function openDetailModal(itemId, triggerEl) {
  const item = catalogItems.find((c) => c.id === itemId);
  if (!item) return;
  lastDialogTrigger = triggerEl || document.activeElement;
  renderDetailModal(el, item);
  if (typeof el.dialog.showModal === "function") {
    el.dialog.showModal();
  } else {
    el.dialog.setAttribute("open", "");
  }
}

function restoreDialogFocus() {
  if (lastDialogTrigger && typeof lastDialogTrigger.focus === "function" && document.contains(lastDialogTrigger)) {
    lastDialogTrigger.focus();
  }
  lastDialogTrigger = null;
}

function closeDetailModal() {
  if (typeof el.dialog.close === "function" && el.dialog.open) {
    el.dialog.close();
  } else {
    el.dialog.removeAttribute("open");
    restoreDialogFocus();
  }
}

function applyHashSideEffects(route) {
  if (!route) return;
  if (route.scrollToId) {
    const target = document.getElementById(route.scrollToId);
    if (target) {
      const fold = target.tagName === "DETAILS" ? target : target.querySelector("details");
      if (fold) fold.open = true;
      target.scrollIntoView({ behavior: "auto" });
      if (route.focusTargetId === route.scrollToId && typeof target.focus === "function") {
        target.focus({ preventScroll: true });
      }
    }
  }
  if (route.openItemId) {
    openDetailModal(route.openItemId);
  }
}

function render(push = false, restore = false) {
  if (!initialized) return;
  el.viewHome.hidden = state.page !== "home";
  el.viewCatalog.hidden = state.page !== "catalog";
  updateNavHighlight(state);
  if (state.page === "catalog") {
    renderCatalog(el, catalogItems, state, catalogMaps, clearFilters);
  }
  heroArt.sync();
  if (!restore) syncUrlHash(push);
}

function goToCatalog(overrides, options = {}) {
  if (!initialized) return;
  state.page = "catalog";
  state.query = overrides.query !== undefined ? overrides.query : "";
  state.purpose = overrides.purpose !== undefined ? overrides.purpose : "all";
  state.type = overrides.type !== undefined ? overrides.type : "all";
  state.audience = overrides.audience !== undefined ? overrides.audience : "all";
  state.theme = overrides.theme !== undefined ? overrides.theme : "all";
  state.format = overrides.format !== undefined ? overrides.format : "all";
  state.year = overrides.year !== undefined ? overrides.year : "all";
  closeMobileDrawer();
  render(true);
  window.scrollTo({ top: 0, behavior: "auto" });
  if (options.focusSearch) {
    el.catalogSearchInput.focus({ preventScroll: true });
  } else {
    el.catalogHeading.focus({ preventScroll: true });
  }
}

function goToHome(scrollTargetId) {
  if (!initialized) return;
  state.page = "home";
  closeMobileDrawer();
  render(true);
  if (scrollTargetId) {
    requestAnimationFrame(() => {
      const node = document.getElementById(scrollTargetId);
      if (node) {
        const details = node.querySelector("details");
        if (details) details.open = true;
        node.scrollIntoView({ behavior: "auto" });
      }
    });
  } else {
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
}

function clearFilters() {
  state.query = "";
  state.purpose = "all";
  state.type = "all";
  state.audience = "all";
  state.theme = "all";
  state.format = "all";
  state.year = "all";
  render();
}

function fallbackCopy(text) {
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.style.position = "fixed";
  ta.style.opacity = "0";
  document.body.appendChild(ta);
  ta.select();
  try {
    if (!document.execCommand("copy")) throw new Error("copy failed");
    showToast("現在の絞り込みURLをコピーしました");
  } catch (_) {
    showToast("URLのコピーに失敗しました");
  }
  document.body.removeChild(ta);
}

function syncFromLocation() {
  if (!initialized) return;
  const route = applyHashToState(window.location.hash, state);
  if (route && route.preserveState) {
    applyHashSideEffects(route);
    return;
  }
  render(false, true);
  if (route && route.scrollToId) {
    applyHashSideEffects(route);
  } else {
    window.scrollTo({ top: 0, behavior: "auto" });
    applyHashSideEffects(route);
  }
}

function bindEventsOnce() {
  if (eventsBound) return;
  eventsBound = true;

  document.querySelector('a.skip-link[href="#main"]')?.addEventListener("click", (e) => {
    const main = document.getElementById("main");
    if (!main) return;
    e.preventDefault();
    main.scrollIntoView({ behavior: "auto" });
    main.focus({ preventScroll: true });
  });

  document.getElementById("brand-home-btn")?.addEventListener("click", () => goToHome());
  document.getElementById("crumb-home-btn")?.addEventListener("click", () => goToHome());
  document.getElementById("go-all-from-purpose")?.addEventListener("click", () => goToCatalog({}));
  document.getElementById("go-all-from-new")?.addEventListener("click", () => goToCatalog({ purpose: "learn", type: "training" }));

  const newcomerBtn = document.getElementById("audience-newcomer-btn");
  if (newcomerBtn) {
    newcomerBtn.addEventListener("click", () => {
      goToHome("roadmap-section");
      showToast("新人向け教材（#39・#40）は開発ロードマップで整備中です");
    });
  }

  document.querySelectorAll("[data-nav]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const nav = btn.getAttribute("data-nav");
      if (nav === "home") goToHome();
      else if (nav === "learn") goToCatalog({ purpose: "learn" });
      else if (nav === "reference") goToCatalog({ purpose: "research" });
      else if (nav === "practice") goToCatalog({ purpose: "practice" });
      else if (nav === "research") goToCatalog({ purpose: "trends" });
      else if (nav === "catalog") goToCatalog({});
    });
  });

  document.querySelectorAll("[data-jump-type]").forEach((btn) => {
    btn.addEventListener("click", () => {
      goToCatalog({ type: btn.getAttribute("data-jump-type") });
    });
  });

  document.querySelectorAll("[data-jump-purpose]").forEach((btn) => {
    btn.addEventListener("click", () => {
      goToCatalog({ purpose: btn.getAttribute("data-jump-purpose") });
    });
  });

  document.querySelectorAll("[data-jump-audience]").forEach((btn) => {
    btn.addEventListener("click", () => {
      goToCatalog({ audience: btn.getAttribute("data-jump-audience") });
    });
  });

  document.querySelectorAll("[data-jump-theme]").forEach((btn) => {
    btn.addEventListener("click", () => {
      goToCatalog({ theme: btn.getAttribute("data-jump-theme") });
    });
  });

  document.querySelectorAll("[data-quick-query]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const q = btn.getAttribute("data-quick-query");
      el.heroSearchInput.value = q;
      if (q === "自治体ネットワーク" || q === "AI脆弱性診断") goToCatalog({ theme: q });
      else if (q === "法制度") goToCatalog({ theme: "法制度・ガバナンス" });
      else goToCatalog({ query: q }, { focusSearch: true });
    });
  });

  el.heroSearchForm.addEventListener("submit", (e) => {
    e.preventDefault();
    goToCatalog({ query: el.heroSearchInput.value.trim() }, { focusSearch: true });
  });

  el.catalogSearchInput.addEventListener("input", (e) => {
    state.query = e.target.value;
    renderCatalog(el, catalogItems, state, catalogMaps, clearFilters);
    syncUrlHash();
  });

  document.querySelectorAll(".type-tab[data-purpose]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.purpose = btn.getAttribute("data-purpose");
      state.type = "all";
      render();
    });
  });

  el.filterType?.addEventListener("change", (e) => {
    state.type = e.target.value;
    render();
  });
  el.filterAudience.addEventListener("change", (e) => {
    state.audience = e.target.value;
    render();
  });
  el.filterTheme.addEventListener("change", (e) => {
    state.theme = e.target.value;
    render();
  });
  el.filterFormat.addEventListener("change", (e) => {
    state.format = e.target.value;
    render();
  });
  el.filterYear.addEventListener("change", (e) => {
    state.year = e.target.value;
    render();
  });
  el.sortSelect.addEventListener("change", (e) => {
    state.sort = e.target.value;
    render();
  });

  el.viewListBtn.addEventListener("click", () => {
    state.layout = "list";
    render();
  });
  el.viewCardBtn.addEventListener("click", () => {
    state.layout = "card";
    render();
  });

  document.getElementById("clear-filters-btn").addEventListener("click", clearFilters);

  document.getElementById("copy-url-btn").addEventListener("click", () => {
    syncUrlHash();
    const url = window.location.href;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(url).then(() => {
        showToast("現在の絞り込みURLをコピーしました");
      }).catch(() => {
        fallbackCopy(url);
      });
    } else {
      fallbackCopy(url);
    }
  });

  el.activeChips.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-remove-filter]");
    if (!btn) return;
    const key = btn.getAttribute("data-remove-filter");
    state[key] = key === "query" ? "" : "all";
    render();
  });

  document.addEventListener("click", (e) => {
    const detailBtn = e.target.closest("[data-open-detail]");
    if (detailBtn) {
      openDetailModal(detailBtn.getAttribute("data-open-detail"), detailBtn);
      return;
    }
    const updateBtn = e.target.closest("[data-update-idx]");
    if (updateBtn) {
      const item = updates[Number(updateBtn.getAttribute("data-update-idx"))];
      if (!item) return;
      if (item.itemId) openDetailModal(item.itemId, updateBtn);
      else if (item.theme) goToCatalog({ theme: item.theme });
    }
  });

  el.toggleUpdatesBtn.addEventListener("click", () => {
    state.showAllUpdates = !state.showAllUpdates;
    renderUpdates(el, updates, state.showAllUpdates);
  });

  document.getElementById("dialog-close-btn").addEventListener("click", closeDetailModal);
  el.dialog.addEventListener("close", restoreDialogFocus);
  el.dialog.addEventListener("click", (e) => {
    if (e.target === el.dialog) closeDetailModal();
  });

  window.addEventListener("popstate", syncFromLocation);
  window.addEventListener("hashchange", syncFromLocation);
}

function showLoadFallback(err) {
  initialized = false;
  if (el.viewHome) el.viewHome.hidden = true;
  if (el.viewCatalog) el.viewCatalog.hidden = true;
  if (window.location.protocol === "file:") {
    if (el.fileNotice) el.fileNotice.hidden = false;
    if (el.loadError) el.loadError.hidden = true;
    return;
  }
  if (el.fileNotice) el.fileNotice.hidden = true;
  if (el.loadError) el.loadError.hidden = false;
  if (el.loadErrorMsg) {
    el.loadErrorMsg.textContent = err && err.message
      ? `カタログデータ（${DEFAULT_CATALOG_URL}）の読み込みに失敗しました: ${err.message}`
      : `カタログデータ（${DEFAULT_CATALOG_URL}）の読み込みに失敗しました。`;
  }
}

export async function loadAndBoot(fetchImpl = window.fetch.bind(window)) {
  bindEventsOnce();
  try {
    const loaded = await fetchCatalog(DEFAULT_CATALOG_URL, fetchImpl);
    catalogItems = loaded.items;
    updates = loaded.updates;
    catalogMaps = loaded.maps;
    initialized = true;

    if (el.fileNotice) el.fileNotice.hidden = true;
    if (el.loadError) el.loadError.hidden = true;

    populateFilterOptions(el, catalogItems, loaded.taxonomies, catalogMaps.yearLabelMap);
    renderDynamicCounts(catalogItems, updates, loaded.collections);
    renderHomeFeatured(el, catalogItems);
    renderUpdates(el, updates, state.showAllUpdates);

    const initialRoute = applyHashToState(window.location.hash, state);
    render(false, Boolean(initialRoute && (initialRoute.scrollToId || initialRoute.openItemId)));
    applyHashSideEffects(initialRoute);
    return true;
  } catch (err) {
    showLoadFallback(err);
    return false;
  }
}

if (el.retryLoadBtn) {
  el.retryLoadBtn.addEventListener("click", () => {
    loadAndBoot();
  });
}

// Expose test hook for E2E recovery verification
window.__LGPortal = { loadAndBoot, isInitialized: () => initialized };

loadAndBoot();
