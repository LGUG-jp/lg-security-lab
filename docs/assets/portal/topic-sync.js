/**
 * Topic & Special Hub catalog synchronizer (ES Module).
 * Reads docs/data/catalog.json (Single Source of Truth) and keeps topic page
 * item counts and resource indexes synchronized automatically.
 */

import { fetchCatalog } from "./catalog.js";
import { escapeHtml } from "./state.js";

export function resolveTopicHref(href, rootPrefix = "../../") {
  if (!href) return "#";
  if (/^https?:\/\//i.test(href) || href.startsWith("#")) return href;
  return `${rootPrefix}${href}`;
}

export function computeTopicCounts(items, themeId) {
  const matched = items.filter((item) => item.themeId === themeId);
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

function renderActionLinks(item, rootPrefix, buttonSizeClass = "") {
  const size = buttonSizeClass ? ` ${buttonSizeClass}` : "";
  const primaryHref = resolveTopicHref(item.primaryAction.url, rootPrefix);
  const primaryClass = item.type === "training" && !buttonSizeClass ? "btn btn-blue" : `btn btn-primary${size}`;
  const links = [
    `<a class="${primaryClass}" href="${escapeHtml(primaryHref)}" target="_blank" rel="noopener">${escapeHtml(item.primaryAction.label)} <span aria-hidden="true">↗</span></a>`,
  ];

  for (const act of item.secondaryActions || []) {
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

export function renderHubIndexRow(item, rootPrefix = "../../") {
  const typePill = item.type === "tool"
    ? '<span class="index-pill index-pill-tool">Webツール</span>'
    : item.type === "training"
      ? '<span class="index-pill index-pill-training">研修スライド</span>'
      : "";
  const dateLabel = item.referenceDate
    ? `基準日 ${item.referenceDate}`
    : item.updatedAt;

  return `
            <article class="index-row" data-item-id="${escapeHtml(item.id)}">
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
                ${renderActionLinks(item, rootPrefix, "btn-sm")}
              </div>
            </article>`;
}

export function renderTopicCard(item, rootPrefix = "../../") {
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
            ${renderActionLinks(item, rootPrefix)}
          </div>
        </article>`;
}

export async function syncTopicPage(doc = document, fetchImpl = fetch) {
  const body = doc.body;
  if (!body) return false;
  const themeId = body.dataset.topicTheme;
  if (!themeId) return false;

  const rootPrefix = body.dataset.topicRoot || "../../";
  const catalogUrl = `${rootPrefix}data/catalog.json`;

  try {
    const loaded = await fetchCatalog(catalogUrl, fetchImpl);
    const { items, counts } = computeTopicCounts(loaded.items, themeId);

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
      if (!filtered.length) continue;

      if (style === "hub-index") {
        listEl.innerHTML = filtered.map((item) => renderHubIndexRow(item, rootPrefix)).join("\n");
      } else {
        listEl.innerHTML = filtered.map((item) => renderTopicCard(item, rootPrefix)).join("\n");
      }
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
