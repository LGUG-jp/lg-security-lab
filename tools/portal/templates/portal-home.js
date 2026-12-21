(function () {
  const CATALOG_URL = "data/catalog.json";
  const viewHomeNode = document.getElementById("view-home");
  const viewCatalogNode = document.getElementById("view-catalog");
  const fileNoticeNode = document.getElementById("portal-file-protocol-notice");
  const loadErrorNode = document.getElementById("portal-load-error");
  const loadErrorMsgNode = document.getElementById("portal-load-error-message");
  const retryLoadBtn = document.getElementById("portal-retry-load-btn");

  function showLoadFallback(err) {
    if (viewHomeNode) viewHomeNode.hidden = true;
    if (viewCatalogNode) viewCatalogNode.hidden = true;
    if (window.location.protocol === "file:") {
      if (fileNoticeNode) fileNoticeNode.hidden = false;
      if (loadErrorNode) loadErrorNode.hidden = true;
      return;
    }
    if (fileNoticeNode) fileNoticeNode.hidden = true;
    if (loadErrorNode) loadErrorNode.hidden = false;
    if (loadErrorMsgNode) {
      loadErrorMsgNode.textContent = err && err.message
        ? `カタログデータ（${CATALOG_URL}）の読み込みに失敗しました: ${err.message}`
        : `カタログデータ（${CATALOG_URL}）の読み込みに失敗しました。`;
    }
  }

  async function loadAndBoot() {
    try {
      const res = await fetch(CATALOG_URL, { cache: "no-cache" });
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      const rawCatalog = await res.json();
      if (fileNoticeNode) fileNoticeNode.hidden = true;
      if (loadErrorNode) loadErrorNode.hidden = true;
      boot(rawCatalog);
    } catch (err) {
      showLoadFallback(err);
    }
  }

  if (retryLoadBtn) {
    retryLoadBtn.addEventListener("click", () => {
      loadAndBoot();
    });
  }

  loadAndBoot();

  function boot(RAW_CATALOG) {
  const TAX = RAW_CATALOG.taxonomies || {};
  const typeLabelMap = Object.fromEntries((TAX.types || []).map((t) => [t.id, t.label]));
  const purposeLabelMap = Object.fromEntries((TAX.purposes || []).map((p) => [p.id, p.label]));
  const themeLabelMap = Object.fromEntries((TAX.themes || []).map((t) => [t.id, t.label]));
  const audienceLabelMap = Object.fromEntries((TAX.audiences || []).map((a) => [a.id, a.label]));

  function mapFormats(formats) {
    const out = [];
    if ((formats || []).includes("html-view")) out.push("html");
    if ((formats || []).includes("html-edit")) out.push("editable");
    if ((formats || []).includes("markdown")) out.push("markdown");
    return out;
  }

  const CATALOG = (RAW_CATALOG.items || [])
    .filter((item) => item.published)
    .map((item) => ({
      id: item.id,
      purpose: item.purpose,
      type: item.type,
      typeLabel: typeLabelMap[item.type] || item.type,
      title: item.title,
      shortNote: item.short_note || themeLabelMap[item.theme] || "",
      description: item.summary,
      version: item.version,
      updatedAt: item.updated_at,
      referenceDate: item.meta && item.meta.notes
        ? `${item.reference_date || item.updated_at}（${item.meta.notes}）`
        : (item.reference_date || item.updated_at),
      year: item.year || String(item.updated_at || "").slice(0, 4),
      themes: [themeLabelMap[item.theme] || item.theme],
      audiences: (item.audiences || []).map((id) => audienceLabelMap[id] || id),
      formats: mapFormats(item.formats),
      formatLabel: item.format_label || "",
      shortcuts: item.shortcuts || "",
      keywords: item.keywords || [],
      featured: Boolean(item.featured),
      cover: item.cover || null,
      primaryAction: {
        label: item.primary_action.label,
        url: item.primary_action.href
      },
      secondaryActions: (item.secondary_actions || []).map((a) => ({
        label: a.label,
        sub: a.sub || "",
        url: a.href,
        download: a.download || ""
      }))
    }));

  const UPDATES = (RAW_CATALOG.changelog || []).map((u) => ({
    date: u.date,
    title: u.title || u.summary,
    note: u.title ? u.summary : u.label,
    itemId: u.item_id || null,
    theme: u.theme ? (themeLabelMap[u.theme] || u.theme) : null
  }));

  const state = {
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
    showAllUpdates: false
  };

  const el = {
    viewHome: document.getElementById("view-home"),
    viewCatalog: document.getElementById("view-catalog"),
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
    toast: document.getElementById("toast")
  };

  let toastTimer = null;
  let lastDialogTrigger = null;

  function showToast(message) {
    el.toast.textContent = message;
    el.toast.classList.add("is-visible");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      el.toast.classList.remove("is-visible");
    }, 2400);
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function tagClassForType(type) {
    if (type === "training") return "tag tag-training";
    if (type === "research") return "tag tag-research";
    if (type === "tool") return "tag tag-tool";
    if (type === "quiz") return "tag tag-quiz";
    return "tag tag-guide";
  }

  function syncUrlHash(push = false) {
    try {
      if (state.page === "home") {
        history[push && location.hash !== "#home" ? "pushState" : "replaceState"]({}, "", "#home");
        return;
      }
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
      const target = qs ? "#catalog?" + qs : "#catalog";
      history[push && location.hash !== target ? "pushState" : "replaceState"]({}, "", target);
    } catch (_) {
      // Ignore restricted history API contexts
    }
  }

  const LEGACY_HOME_ANCHORS = {
    "#categories": "purpose-heading",
    "#topics": "theme-heading",
    "#updates": "updates-section",
    "#howto": "howto-section",
    "#roadmap": "roadmap-section",
    "#contribute": "contribute-section"
  };

  const LEGACY_ITEM_ANCHORS = {
    "#training-ai-vuln": { type: "training", itemId: "training-ai-vuln-2026" },
    "#guide-01": { type: "guide", itemId: "guide-01-ai-vuln-hearing" },
    "#guide-02": { type: "guide", itemId: "guide-02-ai-vuln-practical" },
    "#guide-03": { type: "guide", itemId: "guide-03-ai-vuln-low-cost" },
    "#guide-04": { type: "guide", itemId: "guide-04-ai-vuln-mic-13" },
    "#guide-05": { type: "guide", itemId: "guide-05-ai-vuln-ciso" },
    "#guide-06": { type: "research", itemId: "research-06-global-threats" },
    "#guide-07": { type: "guide", itemId: "guide-07-architecture" },
    "#guide-08": { type: "guide", itemId: "guide-08-governance" }
  };

  function readUrlHash() {
    const hash = window.location.hash || "";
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
      layout: "list"
    });
    if (hash === "#training") {
      state.page = "catalog";
      state.type = "training";
      return { scrollToId: null, openItemId: null };
    }
    if (hash === "#guides") {
      state.page = "catalog";
      state.type = "guide";
      return { scrollToId: null, openItemId: null };
    }
    if (LEGACY_ITEM_ANCHORS[hash]) {
      const target = LEGACY_ITEM_ANCHORS[hash];
      state.page = "catalog";
      state.type = target.type;
      return { scrollToId: null, openItemId: target.itemId };
    }
    if (LEGACY_HOME_ANCHORS[hash]) {
      return { scrollToId: LEGACY_HOME_ANCHORS[hash], openItemId: null };
    }
    if (!hash.startsWith("#catalog")) {
      return { scrollToId: null, openItemId: null };
    }
    state.page = "catalog";
    const idx = hash.indexOf("?");
    if (idx === -1) return { scrollToId: null, openItemId: null };
    const params = new URLSearchParams(hash.slice(idx + 1));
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

  function applyHashSideEffects(route) {
    if (!route) return;
    if (route.scrollToId) {
      const target = document.getElementById(route.scrollToId);
      if (target) {
        const fold = target.tagName === "DETAILS" ? target : target.querySelector("details");
        if (fold) fold.open = true;
        target.scrollIntoView({ behavior: "auto" });
      }
    }
    if (route.openItemId) {
      openDetailModal(route.openItemId);
    }
  }

  function normalizeSearch(value) {
    return String(value).normalize("NFKC").toLocaleLowerCase("ja")
      .replace(/情シス/g, "情報システム")
      .replace(/令和\s*8\s*年度/g, "令和8年度");
  }

  function getFilteredItems() {
    const q = normalizeSearch(state.query).trim().split(/\s+/).filter(Boolean);
    const filtered = CATALOG.filter((item) => {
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
          (item.keywords || []).join(" ")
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

  function updateNavHighlight() {
    document.querySelectorAll(".nav-btn[data-nav]").forEach((btn) => {
      const target = btn.getAttribute("data-nav");
      let active = false;
      if (state.page === "home" && target === "home") active = true;
      if (state.page === "catalog") {
        if (target === "learn" && (state.purpose === "learn" || (state.purpose === "all" && (state.type === "training" || state.type === "quiz")))) active = true;
        else if (target === "reference" && (state.purpose === "research" || (state.purpose === "all" && state.type === "guide"))) active = true;
        else if (target === "practice" && (state.purpose === "practice" || (state.purpose === "all" && state.type === "tool"))) active = true;
        else if (target === "research" && (state.purpose === "trends" || (state.purpose === "all" && state.type === "research"))) active = true;
        else if (target === "catalog" && state.type === "all" && state.purpose === "all") active = true;
      }
      if (active) btn.setAttribute("aria-current", "page");
      else btn.removeAttribute("aria-current");
    });
  }

  const ALLOWED_COVER_STYLES = new Set(["general", "management", "ai"]);

  function renderHomeFeatured() {
    const items = CATALOG.filter((c) => c.featured && c.type === "training");
    el.homeFeaturedGrid.innerHTML = items.map((item) => {
      const cov = item.cover || { style: "general", role: item.typeLabel, caption: "SECURITY" };
      const style = ALLOWED_COVER_STYLES.has(cov.style) ? cov.style : "general";
      const role = escapeHtml(cov.role || item.typeLabel || "");
      const caption = escapeHtml(cov.caption || "SECURITY");
      const coverHtml = cov.image
        ? `<div class="course-cover has-thumb" aria-hidden="true">
          <img class="course-cover-img" src="${escapeHtml(cov.image)}" alt="" width="640" height="360" loading="lazy" decoding="async">
        </div>`
        : `<div class="course-cover ${style}" aria-hidden="true">
          <span class="cover-decoration"></span>
          <span class="cover-role">${role}</span>
          <strong>${caption}</strong>
          <span class="cover-caption">LG-Security-Lab</span>
        </div>`;
      return `
      <article class="featured-row">
        ${coverHtml}
        <div class="featured-info">
          <div class="featured-kicker">${role} <span>・ ${escapeHtml(item.version)}</span></div>
          <h3><a href="${escapeHtml(item.primaryAction.url)}" target="_blank" rel="noopener">${escapeHtml(item.title)}</a></h3>
          <p>${escapeHtml(item.shortNote)}</p>
        </div>
        <div class="featured-actions">
          <a class="btn btn-primary" href="${escapeHtml(item.primaryAction.url)}" target="_blank" rel="noopener">${escapeHtml(item.primaryAction.label || "開く")} <span aria-hidden="true">↗</span></a>
          <button type="button" class="btn btn-ghost btn-sm" data-open-detail="${escapeHtml(item.id)}">詳細・配布物</button>
        </div>
      </article>`;
    }).join("");
  }

  function renderUpdates() {
    el.updatesTimeline.innerHTML = UPDATES.map((u, idx) => `
      <li class="timeline-item">
        <time class="timeline-date tabular" datetime="${escapeHtml(u.date)}">${escapeHtml(u.date)}</time>
        <div class="timeline-body">
          <button type="button" class="timeline-link" data-update-idx="${idx}">${escapeHtml(u.title)}</button>
          <span class="timeline-note">${escapeHtml(u.note)}</span>
        </div>
      </li>
    `).join("");
    const box = document.getElementById("updates-scroll-box");
    if (box) {
      box.classList.toggle("is-expanded", state.showAllUpdates);
      if (!state.showAllUpdates) box.scrollTop = 0;
    }
    el.toggleUpdatesBtn.setAttribute("aria-expanded", String(state.showAllUpdates));
    el.toggleUpdatesBtn.textContent = state.showAllUpdates ? "コンパクト表示に戻す" : `全件を展開（${UPDATES.length}件）`;
  }

  function renderActiveChips() {
    const chips = [];
    if (state.query.trim()) chips.push({ key: "query", label: `キーワード: ${state.query.trim()}` });
    if (state.purpose !== "all") {
      chips.push({ key: "purpose", label: `目的: ${purposeLabelMap[state.purpose] || state.purpose}` });
    }
    if (state.type !== "all") {
      const map = { training: "研修", guide: "ガイド", research: "研究", tool: "Webツール", quiz: "理解度テスト" };
      chips.push({ key: "type", label: `種別: ${map[state.type] || state.type}` });
    }
    if (state.audience !== "all") chips.push({ key: "audience", label: `対象者: ${state.audience}` });
    if (state.theme !== "all") chips.push({ key: "theme", label: `テーマ: ${state.theme}` });
    if (state.format !== "all") {
      const fmap = { html: "ブラウザ閲覧可", editable: "編集可能版あり", markdown: "Markdown原本あり" };
      chips.push({ key: "format", label: `形式: ${fmap[state.format]}` });
    }
    if (state.year !== "all") chips.push({ key: "year", label: `年度: 令和8年度（${state.year}）` });

    if (!chips.length) {
      el.activeChips.innerHTML = "";
      return;
    }
    el.activeChips.innerHTML = chips.map((c) => `
      <span class="active-chip">
        ${escapeHtml(c.label)}
        <button type="button" data-remove-filter="${escapeHtml(c.key)}" aria-label="${escapeHtml(c.label)}を解除">×</button>
      </span>
    `).join("");
  }

  function renderCatalog() {
    el.catalogSearchInput.value = state.query;
    if (el.filterType) el.filterType.value = state.type;
    el.filterAudience.value = state.audience;
    el.filterTheme.value = state.theme;
    el.filterFormat.value = state.format;
    if (state.format !== "all" || state.year !== "all") {
      document.getElementById("advanced-filter").open = true;
    }
    el.filterYear.value = state.year;
    el.sortSelect.value = state.sort;

    document.querySelectorAll(".type-tab[data-purpose]").forEach((btn) => {
      const pVal = btn.getAttribute("data-purpose");
      const isPressed = pVal === state.purpose && !(state.purpose === "all" && state.type !== "all");
      btn.setAttribute("aria-pressed", isPressed ? "true" : "false");
    });

    el.viewListBtn.setAttribute("aria-pressed", state.layout === "list" ? "true" : "false");
    el.viewCardBtn.setAttribute("aria-pressed", state.layout === "card" ? "true" : "false");

    const items = getFilteredItems();
    el.resultCount.textContent = `${items.length}件のコンテンツ（全${CATALOG.length}件中）`;
    renderActiveChips();

    if (!items.length) {
      el.catalogResults.innerHTML = `
        <div class="empty-state">
          <h3>条件に一致するコンテンツがありません</h3>
          <p style="margin:0 0 16px;font-size:0.88rem;">検索語やフィルタ条件を緩めて再度お試しください。</p>
          <button type="button" class="btn btn-primary btn-sm" id="empty-reset-btn">すべての条件をクリア</button>
        </div>
      `;
      const resetBtn = document.getElementById("empty-reset-btn");
      if (resetBtn) resetBtn.addEventListener("click", clearFilters);
      return;
    }

    if (state.layout === "list") {
      el.catalogResults.innerHTML = `
        <div class="catalog-list">
          ${items.map((item) => `
            <article class="list-row">
              <div class="list-main">
                <div class="list-meta-top">
                  <span class="${tagClassForType(item.type)}">${escapeHtml(item.typeLabel)}</span>
                  <span class="tag tag-neutral">${escapeHtml(item.version)}</span>
                  <span class="tabular">基準日：${escapeHtml(item.referenceDate)}</span>
                </div>
                <h2 class="list-title">${escapeHtml(item.title)}</h2>
                <p class="list-desc">${escapeHtml(item.description)}</p>
                <div class="list-meta-bottom">
                  <span>テーマ：${escapeHtml(item.themes.join("・"))}</span>
                  <span>対象：${escapeHtml(item.audiences.join("・"))}</span>
                  <span>形式：${escapeHtml(item.formatLabel)}</span>
                </div>
              </div>
              <div class="list-actions">
                <a class="btn btn-primary btn-sm" href="${escapeHtml(item.primaryAction.url)}" target="_blank" rel="noopener">${escapeHtml(item.primaryAction.label)} <span aria-hidden="true">↗</span></a>
                <button type="button" class="btn btn-outline btn-sm" data-open-detail="${escapeHtml(item.id)}">詳細・配布物</button>
              </div>
            </article>
          `).join("")}
        </div>
      `;
    } else {
      el.catalogResults.innerHTML = `
        <div class="catalog-cards">
          ${items.map((item) => `
            <article class="catalog-card">
              <div class="list-meta-top" style="margin-bottom:2px;">
                <span class="${tagClassForType(item.type)}">${escapeHtml(item.typeLabel)}</span>
                <span class="tag tag-neutral">${escapeHtml(item.version)}</span>
                <span class="tabular" style="margin-left:auto;">${escapeHtml(item.updatedAt)}</span>
              </div>
              <h2 class="list-title">${escapeHtml(item.title)}</h2>
              <p class="list-desc">${escapeHtml(item.description)}</p>
              <div class="list-meta-bottom">
                <span>テーマ：${escapeHtml(item.themes.join("・"))}</span>
                <span>対象：${escapeHtml(item.audiences.join("・"))}</span>
              </div>
              <div class="list-actions">
                <a class="btn btn-primary btn-sm" href="${escapeHtml(item.primaryAction.url)}" target="_blank" rel="noopener">${escapeHtml(item.primaryAction.label)} <span aria-hidden="true">↗</span></a>
                <button type="button" class="btn btn-outline btn-sm" data-open-detail="${escapeHtml(item.id)}">詳細・配布物</button>
              </div>
            </article>
          `).join("")}
        </div>
      `;
    }
  }

  function openDetailModal(itemId, triggerEl) {
    const item = CATALOG.find((c) => c.id === itemId);
    if (!item) return;

    lastDialogTrigger = triggerEl || document.activeElement;

    el.dialogTags.innerHTML = `
      <span class="${tagClassForType(item.type)}">${escapeHtml(item.typeLabel)}</span>
      <span class="tag tag-neutral">${escapeHtml(item.version)}</span>
      <span class="tag tag-neutral">${escapeHtml(item.formatLabel)}</span>
    `;
    el.dialogTitle.textContent = item.title;

    const shortcutsHtml = item.shortcuts
      ? `<div style="font-size:0.82rem;color:var(--ink-muted);background:var(--section-bg);padding:10px 12px;border-radius:var(--radius-sm);"><strong>操作キー：</strong>${escapeHtml(item.shortcuts)}</div>`
      : "";

    el.dialogBody.innerHTML = `
      <p style="margin:0;font-size:0.9rem;color:var(--ink);">${escapeHtml(item.description)}</p>
      <dl class="dialog-meta-grid">
        <div><dt>対象者</dt><dd>${escapeHtml(item.audiences.join(" / "))}</dd></div>
        <div><dt>テーマ</dt><dd>${escapeHtml(item.themes.join(" / "))}</dd></div>
        <div><dt>情報基準日</dt><dd class="tabular">${escapeHtml(item.referenceDate)}</dd></div>
        <div><dt>最終改訂日</dt><dd class="tabular">${escapeHtml(item.updatedAt)}</dd></div>
      </dl>
      ${shortcutsHtml}
      <div class="dialog-links">
        <a class="dialog-link-row is-primary" href="${escapeHtml(item.primaryAction.url)}" target="_blank" rel="noopener">
          <span>${escapeHtml(item.primaryAction.label)}</span>
          <span class="dialog-link-sub">公開ページを開く ↗</span>
        </a>
        ${item.secondaryActions.map((act) => {
          const isDownload = Boolean(act.download);
          const linkAttrs = isDownload
            ? `download="${escapeHtml(act.download)}"`
            : 'target="_blank" rel="noopener"';
          const indicator = isDownload ? " ↓" : " ↗";
          return `
          <a class="dialog-link-row" href="${escapeHtml(act.url)}" ${linkAttrs}>
            <span>${escapeHtml(act.label)}</span>
            <span class="dialog-link-sub">${escapeHtml(act.sub)}${indicator}</span>
          </a>`;
        }).join("")}
      </div>
    `;

    if (typeof el.dialog.showModal === "function") {
      el.dialog.showModal();
    } else {
      el.dialog.setAttribute("open", "");
    }
  }

  function closeDetailModal() {
    if (typeof el.dialog.close === "function" && el.dialog.open) {
      el.dialog.close();
    } else {
      el.dialog.removeAttribute("open");
      restoreDialogFocus();
    }
  }

  function restoreDialogFocus() {
    if (lastDialogTrigger && typeof lastDialogTrigger.focus === "function" && document.contains(lastDialogTrigger)) {
      lastDialogTrigger.focus();
    }
    lastDialogTrigger = null;
  }

  // Decorative hero canvas controller (pauses rAF completely when hidden)
  const heroArt = (() => {
    const c = document.getElementById("network-art");
    if (!c) return { sync: () => {} };
    const x = c.getContext("2d");
    if (!x) return { sync: () => {} };

    const W = c.width, H = c.height, cx = 385, cy = 245;
    const pts = [[385,245],[220,120],[492,87],[578,200],[495,353],[239,354],[120,232],[643,306],[342,65],[354,420],[601,78],[112,85]];
    const links = [[0,1],[0,2],[0,3],[0,4],[0,5],[0,6],[1,8],[1,6],[1,11],[2,8],[2,3],[2,10],[3,4],[3,7],[3,10],[4,7],[4,9],[5,9],[5,6],[6,11],[1,5],[2,4]];
    const glow = x.createRadialGradient(cx, cy, 0, cx, cy, 245);
    glow.addColorStop(0, "rgba(34,211,238,.17)");
    glow.addColorStop(0.5, "rgba(14,165,233,.06)");
    glow.addColorStop(1, "rgba(14,165,233,0)");

    function draw(t = 0) {
      x.clearRect(0, 0, W, H);
      x.fillStyle = glow;
      x.fillRect(0, 0, W, H);
      for (const r of [98, 153, 211]) {
        x.beginPath();
        x.ellipse(cx, cy, r, r * 0.82, -0.25, 0, Math.PI * 2);
        x.strokeStyle = "rgba(95,207,244,.18)";
        x.lineWidth = 1.1;
        x.stroke();
      }
      links.forEach(([a, b], i) => {
        const p = pts[a], q = pts[b];
        x.beginPath();
        x.moveTo(...p);
        x.lineTo(...q);
        x.strokeStyle = i < 6 ? "rgba(101,221,248,.55)" : "rgba(97,184,226,.24)";
        x.lineWidth = i < 6 ? 1.8 : 1;
        x.stroke();
        if (i < 6) {
          const k = (t / 5000 + i / 6) % 1;
          x.fillStyle = "#7be8ff";
          x.beginPath();
          x.arc(p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k, 2.8, 0, Math.PI * 2);
          x.fill();
        }
      });
      pts.forEach(([a, b], i) => {
        if (i === 0) return;
        x.beginPath();
        x.arc(a, b, i < 6 ? 13 : 6, 0, Math.PI * 2);
        x.fillStyle = "#123a52";
        x.fill();
        x.strokeStyle = i < 6 ? "#75d9f3" : "#4d89a5";
        x.lineWidth = 1.6;
        x.stroke();
        x.beginPath();
        x.arc(a, b, i < 6 ? 3.8 : 2, 0, Math.PI * 2);
        x.fillStyle = "#8feaff";
        x.fill();
      });
      x.beginPath();
      x.arc(cx, cy, 57, 0, Math.PI * 2);
      x.fillStyle = "#0b2b47";
      x.fill();
      x.strokeStyle = "#7eeaff";
      x.lineWidth = 2;
      x.stroke();
      x.beginPath();
      x.moveTo(cx, cy - 31);
      x.lineTo(cx + 26, cy - 20);
      x.lineTo(cx + 24, cy + 10);
      x.quadraticCurveTo(cx + 20, cy + 26, cx, cy + 37);
      x.quadraticCurveTo(cx - 20, cy + 26, cx - 24, cy + 10);
      x.lineTo(cx - 26, cy - 20);
      x.closePath();
      x.fillStyle = "#45c6e7";
      x.fill();
      x.beginPath();
      x.moveTo(cx - 13, cy + 1);
      x.lineTo(cx - 3, cy + 11);
      x.lineTo(cx + 14, cy - 9);
      x.strokeStyle = "#08263d";
      x.lineWidth = 5;
      x.lineCap = "round";
      x.lineJoin = "round";
      x.stroke();
    }

    const reduce = matchMedia("(prefers-reduced-motion: reduce)");
    let raf = 0;

    function stop() {
      if (raf) {
        cancelAnimationFrame(raf);
        raf = 0;
      }
    }

    function tick(t) {
      if (reduce.matches || document.hidden || el.viewHome.hidden) {
        raf = 0;
        return;
      }
      draw(t);
      raf = requestAnimationFrame(tick);
    }

    function sync() {
      stop();
      draw();
      if (!reduce.matches && !document.hidden && !el.viewHome.hidden) {
        raf = requestAnimationFrame(tick);
      }
    }

    document.addEventListener("visibilitychange", sync);
    if (reduce.addEventListener) reduce.addEventListener("change", sync);

    return { sync };
  })();

  function render(push = false, restore = false) {
    el.viewHome.hidden = state.page !== "home";
    el.viewCatalog.hidden = state.page !== "catalog";
    updateNavHighlight();
    if (state.page === "catalog") {
      renderCatalog();
    }
    heroArt.sync();
    if (!restore) syncUrlHash(push);
  }

  function goToCatalog(overrides, options = {}) {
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

  function closeMobileDrawer() {
    if (window.LGPortalHeader && typeof window.LGPortalHeader.close === "function") {
      window.LGPortalHeader.close();
    }
  }

  // Event bindings
  document.getElementById("brand-home-btn").addEventListener("click", () => goToHome());
  document.getElementById("crumb-home-btn").addEventListener("click", () => goToHome());
  document.getElementById("go-all-from-purpose").addEventListener("click", () => goToCatalog({}));
  document.getElementById("go-all-from-new").addEventListener("click", () => goToCatalog({ purpose: "learn", type: "training" }));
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
    renderCatalog();
    syncUrlHash();
  });

  document.querySelectorAll(".type-tab[data-purpose]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.purpose = btn.getAttribute("data-purpose");
      state.type = "all";
      render();
    });
  });

  if (el.filterType) {
    el.filterType.addEventListener("change", (e) => {
      state.type = e.target.value;
      render();
    });
  }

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
      const item = UPDATES[Number(updateBtn.getAttribute("data-update-idx"))];
      if (!item) return;
      if (item.itemId) openDetailModal(item.itemId, updateBtn);
      else if (item.theme) goToCatalog({ theme: item.theme });
    }
  });

  el.toggleUpdatesBtn.addEventListener("click", () => {
    state.showAllUpdates = !state.showAllUpdates;
    renderUpdates();
  });

  document.getElementById("dialog-close-btn").addEventListener("click", closeDetailModal);
  el.dialog.addEventListener("close", restoreDialogFocus);
  el.dialog.addEventListener("click", (e) => {
    if (e.target === el.dialog) closeDetailModal();
  });

  // Mobile menu toggle is handled by shared portal-header.js

  function syncFromLocation() {
    const route = readUrlHash();
    render(false, true);
    if (route && route.scrollToId) {
      applyHashSideEffects(route);
    } else {
      window.scrollTo({ top: 0, behavior: "auto" });
      applyHashSideEffects(route);
    }
  }

  window.addEventListener("popstate", syncFromLocation);
  window.addEventListener("hashchange", syncFromLocation);

  // Init dynamic counts
  for (const btn of document.querySelectorAll("[data-jump-type]")) {
    const cnt = btn.querySelector(".purpose-count");
    if (cnt) cnt.textContent = "公開中 " + CATALOG.filter((x) => x.type === btn.dataset.jumpType).length + "件";
  }
  for (const btn of document.querySelectorAll("[data-jump-purpose]")) {
    const cnt = btn.querySelector(".purpose-count");
    if (cnt) cnt.textContent = "公開中 " + CATALOG.filter((x) => x.purpose === btn.dataset.jumpPurpose).length + "件";
  }
  for (const btn of document.querySelectorAll("[data-jump-audience]")) {
    const sub = btn.querySelector(".pill-sub");
    if (sub) sub.textContent = CATALOG.filter((x) => x.audiences.includes(btn.dataset.jumpAudience)).length + "件";
  }
  for (const card of document.querySelectorAll(".theme-card[data-theme-label], .theme-card[data-jump-theme]")) {
    const label = card.dataset.themeLabel || card.dataset.jumpTheme;
    const badge = card.querySelector(".pill-sub");
    if (badge && label) badge.textContent = CATALOG.filter((x) => x.themes.includes(label)).length + "件";
  }
  const goAllBtn = document.getElementById("go-all-from-purpose");
  if (goAllBtn) goAllBtn.textContent = "すべての資料を見る（" + CATALOG.length + "件） →";
  for (const purpose of ["all", "learn", "research", "practice", "trends"]) {
    const cEl = document.getElementById("count-purpose-" + purpose);
    if (cEl) cEl.textContent = CATALOG.filter((x) => purpose === "all" || x.purpose === purpose).length;
  }

  renderHomeFeatured();
  renderUpdates();
  const initialRoute = readUrlHash();
  render(false, Boolean(initialRoute && (initialRoute.scrollToId || initialRoute.openItemId)));
  applyHashSideEffects(initialRoute);
  }
})();
