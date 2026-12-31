/**
 * Topic & Special Hub catalog synchronizer (ES Module).
 * Reads docs/data/catalog.json (Single Source of Truth) and keeps topic page
 * item counts and resource indexes synchronized automatically.
 */

import { fetchCatalog } from "./catalog.js";
import { escapeHtml } from "./state.js";

export const HUB_ANCHOR_ID_MAP = {
  "guide-01-ai-vuln-hearing": "guide-01",
  "guide-02-ai-vuln-practical": "guide-02",
  "guide-03-ai-vuln-low-cost": "guide-03",
  "guide-04-ai-vuln-mic-13": "guide-04",
  "guide-05-ai-vuln-ciso": "guide-05",
  "tool-ai-vuln-hearing": "tool-hearing",
  "tool-ai-vuln-lowcost": "tool-lowcost",
  "tool-ai-vuln-contract": "tool-contract",
  "training-ai-vuln-2026": "training-ai-vuln",
};

export function resolveTopicHref(href, rootPrefix = "../../") {
  if (!href) return "#";
  if (/^https?:\/\//i.test(href) || href.startsWith("#")) return href;
  return `${rootPrefix}${href}`;
}

function tallyByType(matched) {
  const byType = {
    total: matched.length,
    guide: 0,
    tool: 0,
    training: 0,
    research: 0,
    quiz: 0,
    checklist: 0,
  };
  for (const item of matched) {
    if (Object.prototype.hasOwnProperty.call(byType, item.type)) {
      byType[item.type] += 1;
    }
  }
  return { items: matched, counts: byType };
}

export function computeTopicCounts(items, themeId) {
  const matched = items.filter((item) => item.themeId === themeId);
  return tallyByType(matched);
}

export function computeCollectionCounts(items, collections, collectionId) {
  const col = (collections || []).find((c) => c && c.id === collectionId);
  if (!col || !Array.isArray(col.item_ids)) {
    return tallyByType([]);
  }
  const byId = new Map(items.map((item) => [item.id, item]));
  const matched = [];
  for (const id of col.item_ids) {
    const found = byId.get(id);
    if (found) matched.push(found);
  }
  return tallyByType(matched);
}

function isSelfTopicHref(href, currentThemeId) {
  if (!href || !currentThemeId) return false;
  const normalized = href.replace(/^\.?\//, "").split(/[?#]/)[0];
  return (
    normalized === `topics/${currentThemeId}/index.html` ||
    normalized === `topics/${currentThemeId}/` ||
    normalized === `topics/${currentThemeId}`
  );
}

function getVisibleSecondaryActions(item, currentThemeId = "") {
  return (item.secondaryActions || []).filter((act) => !isSelfTopicHref(act.url, currentThemeId));
}

function renderActionLinks(item, rootPrefix, buttonSizeClass = "", currentThemeId = "", useModalForMulti = false) {
  const size = buttonSizeClass ? ` ${buttonSizeClass}` : "";
  const primaryHref = resolveTopicHref(item.primaryAction.url, rootPrefix);
  const primaryClass = item.type === "training" && !buttonSizeClass ? "btn btn-blue" : `btn btn-primary${size}`;
  const links = [
    `<a class="${primaryClass}" href="${escapeHtml(primaryHref)}" target="_blank" rel="noopener">${escapeHtml(item.primaryAction.label)} <span aria-hidden="true">↗</span></a>`,
  ];

  const visibleSecondary = getVisibleSecondaryActions(item, currentThemeId);
  if (useModalForMulti && visibleSecondary.length >= 2) {
    links.push(
      `<button type="button" class="btn btn-outline${size}" data-open-detail="${escapeHtml(item.id)}">詳細・配布物</button>`
    );
    return links.join("\n                ");
  }

  for (const act of visibleSecondary) {
    const href = resolveTopicHref(act.url, rootPrefix);
    if (act.download) {
      links.push(
        `<a class="btn btn-outline${size}" href="${escapeHtml(href)}" download="${escapeHtml(act.download)}">${escapeHtml(act.label)}</a>`
      );
    } else {
      links.push(
        `<a class="btn btn-outline${size}" href="${escapeHtml(href)}" target="_blank" rel="noopener">${escapeHtml(act.label)}</a>`
      );
    }
  }
  return links.join("\n                ");
}

function collectExistingAnchorMap(listEl) {
  const map = new Map();
  if (!listEl || typeof listEl.querySelectorAll !== "function") return map;
  for (const row of listEl.querySelectorAll("article[id]")) {
    const id = row.getAttribute("id");
    const link = row.querySelector("a[href]");
    const href = link ? link.getAttribute("href") : "";
    if (id && href) map.set(href, id);
  }
  return map;
}

export function resolveHubAnchorId(item, rootPrefix = "../../", existingAnchorMap = null) {
  if (existingAnchorMap && item.primaryAction && item.primaryAction.url) {
    const resolvedHref = resolveTopicHref(item.primaryAction.url, rootPrefix);
    if (existingAnchorMap.has(resolvedHref)) {
      return existingAnchorMap.get(resolvedHref);
    }
  }
  return HUB_ANCHOR_ID_MAP[item.id] || item.id;
}

export function renderHubIndexRow(item, rootPrefix = "../../", anchorId = null, currentThemeId = "") {
  const rowId = anchorId || resolveHubAnchorId(item, rootPrefix);
  const typePill = item.type === "tool"
    ? '<span class="index-pill index-pill-tool">Webツール</span>'
    : item.type === "training"
      ? '<span class="index-pill index-pill-training">研修スライド</span>'
      : item.type === "research"
        ? '<span class="index-pill">研究レポート</span>'
        : "";
  const dateLabel = item.referenceDate
    ? `基準日 ${item.referenceDate}`
    : item.updatedAt;

  return `
            <article class="index-row" id="${escapeHtml(rowId)}" data-item-id="${escapeHtml(item.id)}">
              <div>
                <div class="index-row-meta">
                  ${typePill}
                  <span class="index-pill">${escapeHtml(item.version)}</span>
                  <span class="index-pill tabular">${escapeHtml(dateLabel)}</span>
                </div>
                <h4>${escapeHtml(item.title)}</h4>
                <p>${escapeHtml(item.description)}</p>
              </div>
              <div class="index-row-actions">
                ${renderActionLinks(item, rootPrefix, "btn-sm", currentThemeId, true)}
              </div>
            </article>`;
}

export function renderTopicCard(item, rootPrefix = "../../", currentThemeId = "") {
  const metaLines = [];
  if (item.audiences && item.audiences.length) {
    metaLines.push(`対象：${escapeHtml(item.audiences.join("・"))}`);
  }
  if (item.referenceDate || item.updatedAt) {
    const dateVal = item.referenceDate || item.updatedAt;
    metaLines.push(`情報基準日：<time datetime="${escapeHtml(item.updatedAt || dateVal)}">${escapeHtml(dateVal)}</time>`);
  }
  const metaHtml = metaLines.length
    ? `<p class="resource-meta">${metaLines.join("<br>")}</p>`
    : "";

  return `
        <article class="card resource-card" data-item-id="${escapeHtml(item.id)}">
          <div class="meta-row">
            <span class="badge badge-info">${escapeHtml(item.formatLabel || item.typeLabel)}</span>
            <span class="badge badge-info">${escapeHtml(item.version)}</span>
          </div>
          <h3>${escapeHtml(item.title)}</h3>
          <p>${escapeHtml(item.description)}</p>
          ${metaHtml}
          <div class="card-footer action-group resource-actions">
            ${renderActionLinks(item, rootPrefix, "", currentThemeId)}
          </div>
        </article>`;
}

export function renderEmptyTopicNotice() {
  return '<p class="topic-empty-message">現在公開中の資料はありません。</p>';
}

function tagClassForType(type) {
  if (type === "training") return "tag tag-training";
  if (type === "tool") return "tag tag-tool";
  if (type === "quiz") return "tag tag-quiz";
  if (type === "research") return "tag tag-research";
  return "tag tag-guide";
}

function ensureTopicDetailDialog(doc) {
  let dialog = doc.getElementById && doc.getElementById("detail-dialog");
  if (dialog) return dialog;
  if (typeof doc.createElement !== "function" || !doc.body) return null;

  dialog = doc.createElement("dialog");
  dialog.id = "detail-dialog";
  dialog.className = "detail-dialog";
  dialog.setAttribute("aria-labelledby", "dialog-title");
  dialog.innerHTML = `
    <div class="dialog-head">
      <div>
        <div class="meta-tags" id="dialog-tags" style="margin-bottom:6px;"></div>
        <h2 id="dialog-title" style="font-size:1.1rem;"></h2>
      </div>
      <button type="button" class="dialog-close" id="dialog-close-btn" aria-label="詳細を閉じる">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
          <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
        </svg>
      </button>
    </div>
    <div class="dialog-body" id="dialog-body"></div>
  `;
  doc.body.appendChild(dialog);

  const closeBtn = dialog.querySelector("#dialog-close-btn");
  if (closeBtn) closeBtn.addEventListener("click", () => dialog.close());
  dialog.addEventListener("click", (e) => {
    if (e.target === dialog) dialog.close();
  });
  return dialog;
}

export function openTopicDetailModal(doc, item, rootPrefix = "../../", currentThemeId = "") {
  const dialog = ensureTopicDetailDialog(doc);
  if (!dialog) return false;

  const tagsEl = dialog.querySelector("#dialog-tags");
  const titleEl = dialog.querySelector("#dialog-title");
  const bodyEl = dialog.querySelector("#dialog-body");
  if (!tagsEl || !titleEl || !bodyEl) return false;

  tagsEl.innerHTML = `
    <span class="${tagClassForType(item.type)}">${escapeHtml(item.typeLabel || "")}</span>
    <span class="tag tag-neutral">${escapeHtml(item.version || "")}</span>
    <span class="tag tag-neutral">${escapeHtml(item.formatLabel || "")}</span>
  `;
  titleEl.textContent = item.title || "";

  const shortcutsHtml = item.shortcuts
    ? `<div style="font-size:0.82rem;color:var(--ink-muted);background:var(--section-bg);padding:10px 12px;border-radius:var(--radius-sm);"><strong>操作キー：</strong>${escapeHtml(item.shortcuts)}</div>`
    : "";

  const primaryHref = resolveTopicHref(item.primaryAction.url, rootPrefix);
  const visibleSecondary = getVisibleSecondaryActions(item, currentThemeId);

  bodyEl.innerHTML = `
    <p style="margin:0;font-size:0.9rem;color:var(--ink);">${escapeHtml(item.description || "")}</p>
    <dl class="dialog-meta-grid">
      <div><dt>対象者</dt><dd>${escapeHtml((item.audiences || []).join(" / "))}</dd></div>
      <div><dt>テーマ</dt><dd>${escapeHtml((item.themes || []).join(" / "))}</dd></div>
      <div><dt>情報基準日</dt><dd class="tabular">${escapeHtml(item.referenceDate || "")}</dd></div>
      <div><dt>最終改訂日</dt><dd class="tabular">${escapeHtml(item.updatedAt || "")}</dd></div>
    </dl>
    ${shortcutsHtml}
    <div class="dialog-links">
      <a class="dialog-link-row is-primary" href="${escapeHtml(primaryHref)}" target="_blank" rel="noopener">
        <span>${escapeHtml(item.primaryAction.label)}</span>
        <span class="dialog-link-sub">公開ページを開く ↗</span>
      </a>
      ${visibleSecondary.map((act) => {
        const href = resolveTopicHref(act.url, rootPrefix);
        const isDownload = Boolean(act.download);
        const linkAttrs = isDownload
          ? `download="${escapeHtml(act.download)}"`
          : 'target="_blank" rel="noopener"';
        const indicator = isDownload ? " ↓" : " ↗";
        return `
        <a class="dialog-link-row" href="${escapeHtml(href)}" ${linkAttrs}>
          <span>${escapeHtml(act.label)}</span>
          <span class="dialog-link-sub">${escapeHtml(act.sub || "")}${indicator}</span>
        </a>`;
      }).join("")}
    </div>
  `;

  if (typeof dialog.showModal === "function") {
    dialog.showModal();
  }
  return true;
}

export async function syncTopicPage(doc = document, fetchImpl = fetch) {
  const body = doc.body;
  if (!body) return false;
  const themeId = body.dataset.topicTheme;
  const collectionId = body.dataset.topicCollection;
  if (!themeId && !collectionId) return false;

  const rootPrefix = body.dataset.topicRoot || "../../";
  const catalogUrl = `${rootPrefix}data/catalog.json`;

  try {
    const loaded = await fetchCatalog(catalogUrl, fetchImpl);
    const { items, counts } = collectionId
      ? computeCollectionCounts(loaded.items, loaded.collections, collectionId)
      : computeTopicCounts(loaded.items, themeId);
    const itemById = new Map(items.map((item) => [item.id, item]));

    for (const el of doc.querySelectorAll("[data-topic-count]")) {
      const key = el.dataset.topicCount;
      if (!Object.prototype.hasOwnProperty.call(counts, key)) continue;
      const val = counts[key];
      const fmt = el.dataset.topicFmt;
      el.textContent = fmt ? fmt.replace(/\{n\}/g, String(val)) : String(val);
    }

    for (const listEl of doc.querySelectorAll("[data-topic-list]")) {
      const types = listEl.dataset.topicList
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const filtered = types.includes("all")
        ? items
        : items.filter((item) => types.includes(item.type));
      const style = listEl.dataset.topicListStyle || "topic-card";

      if (!filtered.length) {
        listEl.innerHTML = renderEmptyTopicNotice();
        continue;
      }

      if (style === "hub-index") {
        const existingAnchors = collectExistingAnchorMap(listEl);
        listEl.innerHTML = filtered
          .map((item) => renderHubIndexRow(item, rootPrefix, resolveHubAnchorId(item, rootPrefix, existingAnchors), themeId))
          .join("\n");
      } else {
        listEl.innerHTML = filtered.map((item) => renderTopicCard(item, rootPrefix, themeId)).join("\n");
      }
    }

    if (typeof doc.addEventListener === "function" && !body.dataset.topicDetailBound) {
      body.dataset.topicDetailBound = "true";
      doc.addEventListener("click", (e) => {
        const btn = e.target && typeof e.target.closest === "function"
          ? e.target.closest("[data-open-detail]")
          : null;
        if (!btn) return;
        const item = itemById.get(btn.dataset.openDetail);
        if (item) openTopicDetailModal(doc, item, rootPrefix, themeId);
      });
    }
    return true;
  } catch (_) {
    // Keep existing static fallback HTML intact on file:// or network failure
    return false;
  }
}

if (typeof document !== "undefined" && document.body && document.body.dataset.topicTheme) {
  syncTopicPage(document, window.fetch.bind(window));
}
