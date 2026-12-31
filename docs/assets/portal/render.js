/**
 * Portal DOM rendering helpers (home, catalog, counts, chips, modal).
 */

import { escapeHtml, filterAndSortItems } from "./state.js";

const ALLOWED_COVER_STYLES = new Set(["general", "management", "ai"]);

export function tagClassForType(type) {
  if (type === "training") return "tag tag-training";
  if (type === "research") return "tag tag-research";
  if (type === "tool") return "tag tag-tool";
  if (type === "quiz") return "tag tag-quiz";
  return "tag tag-guide";
}

export function updateNavHighlight(state) {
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

export function populateFilterOptions(el, items, taxonomies, yearLabelMap) {
  function replaceOptions(selectEl, entries) {
    if (!selectEl) return;
    const prev = selectEl.value;
    selectEl.innerHTML = [
      '<option value="all">すべて</option>',
      ...entries.map((entry) => `<option value="${escapeHtml(entry.value)}">${escapeHtml(entry.label)}</option>`),
    ].join("");
    if ([...selectEl.options].some((o) => o.value === prev)) {
      selectEl.value = prev;
    }
  }

  const usedTypes = new Set(items.map((i) => i.type));
  const typeEntries = (taxonomies.types || [])
    .filter((t) => usedTypes.has(t.id))
    .map((t) => ({ value: t.id, label: t.label }));
  replaceOptions(el.filterType, typeEntries);

  const usedAudiences = new Set(items.flatMap((i) => i.audiences));
  const audienceEntries = (taxonomies.audiences || [])
    .filter((a) => usedAudiences.has(a.label))
    .map((a) => ({ value: a.label, label: a.label }));
  replaceOptions(el.filterAudience, audienceEntries);

  const usedThemes = new Set(items.flatMap((i) => i.themes));
  const themeEntries = (taxonomies.themes || [])
    .filter((t) => usedThemes.has(t.label))
    .map((t) => ({ value: t.label, label: t.label }));
  replaceOptions(el.filterTheme, themeEntries);

  const years = [...new Set(items.map((i) => i.year).filter(Boolean))].sort((a, b) => b.localeCompare(a));
  const yearEntries = years.map((y) => ({ value: y, label: (yearLabelMap && yearLabelMap[y]) || y }));
  replaceOptions(el.filterYear, yearEntries);
}

export function renderDynamicCounts(items, updates, collections = []) {
  for (const btn of document.querySelectorAll("[data-jump-type]")) {
    const cnt = btn.querySelector(".purpose-count");
    if (cnt) cnt.textContent = `公開中 ${items.filter((x) => x.type === btn.dataset.jumpType).length}件`;
  }
  for (const btn of document.querySelectorAll("[data-jump-purpose]")) {
    const cnt = btn.querySelector(".purpose-count");
    if (cnt) cnt.textContent = `公開中 ${items.filter((x) => x.purpose === btn.dataset.jumpPurpose).length}件`;
  }
  for (const btn of document.querySelectorAll("[data-jump-audience]")) {
    const sub = btn.querySelector(".pill-sub");
    if (sub) sub.textContent = `${items.filter((x) => x.audiences.includes(btn.dataset.jumpAudience)).length}件`;
  }
  for (const card of document.querySelectorAll(".theme-card[data-theme-label], .theme-card[data-jump-theme]")) {
    const label = card.dataset.themeLabel || card.dataset.jumpTheme;
    const badge = card.querySelector(".pill-sub");
    if (badge && label) badge.textContent = `${items.filter((x) => x.themes.includes(label)).length}件`;
  }
  const itemIds = new Set(items.map((x) => x.id));
  for (const card of document.querySelectorAll(".theme-card[data-collection-id]")) {
    const colId = card.dataset.collectionId;
    const badge = card.querySelector(".pill-sub");
    const col = (collections || []).find((c) => c && c.id === colId);
    if (badge && col && Array.isArray(col.item_ids)) {
      const cnt = col.item_ids.filter((id) => itemIds.has(id)).length;
      badge.textContent = `${cnt}件`;
    }
  }

  const aiItems = items.filter((x) => x.themeId === "ai-vulnerability" || x.themes.includes("AI脆弱性診断"));
  const aiGuideCnt = aiItems.filter((x) => x.type === "guide").length;
  const aiToolCnt = aiItems.filter((x) => x.type === "tool").length;
  const aiTrainCnt = aiItems.filter((x) => x.type === "training").length;
  const breakdownParts = [];
  if (aiGuideCnt) breakdownParts.push(`ガイド${aiGuideCnt}本`);
  if (aiToolCnt) breakdownParts.push(`Webツール${aiToolCnt}本`);
  if (aiTrainCnt) breakdownParts.push(`研修${aiTrainCnt}本`);
  const breakdownText = breakdownParts.join("・");

  const aiHubTitleEl = document.getElementById("hero-ai-hub-title");
  if (aiHubTitleEl) aiHubTitleEl.textContent = `AI脆弱性診断 実践ハブ（全${aiItems.length}点）`;
  const aiHubBreakdownEl = document.getElementById("hero-ai-hub-breakdown");
  if (aiHubBreakdownEl && breakdownText) aiHubBreakdownEl.textContent = breakdownText;
  const themeAiBreakdownEl = document.getElementById("theme-ai-hub-breakdown");
  if (themeAiBreakdownEl && breakdownText) themeAiBreakdownEl.textContent = breakdownText;

  const goAllBtn = document.getElementById("go-all-from-purpose");
  if (goAllBtn) goAllBtn.textContent = `すべての資料を見る（${items.length}件） →`;

  const updatesCountEl = document.getElementById("updates-count-text");
  if (updatesCountEl) updatesCountEl.textContent = `全${updates.length}件`;

  for (const purpose of ["all", "learn", "research", "practice", "trends"]) {
    const cEl = document.getElementById(`count-purpose-${purpose}`);
    if (cEl) cEl.textContent = String(items.filter((x) => purpose === "all" || x.purpose === purpose).length);
  }
}

export function renderHomeFeatured(el, items) {
  const featured = items.filter((c) => c.featured && c.type === "training");
  el.homeFeaturedGrid.innerHTML = featured.map((item) => {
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
      </article>
    `;
  }).join("");
}

export function renderUpdates(el, updates, showAllUpdates) {
  el.updatesTimeline.innerHTML = updates.map((u, idx) => `
    <li class="timeline-item">
      <time class="timeline-date tabular" datetime="${escapeHtml(u.date)}">${escapeHtml(u.date)}</time>
      <div class="timeline-body">
        ${u.topicHref
          ? `<a class="timeline-link" href="${escapeHtml(u.topicHref)}">${escapeHtml(u.title)}</a>`
          : `<button type="button" class="timeline-link" data-update-idx="${idx}">${escapeHtml(u.title)}</button>`}
        <span class="timeline-note">${escapeHtml(u.note)}</span>
      </div>
    </li>
  `).join("");
  const box = document.getElementById("updates-scroll-box");
  if (box) {
    box.classList.toggle("is-expanded", showAllUpdates);
    if (!showAllUpdates) box.scrollTop = 0;
  }
  el.toggleUpdatesBtn.setAttribute("aria-expanded", String(showAllUpdates));
  el.toggleUpdatesBtn.textContent = showAllUpdates ? "コンパクト表示に戻す" : `全件を展開（${updates.length}件）`;
}

export function renderActiveChips(el, state, maps) {
  const purposeLabelMap = (maps && maps.purposeLabelMap) || {};
  const typeLabelMap = (maps && maps.typeLabelMap) || {
    training: "研修",
    guide: "ガイド",
    research: "研究",
    tool: "Webツール",
    quiz: "理解度テスト",
  };
  const yearLabelMap = (maps && maps.yearLabelMap) || {};

  const chips = [];
  if (state.query.trim()) chips.push({ key: "query", label: `キーワード: ${state.query.trim()}` });
  if (state.purpose !== "all") {
    chips.push({ key: "purpose", label: `目的: ${purposeLabelMap[state.purpose] || state.purpose}` });
  }
  if (state.type !== "all") {
    chips.push({ key: "type", label: `種別: ${typeLabelMap[state.type] || state.type}` });
  }
  if (state.audience !== "all") chips.push({ key: "audience", label: `対象者: ${state.audience}` });
  if (state.theme !== "all") chips.push({ key: "theme", label: `テーマ: ${state.theme}` });
  if (state.format !== "all") {
    const fmap = { html: "ブラウザ閲覧可", editable: "編集可能版あり", markdown: "Markdown原本あり" };
    chips.push({ key: "format", label: `形式: ${fmap[state.format]}` });
  }
  if (state.year !== "all") {
    chips.push({ key: "year", label: `年度: ${yearLabelMap[state.year] || state.year}` });
  }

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

export function renderCatalog(el, items, state, maps, onClearFilters) {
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

  const filtered = filterAndSortItems(items, state);
  el.resultCount.textContent = `${filtered.length}件のコンテンツ（全${items.length}件中）`;
  renderActiveChips(el, state, maps);

  if (!filtered.length) {
    el.catalogResults.innerHTML = `
      <div class="empty-state">
        <h3>条件に一致するコンテンツがありません</h3>
        <p style="margin:0 0 16px;font-size:0.88rem;">検索語やフィルタ条件を緩めて再度お試しください。</p>
        <button type="button" class="btn btn-primary btn-sm" id="empty-reset-btn">すべての条件をクリア</button>
      </div>
    `;
    const resetBtn = document.getElementById("empty-reset-btn");
    if (resetBtn) resetBtn.addEventListener("click", onClearFilters);
    return;
  }

  if (state.layout === "list") {
    el.catalogResults.innerHTML = `
      <div class="catalog-list">
        ${filtered.map((item) => `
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
        ${filtered.map((item) => `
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

export function renderDetailModal(el, item) {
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
}
