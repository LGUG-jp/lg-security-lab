import {
  filterQuestions,
  buildSessionQuestions,
  gradeQuestion,
  gradeSession,
  buildRetrySession,
  getManifestGenreCount,
  buildGenreJsonUrl,
} from "./engine.js";
import { createStorageAdapter } from "./storage.js";
import {
  MAX_EXPORT_QUESTIONS,
  buildExportFilename,
  selectQuestionsForExport,
  buildStandaloneHtml,
} from "./exporter.js";

const STANDALONE_PAYLOAD =
  typeof window !== "undefined" && window.__LG_QUIZ_STANDALONE__
    ? window.__LG_QUIZ_STANDALONE__
    : null;
const isStandalone = Boolean(STANDALONE_PAYLOAD);

const storage = isStandalone ? null : createStorageAdapter();
let exporting = false;
let starting = false;

const state = {
  manifest: null,
  allQuestions: [],
  loadedGenres: new Map(),
  genreLoadPromises: new Map(),
  hasManifestCounts: false,
  genreLabels: new Map(),
  audienceLabels: new Map(),
  difficultyLabels: new Map(),
  typeLabels: new Map(),
  history: storage?.load(),
  config: {
    mode: "study",
    audience: "all",
    genres: new Set(),
    difficulty: "all",
    count: 10,
    priority: "weak_first",
  },
  session: null,
  currentIndex: 0,
  answers: {},
  studyChecked: {},
  lastResult: null,
  reviewFilter: "all",
};

const el = {
  srStatus: document.getElementById("sr-status"),
  bankVersionBadge: document.getElementById("bank-version-badge"),
  loading: document.getElementById("app-loading"),
  errorBox: document.getElementById("app-error"),
  errorMessage: document.getElementById("app-error-message"),
  retryLoadBtn: document.getElementById("retry-load-btn"),

  viewSetup: document.getElementById("view-setup"),
  setupHeading: document.getElementById("setup-heading"),
  setupForm: document.getElementById("setup-form"),
  audienceOptions: document.getElementById("audience-options"),
  genreOptions: document.getElementById("genre-options"),
  difficultyOptions: document.getElementById("difficulty-options"),
  selectAllGenresBtn: document.getElementById("select-all-genres-btn"),
  clearAllGenresBtn: document.getElementById("clear-all-genres-btn"),
  poolStatusBar: document.getElementById("pool-status-bar"),
  startQuizBtn: document.getElementById("start-quiz-btn"),
  exportStandaloneBtn: document.getElementById("export-standalone-btn"),
  startExhibitsBtn: document.getElementById("start-exhibits"),
  exportExhibitsBtn: document.getElementById("export-exhibits"),
  exportStatusMsg: document.getElementById("export-status-msg"),

  historyEnabledToggle: document.getElementById("history-enabled-toggle"),
  storageUnavailableMsg: document.getElementById("storage-unavailable-msg"),
  storageErrorMsg: document.getElementById("storage-error-msg"),
  historySummary: document.getElementById("history-summary"),
  clearHistoryBtn: document.getElementById("clear-history-btn"),

  viewRunner: document.getElementById("view-runner"),
  runnerModeBadge: document.getElementById("runner-mode-badge"),
  runnerHeading: document.getElementById("runner-heading"),
  runnerProgress: document.getElementById("runner-progress"),
  abortQuizBtn: document.getElementById("abort-quiz-btn"),
  runnerShortfallBanner: document.getElementById("runner-shortfall-banner"),
  questionNavStrip: document.getElementById("question-nav-strip"),
  questionTags: document.getElementById("question-tags"),
  questionScenario: document.getElementById("question-scenario"),
  questionPrompt: document.getElementById("question-prompt"),
  questionInstruction: document.getElementById("question-instruction"),
  optionsContainer: document.getElementById("options-container"),
  prevQuestionBtn: document.getElementById("prev-question-btn"),
  submitStudyBtn: document.getElementById("submit-study-btn"),
  nextQuestionBtn: document.getElementById("next-question-btn"),
  finishTestBtn: document.getElementById("finish-test-btn"),
  studyFeedback: document.getElementById("study-feedback"),

  viewResult: document.getElementById("view-result"),
  resultHeading: document.getElementById("result-heading"),
  resultMetaLine: document.getElementById("result-meta-line"),
  resultAccuracy: document.getElementById("result-accuracy"),
  resultFraction: document.getElementById("result-fraction"),
  resultUnansweredNote: document.getElementById("result-unanswered-note"),
  resultSaveWarning: document.getElementById("result-save-warning"),
  retryWrongBtn: document.getElementById("retry-wrong-btn"),
  printResultBtn: document.getElementById("print-result-btn"),
  backToSetupBtn: document.getElementById("back-to-setup-btn"),
  genreStatsBody: document.getElementById("genre-stats-body"),
  genreRadar: document.getElementById("genre-radar"),
  filterReviewAll: document.getElementById("filter-review-all"),
  filterReviewWrong: document.getElementById("filter-review-wrong"),
  reviewList: document.getElementById("review-list"),

  confirmDialog: document.getElementById("confirm-dialog"),
  confirmDialogTitle: document.getElementById("confirm-dialog-title"),
  confirmDialogMessage: document.getElementById("confirm-dialog-message"),
  confirmDialogCancel: document.getElementById("confirm-dialog-cancel"),
  confirmDialogOk: document.getElementById("confirm-dialog-ok"),
};

function announce(text) {
  if (!el.srStatus) return;
  el.srStatus.textContent = "";
  window.requestAnimationFrame(() => {
    el.srStatus.textContent = text;
  });
}

function clearNode(node) {
  while (node.firstChild) {
    node.removeChild(node.firstChild);
  }
}

function createEl(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function showConfirmDialog({ title, message, okLabel = "続行する", cancelLabel = "キャンセル" }) {
  return new Promise((resolve) => {
    el.confirmDialogTitle.textContent = title;
    el.confirmDialogMessage.textContent = message;
    el.confirmDialogOk.textContent = okLabel;
    el.confirmDialogCancel.textContent = cancelLabel;

    const cleanup = (result) => {
      el.confirmDialogOk.removeEventListener("click", onOk);
      el.confirmDialogCancel.removeEventListener("click", onCancel);
      el.confirmDialog.removeEventListener("cancel", onCancel);
      if (el.confirmDialog.open) el.confirmDialog.close();
      resolve(result);
    };
    const onOk = () => cleanup(true);
    const onCancel = (ev) => {
      if (ev && ev.type === "cancel") ev.preventDefault();
      cleanup(false);
    };

    el.confirmDialogOk.addEventListener("click", onOk);
    el.confirmDialogCancel.addEventListener("click", onCancel);
    el.confirmDialog.addEventListener("cancel", onCancel);
    el.confirmDialog.showModal();
  });
}

function switchView(viewName, { initial = false } = {}) {
  el.viewSetup.hidden = viewName !== "setup";
  el.viewRunner.hidden = viewName !== "runner";
  el.viewResult.hidden = viewName !== "result";

  const titles = {
    setup: isStandalone ? "受験モードの選択｜理解度テスト｜LG-Security-Lab" : "出題条件の設定｜理解度テスト｜LG-Security-Lab",
    runner: "受験中｜理解度テスト｜LG-Security-Lab",
    result: "テスト結果｜理解度テスト｜LG-Security-Lab",
  };
  document.title = titles[viewName] || "理解度テスト｜LG-Security-Lab";
  if (initial) return;

  const focusTarget =
    viewName === "setup"
      ? el.setupHeading
      : viewName === "runner"
        ? el.runnerHeading
        : el.resultHeading;
  if (focusTarget) {
    focusTarget.focus();
  }
  window.scrollTo({ top: 0, behavior: "auto" });
}

async function fetchJson(url, { cache = "no-store" } = {}) {
  const res = await fetch(url, { cache });
  if (!res.ok) {
    throw new Error(`${url} の取得に失敗しました (HTTP ${res.status})`);
  }
  return res.json();
}

async function fetchText(url) {
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`${url} の取得に失敗しました (HTTP ${res.status})`);
  }
  return res.text();
}

async function ensureGenresLoaded(genreIds) {
  if (isStandalone || !state.manifest) return state.allQuestions;
  const uniqueIds = Array.from(new Set(genreIds));
  const genreById = new Map(state.manifest.genres.map((g) => [g.id, g]));

  const tasks = uniqueIds.map((genreId) => {
    if (state.loadedGenres.has(genreId)) {
      return Promise.resolve(state.loadedGenres.get(genreId));
    }
    if (state.genreLoadPromises.has(genreId)) {
      return state.genreLoadPromises.get(genreId);
    }
    const g = genreById.get(genreId);
    if (!g) return Promise.resolve([]);

    const url = buildGenreJsonUrl(g.file, state.manifest.bank_version);
    const promise = fetchJson(url, { cache: "default" })
      .then((payload) => {
        const approved = (payload.questions || []).filter((q) => q && q.status === "approved");
        state.loadedGenres.set(genreId, approved);
        state.genreLoadPromises.delete(genreId);
        return approved;
      })
      .catch((err) => {
        state.genreLoadPromises.delete(genreId);
        throw err;
      });
    state.genreLoadPromises.set(genreId, promise);
    return promise;
  });

  await Promise.all(tasks);
  return uniqueIds.flatMap((id) => state.loadedGenres.get(id) || []);
}

function getTotalApprovedCount() {
  if (isStandalone) return state.allQuestions.length;
  if (state.hasManifestCounts && state.manifest) {
    return state.manifest.genres.reduce((sum, g) => {
      const c = getManifestGenreCount(g, { audience: "all", difficulty: "all" });
      return sum + (c ?? 0);
    }, 0);
  }
  return state.allQuestions.length;
}

function applyLoadedBank(manifest, approvedQuestions, { hasManifestCounts = false } = {}) {
  state.manifest = manifest;
  state.hasManifestCounts = hasManifestCounts;
  state.genreLabels = new Map(manifest.genres.map((g) => [g.id, g.label]));
  state.audienceLabels = new Map(manifest.audiences.map((a) => [a.id, a.label]));
  state.difficultyLabels = new Map(manifest.difficulties.map((d) => [d.id, d.label]));
  state.typeLabels = new Map(manifest.question_types.map((t) => [t.id, t.label]));
  state.allQuestions = approvedQuestions;

  if (isStandalone && STANDALONE_PAYLOAD.config) {
    const cfg = STANDALONE_PAYLOAD.config;
    state.config.mode = cfg.mode === "test" ? "test" : "study";
    state.config.audience = cfg.audience || "all";
    state.config.difficulty = cfg.difficulty || "all";
    state.config.genres = new Set(Array.isArray(cfg.genres) ? cfg.genres : manifest.genres.map((g) => g.id));
    state.config.count = approvedQuestions.length;
    state.config.priority = "random";
  } else {
    state.config.genres = new Set(manifest.genres.map((g) => g.id));
  }

  const totalCount = getTotalApprovedCount();
  if (el.bankVersionBadge) {
    el.bankVersionBadge.textContent = isStandalone
      ? `問題バンク v${manifest.bank_version}`
      : `問題バンク v${manifest.bank_version}（全${totalCount}問）`;
  }
  el.loading.hidden = true;
  const fileNotice = document.getElementById("file-protocol-notice");
  if (fileNotice) fileNotice.hidden = true;

  if (!isStandalone) {
    renderSetupControls();
    renderHistoryPanel();
  }
  updatePoolStatus();
  switchView("setup", { initial: true });
  announce(`問題データを読み込みました。全${totalCount}問が利用可能です。`);
}

async function loadBank() {
  el.loading.hidden = false;
  el.errorBox.hidden = true;
  try {
    if (isStandalone) {
      const manifest = STANDALONE_PAYLOAD.manifest;
      const approved = (STANDALONE_PAYLOAD.questions || []).filter((q) => q && q.status === "approved");
      if (!manifest || approved.length === 0) {
        throw new Error("配布ファイルに有効な問題データが含まれていません。");
      }
      applyLoadedBank(manifest, approved, { hasManifestCounts: false });
      return;
    }

    const manifest = await fetchJson("data/manifest.json", { cache: "no-store" });
    state.loadedGenres.clear();
    state.genreLoadPromises.clear();
    state.manifest = manifest;

    const hasManifestCounts =
      Array.isArray(manifest.genres) &&
      manifest.genres.length > 0 &&
      manifest.genres.every((g) => getManifestGenreCount(g, { audience: "all", difficulty: "all" }) !== null);

    if (hasManifestCounts) {
      // manifest.json の事前集計 counts を使って初期画面を即時表示（ジャンルJSONは開始・出力時に遅延取得）
      applyLoadedBank(manifest, [], { hasManifestCounts: true });
      return;
    }

    // 旧形式 manifest.json（counts 未定義）のフォールバック：全ジャンルを一括取得
    const questions = await ensureGenresLoaded(manifest.genres.map((g) => g.id));
    applyLoadedBank(manifest, questions, { hasManifestCounts: false });
  } catch (err) {
    el.loading.hidden = true;
    if (!isStandalone && window.location.protocol === "file:") {
      const fileNotice = document.getElementById("file-protocol-notice");
      if (fileNotice) fileNotice.hidden = false;
      return;
    }
    el.errorMessage.textContent =
      err instanceof Error ? err.message : "問題データの読み込み中にエラーが発生しました。";
    el.errorBox.hidden = false;
  }
}

function renderRadioPills(container, name, items, selectedValue, onChange) {
  clearNode(container);
  for (const item of items) {
    const id = `${name}-${item.id}`;
    const label = createEl("label", "pill-choice");
    label.setAttribute("for", id);
    const input = document.createElement("input");
    input.type = "radio";
    input.id = id;
    input.name = name;
    input.value = item.id;
    input.checked = item.id === selectedValue;
    input.addEventListener("change", () => {
      if (input.checked) onChange(item.id);
    });
    label.appendChild(input);
    label.appendChild(createEl("span", "", item.label));
    container.appendChild(label);
  }
}

function renderSetupControls() {
  const audienceItems = [
    { id: "all", label: "すべて" },
    ...state.manifest.audiences.map((a) => ({ id: a.id, label: a.label })),
  ];
  renderRadioPills(el.audienceOptions, "audience", audienceItems, state.config.audience, (val) => {
    state.config.audience = val;
    renderGenreCheckboxes();
    updatePoolStatus();
  });

  const difficultyItems = [
    { id: "all", label: "すべて" },
    ...state.manifest.difficulties.map((d) => ({ id: d.id, label: d.label })),
  ];
  renderRadioPills(el.difficultyOptions, "difficulty", difficultyItems, state.config.difficulty, (val) => {
    state.config.difficulty = val;
    renderGenreCheckboxes();
    updatePoolStatus();
  });

  renderGenreCheckboxes();
}

function getGenreMatchingCount(genreEntry) {
  if (isStandalone || state.loadedGenres.has(genreEntry.id)) {
    const source = isStandalone ? state.allQuestions : state.loadedGenres.get(genreEntry.id) || [];
    return filterQuestions(source, {
      audience: state.config.audience,
      genres: [genreEntry.id],
      difficulty: state.config.difficulty,
    }).length;
  }
  const fromManifest = getManifestGenreCount(genreEntry, {
    audience: state.config.audience,
    difficulty: state.config.difficulty,
  });
  return fromManifest ?? 0;
}

function renderGenreCheckboxes() {
  clearNode(el.genreOptions);
  for (const g of state.manifest.genres) {
    const matchingCount = getGenreMatchingCount(g);

    const id = `genre-${g.id}`;
    const label = createEl("label", "genre-item");
    label.setAttribute("for", id);

    const input = document.createElement("input");
    input.type = "checkbox";
    input.id = id;
    input.name = "genres";
    input.value = g.id;
    input.checked = state.config.genres.has(g.id);
    input.addEventListener("change", () => {
      if (input.checked) state.config.genres.add(g.id);
      else state.config.genres.delete(g.id);
      updatePoolStatus();
    });

    const body = createEl("span", "genre-item-body");
    const head = createEl("span", "genre-item-head");
    head.appendChild(createEl("span", "", g.label));
    head.appendChild(createEl("span", "genre-count-badge tabular", `${matchingCount}問`));
    body.appendChild(head);
    if (g.description) {
      body.appendChild(createEl("span", "genre-desc", g.description));
    }

    label.appendChild(input);
    label.appendChild(body);
    el.genreOptions.appendChild(label);
  }
}

function getCurrentMatchingCount() {
  if (!state.manifest) return 0;
  let total = 0;
  for (const g of state.manifest.genres) {
    if (state.config.genres.has(g.id)) {
      total += getGenreMatchingCount(g);
    }
  }
  return total;
}

function updatePoolStatus() {
  if (!el.poolStatusBar) return;
  el.poolStatusBar.classList.remove("is-warn", "is-error");

  const matchingCount = getCurrentMatchingCount();
  const count = state.config.count;

  if (state.config.genres.size === 0) {
    el.poolStatusBar.textContent = "ジャンルを1つ以上選択してください。";
    el.poolStatusBar.classList.add("is-error");
    el.startQuizBtn.disabled = true;
    if (el.exportStandaloneBtn) el.exportStandaloneBtn.disabled = true;
    return;
  }
  if (matchingCount === 0) {
    el.poolStatusBar.textContent = "現在の条件に一致する問題がありません。対象者・難易度・ジャンルを広げてください。";
    el.poolStatusBar.classList.add("is-error");
    el.startQuizBtn.disabled = true;
    if (el.exportStandaloneBtn) el.exportStandaloneBtn.disabled = true;
    return;
  }
  el.startQuizBtn.disabled = starting;
  if (el.exportStandaloneBtn) el.exportStandaloneBtn.disabled = exporting;
  if (matchingCount < count) {
    el.poolStatusBar.textContent = `条件に一致する問題は ${matchingCount} 問です（希望 ${count} 問より少ないため、最大 ${matchingCount} 問で出題・出力します）。`;
    el.poolStatusBar.classList.add("is-warn");
  } else {
    el.poolStatusBar.textContent = `条件に一致する問題：${matchingCount} 問中 ${count} 問を出題・出力します。`;
  }
}

function renderHistoryPanel() {
  if (isStandalone || !el.historyEnabledToggle || !el.historySummary) return;
  state.history = storage.load();
  const available = state.history.available;
  el.historyEnabledToggle.checked = Boolean(state.history.enabled);
  el.historyEnabledToggle.disabled = !available;
  el.storageUnavailableMsg.hidden = available;

  clearNode(el.historySummary);
  const hasData = state.history.totals.sessions > 0;
  el.clearHistoryBtn.hidden = !available || !hasData;

  if (!hasData) {
    el.historySummary.appendChild(
      createEl(
        "p",
        "history-note",
        state.history.enabled
          ? "まだ受験履歴はありません。テストを完了するとここに記録されます。"
          : "履歴保存はオフです。必要に応じて上のチェックで有効化できます。"
      )
    );
    return;
  }

  const acc =
    state.history.totals.answered > 0
      ? Math.round((state.history.totals.correct / state.history.totals.answered) * 100)
      : 0;

  const kpiGrid = createEl("div", "history-kpi-grid");
  const kpi1 = createEl("div", "history-kpi");
  kpi1.appendChild(createEl("span", "history-kpi-label", "累計受験回数"));
  kpi1.appendChild(createEl("span", "history-kpi-val tabular", `${state.history.totals.sessions}回`));

  const kpi2 = createEl("div", "history-kpi");
  kpi2.appendChild(createEl("span", "history-kpi-label", "累計正答率"));
  kpi2.appendChild(createEl("span", "history-kpi-val tabular", `${acc}%`));

  kpiGrid.appendChild(kpi1);
  kpiGrid.appendChild(kpi2);
  el.historySummary.appendChild(kpiGrid);

  const genreList = createEl("ul", "history-genre-list");
  for (const g of state.manifest.genres) {
    const stats = state.history.byGenre[g.id];
    if (!stats || stats.answered === 0) continue;
    const gAcc = Math.round((stats.correct / stats.answered) * 100);
    const li = document.createElement("li");
    li.appendChild(createEl("span", "", g.label));
    li.appendChild(createEl("span", "tabular", `${stats.correct}/${stats.answered} (${gAcc}%)`));
    genreList.appendChild(li);
  }
  if (genreList.children.length > 0) {
    el.historySummary.appendChild(genreList);
  }
}

function startSession(sessionObj, { mode, audience } = state.config) {
  state.session = { ...sessionObj, mode, audience };
  state.currentIndex = 0;
  state.answers = {};
  state.studyChecked = {};
  state.lastResult = null;

  el.runnerModeBadge.textContent = state.session.mode === "study" ? "学習モード" : "テストモード";
  if (sessionObj.shortfall) {
    el.runnerShortfallBanner.textContent = `条件に一致する問題が ${sessionObj.actualCount} 問のため、指定（${sessionObj.requestedCount} 問）から調整して ${sessionObj.actualCount} 問を出題しています。`;
    el.runnerShortfallBanner.hidden = false;
  } else if (sessionObj.isRetry) {
    el.runnerShortfallBanner.textContent = `誤答・未回答だった ${sessionObj.actualCount} 問のみを再出題しています。`;
    el.runnerShortfallBanner.hidden = false;
  } else {
    el.runnerShortfallBanner.hidden = true;
  }

  switchView("runner");
  renderCurrentQuestion();
  announce(`テストを開始しました。全${sessionObj.actualCount}問です。`);
}

function renderQuestionNavStrip() {
  if (!state.session || state.session.mode !== "test") {
    el.questionNavStrip.hidden = true;
    return;
  }
  el.questionNavStrip.hidden = false;
  clearNode(el.questionNavStrip);

  state.session.questions.forEach((q, idx) => {
    const btn = createEl("button", "q-nav-btn tabular", String(idx + 1));
    btn.type = "button";
    const answered = Array.isArray(state.answers[q.id]) && state.answers[q.id].length > 0;
    if (answered) btn.classList.add("is-answered");
    if (idx === state.currentIndex) btn.setAttribute("aria-current", "step");
    btn.setAttribute(
      "aria-label",
      `第${idx + 1}問（${answered ? "回答済み" : "未回答"}）`
    );
    btn.addEventListener("click", () => {
      state.currentIndex = idx;
      renderCurrentQuestion();
    });
    el.questionNavStrip.appendChild(btn);
  });
}

function renderRelatedMaterials(materials) {
  if (!Array.isArray(materials) || materials.length === 0) return null;
  if (isStandalone) {
    const container = createEl("div", "related-offline-wrap");
    const wrap = createEl("div", "related-links");
    for (const m of materials) {
      wrap.appendChild(createEl("span", "related-material-text", `関連資料：${m.label}`));
    }
    container.appendChild(wrap);
    container.appendChild(
      createEl(
        "p",
        "related-offline-note",
        "※オフライン配布版のため相対リンクを省略しています（詳細はLG-Security-Labポータルをご参照ください）。"
      )
    );
    return container;
  }
  const wrap = createEl("div", "related-links");
  for (const m of materials) {
    const a = createEl("a", "related-link", `${m.label} ↗`);
    a.href = m.href;
    a.target = "_blank";
    a.rel = "noopener";
    wrap.appendChild(a);
  }
  return wrap;
}

// アイコンは装飾専用。資料の文字列は常にテキストとして挿入する。
function exhibitIcon(name) {
  const paths = {
    mail: "M2 5h20v14H2z M2 6l10 8L22 6",
    clip: "M21 11L11 21a6 6 0 0 1-8-9L13 2a4 4 0 0 1 6 6L9 18a2 2 0 0 1-3-3l10-10",
    pc: "M2 3h20v14H2z M12 17v4 M7 21h10 M2 14h20",
    server: "M2 3h20v7H2z M2 14h20v7H2z M6 6.5h1 M6 17.5h1 M13 6.5h5 M13 17.5h5",
    book: "M4 3h16v18H4z M8 3v18 M11 8h6 M11 12h4"
  };
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(svg.namespaceURI, "path");
  path.setAttribute("d", paths[name]);
  svg.appendChild(path);
  return svg;
}

function renderMail(sheet, rows) {
  const fields = createEl("div", "draft-fields");
  for (const [key, value] of rows) {
    const line = createEl("div", "draft-line");
    if (key === "本文") {
      line.classList.add("draft-message");
      line.textContent = value;
    } else if (key === "添付") {
      line.classList.add("draft-file");
      line.append(exhibitIcon("clip"), createEl("span", "sr-only", key), value);
    } else {
      line.append(createEl("span", "draft-label", key), createEl("span", "", value));
    }
    fields.appendChild(line);
  }
  sheet.appendChild(fields);
}

function renderNetwork(sheet, rows) {
  const sources = [...new Set(rows.map(r => r[0]))];
  const targets = [...new Set(rows.map(r => r[1]))];
  const map = createEl("div", "route-map");
  map.setAttribute("aria-hidden", "true");
  function nodes(labels, icon) {
    const group = createEl("div", "route-nodes");
    for (const label of labels) {
      const node = createEl("div", "route-node");
      node.append(exhibitIcon(icon), label);
      group.appendChild(node);
    }
    return group;
  }
  const links = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  links.setAttribute("viewBox", "0 0 300 72");
  links.setAttribute("preserveAspectRatio", "none");
  const center = (labels, label) => 300 * (labels.indexOf(label) + .5) / labels.length;
  for (const [source, target] of rows) {
    const x = center(sources, source);
    // 同じサーバーに向かう矢印の先端を、接続元の並び順に分ける。
    const incoming = sources.filter(s => rows.some(([a, b]) => a === s && b === target));
    const offset = (incoming.indexOf(source) + .5) / incoming.length - .5;
    const y = center(targets, target) + offset * 180 / targets.length;
    const line = document.createElementNS(links.namespaceURI, "path");
    line.setAttribute("d", `M${x} 0 C${x} 36 ${y} 36 ${y} 63 V69 m-5 -6 5 6 5 -6`);
    links.appendChild(line);
  }
  map.append(nodes(sources, "pc"), links, nodes(targets, "server"));
  const legend = createEl("div", "route-legend");
  for (const source of sources) {
    const allowed = rows.filter(r => r[0] === source).map(r => r[1]);
    legend.appendChild(createEl("div", "", source + " から " + allowed.join("・") + " へ"));
  }
  sheet.append(map, legend);
}

function renderQuote(sheet, rows) {
  const list = createEl("table", "estimate-items");
  const header = list.createTHead().insertRow();
  for (const label of ["作業内訳", "金額"]) {
    const column = createEl("th", "", label);
    column.scope = "col";
    header.appendChild(column);
  }
  const body = list.createTBody();
  for (const [label, value] of rows) {
    if (label === "発行情報") {
      const meta = createEl("div", "estimate-meta");
      for (const part of value.split("\n")) meta.appendChild(createEl("span", "", part));
      sheet.appendChild(meta);
    } else if (label === "条件") {
      sheet.appendChild(createEl("div", "estimate-note", value));
    } else {
      const line = body.insertRow();
      if (label === "合計") line.classList.add("estimate-total");
      const item = createEl("th", "", label);
      item.scope = "row";
      line.append(item, createEl("td", "", value));
    }
  }
  sheet.insertBefore(list, sheet.querySelector(".estimate-note"));
}

function renderContract(sheet, rows) {
  for (const [label, value] of rows) {
    const section = createEl("div", label === "今年度の利用残数" ? "usage-slip" : "contract-clause");
    section.append(createEl("strong", "", label), value);
    sheet.appendChild(section);
  }
}

function renderExhibit({ kind, title, rows }) {
  const sheet = createEl("figure", "exhibit exhibit-" + kind);
  const heading = createEl("figcaption", "", title);
  if (kind === "mail" || kind === "table") heading.prepend(exhibitIcon(kind === "mail" ? "mail" : "book"));
  sheet.appendChild(heading);
  if (kind === "network") renderNetwork(sheet, rows);
  else if (kind === "mail") renderMail(sheet, rows);
  else if (kind === "quote") renderQuote(sheet, rows);
  else if (kind === "contract") renderContract(sheet, rows);
  else {
    const table = createEl("table");
    table.setAttribute("aria-label", title);
    const body = table.createTBody();
    for (const [label, value] of rows) {
      const row = body.insertRow();
      const heading = createEl("th", "", label);
      heading.scope = "row";
      row.append(heading, createEl("td", "", value));
    }
    sheet.appendChild(table);
  }
  return sheet;
}

function renderScenario(container, question) {
  clearNode(container);
  container.append(
    createEl("span", "scenario-label", question.exhibits ? "ケース設定・資料は架空です" : "ケース設定"),
    createEl("span", "", question.scenario)
  );
  if (!question.exhibits) return;
  const group = createEl("div", "exhibit-group");
  for (const exhibit of question.exhibits) group.appendChild(renderExhibit(exhibit));
  container.appendChild(group);
}

function appendExplanation(parent, question) {
  const diagram = question.diagram;
  if (diagram) {
    const figure = createEl("figure", `quiz-diagram diagram-${diagram.kind}`);
    const caption = createEl("figcaption", `symbol-${diagram.icon}`, diagram.title);
    const ordered = diagram.kind === "flow" || diagram.kind === "timeline";
    const items = createEl(ordered ? "ol" : "ul");
    for (const [label, detail] of diagram.items) {
      const item = createEl("li");
      item.append(createEl("strong", "", label), createEl("span", "", detail));
      items.appendChild(item);
    }
    figure.append(caption, items);
    parent.appendChild(figure);
  }
  parent.appendChild(createEl("p", "feedback-explanation", question.explanation));
}

function appendRationales(parent, question) {
  const rationales = question.displayOptions.filter((o) => o.rationale);
  if (rationales.length > 0) {
    const ul = createEl("ul", "rationale-list");
    for (const opt of rationales) {
      const li = document.createElement("li");
      const isCorrectOpt = question.correct_option_ids.includes(opt.id);
      const prefix = isCorrectOpt ? "【正解】" : "【誤答】";
      li.textContent = `${prefix}${opt.text} — ${opt.rationale}`;
      ul.appendChild(li);
    }
    parent.appendChild(ul);
  }
}

function renderStudyFeedback(question, grade) {
  el.studyFeedback.hidden = false;
  el.studyFeedback.className = `feedback-panel ${grade.isCorrect ? "is-ok" : "is-ng"}`;
  clearNode(el.studyFeedback);

  const verdictText = grade.isCorrect ? "正解です" : "不正解です";
  el.studyFeedback.appendChild(createEl("p", "feedback-verdict", verdictText));
  appendExplanation(el.studyFeedback, question);

  appendRationales(el.studyFeedback, question);

  if (question.source) {
    el.studyFeedback.appendChild(
      createEl(
        "p",
        "source-meta",
        `根拠資料：${question.source.title}（${question.source.section}／確認日 ${question.source.checked_at}）`
      )
    );
  }

  const relNode = renderRelatedMaterials(question.related_materials);
  if (relNode) el.studyFeedback.appendChild(relNode);
}

function renderCurrentQuestion() {
  const total = state.session.questions.length;
  const idx = state.currentIndex;
  const q = state.session.questions[idx];
  const isStudy = state.session.mode === "study";
  const isChecked = isStudy && Boolean(state.studyChecked[q.id]);
  const isMulti = q.type === "multi_choice";
  const currentSelected = new Set(state.answers[q.id] || []);

  el.runnerHeading.textContent = `第 ${idx + 1} 問 / 全 ${total} 問`;
  el.runnerProgress.max = total;
  el.runnerProgress.value = idx + 1;

  renderQuestionNavStrip();

  clearNode(el.questionTags);
  el.questionTags.appendChild(createEl("span", "meta-pill", state.genreLabels.get(q.genre) || q.genre));
  el.questionTags.appendChild(createEl("span", "meta-pill", state.difficultyLabels.get(q.difficulty) || q.difficulty));
  el.questionTags.appendChild(createEl("span", "meta-pill", state.typeLabels.get(q.type) || q.type));

  if (q.scenario) {
    renderScenario(el.questionScenario, q);
    el.questionScenario.hidden = false;
  } else {
    el.questionScenario.hidden = true;
  }

  // 資料を探す目的を先に示す。通常のケース問題では状況説明を先に戻す。
  el.questionScenario.insertAdjacentElement(q.exhibits ? "beforebegin" : "afterend", el.questionPrompt);
  el.questionPrompt.textContent = q.prompt;
  el.questionInstruction.textContent = isMulti
    ? "当てはまるものをすべて選んでください"
    : "１つ選んでください";

  clearNode(el.optionsContainer);
  for (const opt of q.displayOptions) {
    const inputId = `opt-${q.id}-${opt.id}`;
    const row = createEl("label", "option-row");
    row.setAttribute("for", inputId);

    if (isChecked) {
      row.classList.add("is-locked");
      if (q.correct_option_ids.includes(opt.id)) {
        row.classList.add("is-correct-choice");
      } else if (currentSelected.has(opt.id)) {
        row.classList.add("is-wrong-choice");
      }
    }

    const input = document.createElement("input");
    input.type = isMulti ? "checkbox" : "radio";
    input.name = `answer-${q.id}`;
    input.id = inputId;
    input.value = opt.id;
    input.checked = currentSelected.has(opt.id);
    input.disabled = isChecked;

    input.addEventListener("change", () => {
      if (isMulti) {
        const nextSet = new Set(state.answers[q.id] || []);
        if (input.checked) nextSet.add(opt.id);
        else nextSet.delete(opt.id);
        state.answers[q.id] = Array.from(nextSet);
      } else {
        state.answers[q.id] = [opt.id];
      }
      if (isStudy) {
        el.submitStudyBtn.disabled = (state.answers[q.id] || []).length === 0;
      } else {
        renderQuestionNavStrip();
      }
    });

    row.appendChild(input);
    row.appendChild(createEl("span", "option-text", opt.text));
    el.optionsContainer.appendChild(row);
  }

  if (isStudy) {
    el.prevQuestionBtn.hidden = true;
    el.finishTestBtn.hidden = true;
    if (isChecked) {
      el.submitStudyBtn.hidden = true;
      el.nextQuestionBtn.hidden = false;
      el.nextQuestionBtn.textContent = idx + 1 < total ? "次の問題 →" : "結果を見る →";
      renderStudyFeedback(q, state.studyChecked[q.id]);
    } else {
      el.submitStudyBtn.hidden = false;
      el.submitStudyBtn.disabled = currentSelected.size === 0;
      el.nextQuestionBtn.hidden = true;
      el.studyFeedback.hidden = true;
    }
  } else {
    el.submitStudyBtn.hidden = true;
    el.studyFeedback.hidden = true;
    el.prevQuestionBtn.hidden = idx === 0;
    const isLast = idx + 1 === total;
    el.nextQuestionBtn.hidden = isLast;
    el.nextQuestionBtn.textContent = "次の問題 →";
    el.finishTestBtn.hidden = false;
    el.finishTestBtn.classList.toggle("btn-primary", isLast);
    el.finishTestBtn.classList.toggle("btn-outline", !isLast);
    el.finishTestBtn.textContent = isLast ? "採点して結果を見る" : "途中で採点する";
  }
}

function finalizeSession() {
  const graded = gradeSession(state.session.questions, state.answers);
  state.lastResult = graded;
  state.reviewFilter = "all";

  let saveFailed = false;
  if (state.history?.enabled) {
    const rec = storage.recordSession(graded, {
      mode: state.session.mode,
      audience: state.session.audience,
      bankVersion: state.manifest.bank_version,
    });
    state.history = { ...rec.state, available: storage.isAvailable() };
    saveFailed = !rec.recorded;
  }

  renderResults({ saveFailed });
  switchView("result");
  const saveNote = saveFailed ? "なお、今回の学習履歴はブラウザに保存できませんでした。" : "";
  announce(`採点が完了しました。${graded.total}問中${graded.correctCount}問正解、正答率${graded.accuracy}パーセントです。${saveNote}`);
}

function renderResults({ saveFailed = false } = {}) {
  const res = state.lastResult;
  const nowStr = new Date().toLocaleString("ja-JP", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
  const modeLabel = state.session && state.session.mode === "study" ? "学習モード" : "テストモード";
  const { audience } = state.session;
  const audLabel = audience === "all" ? "全対象者" : state.audienceLabels.get(audience) || audience;
  el.resultMetaLine.textContent = `${modeLabel} ／ 対象：${audLabel} ／ 実施：${nowStr} ／ 問題バンク v${state.manifest.bank_version}`;
  el.resultAccuracy.textContent = `${res.accuracy}%`;
  el.resultFraction.textContent = `${res.correctCount} / ${res.total} 問正解`;

  if (res.unansweredCount > 0) {
    el.resultUnansweredNote.textContent = `未回答の問題が ${res.unansweredCount} 問含まれています（不正解として集計）。`;
    el.resultUnansweredNote.hidden = false;
  } else {
    el.resultUnansweredNote.hidden = true;
  }

  if (saveFailed) {
    el.resultSaveWarning.textContent = "今回の学習履歴は保存できませんでした（ブラウザの容量超過または保存制限の可能性があります）。結果の閲覧・印刷や再出題はそのまま利用できます。";
    el.resultSaveWarning.hidden = false;
  } else {
    el.resultSaveWarning.textContent = "";
    el.resultSaveWarning.hidden = true;
  }

  if (res.wrongQuestions.length > 0) {
    el.retryWrongBtn.hidden = false;
    el.retryWrongBtn.textContent = `誤答のみ再出題する（${res.wrongQuestions.length}問）`;
  } else {
    el.retryWrongBtn.hidden = true;
  }

  // 表も図も gradeSession の今回の集計結果のみを使用する。
  const genreRows = state.manifest.genres.map(({ id, label }) => ({
    id, label, stats: res.byGenre[id] || null,
  }));
  clearNode(el.genreStatsBody);
  for (const { id, label, stats } of genreRows) {
    const tr = document.createElement("tr");
    tr.dataset.genreId = id;
    const th = createEl("th", "", label);
    th.scope = "row";
    tr.appendChild(th);
    tr.appendChild(createEl("td", "num", stats ? String(stats.correct) : "—"));
    tr.appendChild(createEl("td", "num", stats ? String(stats.total) : "0"));
    tr.appendChild(createEl("td", "num", stats ? stats.accuracy + "%" : "未測定"));
    el.genreStatsBody.appendChild(tr);
  }
  renderGenreRadar(genreRows);
  renderReviewList();
}

function renderGenreRadar(rows) {
  if (!el.genreRadar) return;
  clearNode(el.genreRadar);
  // 現行の4ジャンルを対象とする。ジャンル構成が変わっても表はすべて表示する。
  el.genreRadar.hidden = rows.length !== 4;
  if (el.genreRadar.hidden) return;

  const ns = "http://www.w3.org/2000/svg";
  const add = (parent, tag, attrs, value) => {
    const node = document.createElementNS(ns, tag);
    for (const [key, val] of Object.entries(attrs)) node.setAttribute(key, String(val));
    if (value !== undefined) node.textContent = value;
    parent.appendChild(node);
    return node;
  };

  // SVG は図の直後の同一データの表により読み上げを代替する。
  const svg = add(el.genreRadar, "svg", {
    class: "genre-radar-svg", viewBox: "0 0 560 420",
    "aria-hidden": "true", focusable: "false",
  });
  const cx = 280;
  const cy = 210;
  const radius = 116;
  const directions = [[0, -1], [1, 0], [0, 1], [-1, 0]];
  const point = (i, ratio) => [
    cx + directions[i][0] * radius * ratio,
    cy + directions[i][1] * radius * ratio,
  ];
  const polygon = (ratios) => ratios.map((ratio, i) => point(i, ratio).join(",")).join(" ");

  for (const ratio of [0.25, 0.5, 0.75, 1]) {
    add(svg, "polygon", { class: "radar-grid", points: polygon(rows.map(() => ratio)) });
  }
  for (let i = 0; i < rows.length; i += 1) {
    const [x2, y2] = point(i, 1);
    add(svg, "line", { class: "radar-grid", x1: cx, y1: cy, x2, y2 });
  }
  for (const rate of [25, 50, 75, 100]) {
    const [x, y] = point(0, rate / 100);
    add(svg, "text", { class: "radar-tick", x: x + 6, y: y - 3 }, rate + "%");
  }
  add(svg, "text", { class: "radar-tick", x: cx + 6, y: cy + 15 }, "0%");

  // 全4軸が測定済みの場合だけ領域を描画。部分受験は実測点のみとし、
  // 未測定を0点として扱った面積や補間線を表示しない。
  if (rows.every(({ stats }) => stats !== null)) {
    add(svg, "polygon", {
      class: "radar-score-area",
      points: polygon(rows.map(({ stats }) => stats.accuracy / 100)),
    });
  }
  const labelPositions = [
    { x: 280, y: 20, anchor: "middle" },
    { x: 416, y: 168, anchor: "start" },
    { x: 280, y: 354, anchor: "middle" },
    { x: 144, y: 168, anchor: "end" },
  ];
  rows.forEach(({ id, label, stats }, i) => {
    if (stats) {
      const [x, y] = point(i, stats.accuracy / 100);
      add(svg, "circle", {
        class: "radar-point", cx: x, cy: y, r: 5, "data-genre-id": id,
        "data-accuracy": stats.accuracy,
      });
    }
    const { x, y, anchor } = labelPositions[i];
    const side = i === 1 || i === 3;
    // 左右は「・」で改行して、正式ジャンル名を省略せず表示する。
    const parts = side ? label.split("・") : [label];
    parts.forEach((part, j) => {
      const text = j < parts.length - 1 ? part + "・" : part;
      const attrs = { class: "radar-axis-name", x, y: y + j * 28, "text-anchor": anchor };
      if (side && Array.from(text).length > 7) {
        attrs.textLength = 132;
        attrs.lengthAdjust = "spacingAndGlyphs";
      }
      add(svg, "text", attrs, text);
    });
    add(svg, "text", {
      class: stats ? "radar-axis-value" : "radar-axis-value is-unmeasured",
      x, y: y + parts.length * 28 + 5, "text-anchor": anchor,
      "data-genre-id": id,
    }, stats ? stats.accuracy + "%" : "未測定");
  });
  el.genreRadar.appendChild(createEl("p", "radar-caption",
    "今回の正答率（中心0％・外周100％）。未測定の軸には点を描きません。"));
}

function renderReviewList() {
  clearNode(el.reviewList);
  const items = state.lastResult.items.filter((item) =>
    state.reviewFilter === "wrong" ? !item.isCorrect : true
  );

  el.filterReviewAll.setAttribute("aria-pressed", state.reviewFilter === "all" ? "true" : "false");
  el.filterReviewWrong.setAttribute("aria-pressed", state.reviewFilter === "wrong" ? "true" : "false");

  if (items.length === 0) {
    el.reviewList.appendChild(createEl("p", "card", "該当する問題はありません（全問正解です）。"));
    return;
  }

  items.forEach((item) => {
    const q = item.question;
    const origIdx = state.lastResult.items.indexOf(item) + 1;
    const card = createEl("article", `card review-item ${item.isCorrect ? "is-ok" : "is-ng"}`);

    const head = createEl("div", "review-item-head");
    const statusClass = item.isCorrect ? "is-ok" : item.unanswered ? "is-unanswered" : "is-ng";
    const statusText = item.isCorrect ? "正解" : item.unanswered ? "未回答（不正解）" : "不正解";
    head.appendChild(createEl("strong", "tabular", `第 ${origIdx} 問（${state.genreLabels.get(q.genre) || q.genre}）`));
    head.appendChild(createEl("span", `status-badge ${statusClass}`, statusText));
    card.appendChild(head);

    const prompt = createEl("p", "question-prompt", q.prompt);
    if (q.exhibits) card.appendChild(prompt);
    if (q.scenario) {
      const sc = createEl("div", "scenario-box");
      renderScenario(sc, q);
      card.appendChild(sc);
    }

    if (!q.exhibits) card.appendChild(prompt);

    const optMap = new Map(q.options.map((o) => [o.id, o.text]));
    const userText =
      item.selectedIds.length > 0
        ? item.selectedIds.map((id) => optMap.get(id) || id).join(" ／ ")
        : "（未回答）";
    const correctText = item.correctIds.map((id) => optMap.get(id) || id).join(" ／ ");

    const cmp = createEl("div", "review-answer-compare");
    cmp.appendChild(createEl("div", "", `あなたの回答：${userText}`));
    cmp.appendChild(createEl("div", "", `正解：${correctText}`));
    card.appendChild(cmp);

    appendExplanation(card, q);
    if (q.exhibits) appendRationales(card, q);

    if (q.source) {
      card.appendChild(
        createEl(
          "p",
          "source-meta",
          `根拠資料：${q.source.title}（${q.source.section}／確認日 ${q.source.checked_at}）`
        )
      );
    }

    const relNode = renderRelatedMaterials(q.related_materials);
    if (relNode) card.appendChild(relNode);

    el.reviewList.appendChild(card);
  });
}

// 資料付きの練習では設定画面の条件を上書きせず、今回だけ全分野から選ぶ。
function selectionConfig(exhibitsOnly) {
  if (exhibitsOnly) {
    return { audience: "all", difficulty: "all", genres: state.manifest.genres.map(g => g.id) };
  }
  return { ...state.config, genres: Array.from(state.config.genres) };
}

function selectPool(questions, config, exhibitsOnly) {
  const filtered = filterQuestions(questions, config);
  return exhibitsOnly ? filtered.filter(q => q.exhibits?.length) : filtered;
}

async function handleExportStandalone(exhibitsOnly = false) {
  if (isStandalone || exporting || !el.exportStandaloneBtn) return;
  if (!exhibitsOnly && getCurrentMatchingCount() === 0) return;
  const { mode } = state.config;
  const config = selectionConfig(exhibitsOnly);
  const { audience, difficulty, genres } = config;
  exporting = true;
  if (el.exportExhibitsBtn) el.exportExhibitsBtn.disabled = true;

  el.exportStandaloneBtn.disabled = true;
  if (el.exportStatusMsg) {
    el.exportStatusMsg.hidden = false;
    el.exportStatusMsg.classList.remove("is-error");
    el.exportStatusMsg.textContent = "選択ジャンルの問題を取得し、配布用単一HTMLを生成しています…";
  }

  try {
    const [loadedQuestions, cssText, engineCode, appCode] = await Promise.all([
      ensureGenresLoaded(genres),
      fetchText("quiz.css"),
      fetchText("js/engine.js"),
      fetchText("js/app.js"),
    ]);

    const pool = selectPool(loadedQuestions, config, exhibitsOnly);
    const count = exhibitsOnly ? Math.min(pool.length, MAX_EXPORT_QUESTIONS) : config.count;
    if (pool.length === 0) {
      throw new Error("現在の条件に一致する問題がありません。");
    }

    const selection = selectQuestionsForExport(pool, {
      count,
      maxCount: MAX_EXPORT_QUESTIONS,
    });
    const now = new Date();
    const html = buildStandaloneHtml({
      manifest: state.manifest,
      questions: selection.questions,
      config: {
        mode, audience, genres, difficulty,
        requestedCount: selection.requestedCount,
        poolCount: selection.poolCount,
        shortfall: selection.shortfall,
      },
      cssText,
      engineCode,
      appCode,
      exportedAt: now,
    });

    const filename = buildExportFilename(now);
    const blob = new Blob([html], { type: "text/html;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);

    const shortfallNote = selection.shortfall
      ? `（条件一致 ${selection.actualCount} 問で出力）`
      : "";
    const msg = `配布用単一HTML「${filename}」（${selection.actualCount}問）を出力しました${shortfallNote}。`;
    if (el.exportStatusMsg) {
      el.exportStatusMsg.textContent = msg;
      el.exportStatusMsg.classList.remove("is-error");
      el.exportStatusMsg.hidden = false;
    }
    announce(msg);
  } catch (err) {
    const errText =
      err instanceof Error ? err.message : "配布用単一HTMLの生成中にエラーが発生しました。";
    if (el.exportStatusMsg) {
      el.exportStatusMsg.textContent = `出力に失敗しました：${errText}`;
      el.exportStatusMsg.classList.add("is-error");
      el.exportStatusMsg.hidden = false;
    }
    announce(`配布用単一HTMLの出力に失敗しました。${errText}`);
  } finally {
    exporting = false;
    if (el.exportExhibitsBtn) el.exportExhibitsBtn.disabled = false;
    updatePoolStatus();
  }
}

// Event Bindings
el.setupForm.addEventListener("change", (ev) => {
  const target = ev.target;
  if (!(target instanceof HTMLInputElement)) return;
  if (target.name === "mode") state.config.mode = target.value;
  if (target.name === "count") {
    state.config.count = Number(target.value) || 10;
    updatePoolStatus();
  }
  if (target.name === "priority") state.config.priority = target.value;
});

if (el.selectAllGenresBtn) {
  el.selectAllGenresBtn.addEventListener("click", () => {
    state.config.genres = new Set(state.manifest.genres.map((g) => g.id));
    renderGenreCheckboxes();
    updatePoolStatus();
  });
}

if (el.clearAllGenresBtn) {
  el.clearAllGenresBtn.addEventListener("click", () => {
    state.config.genres.clear();
    renderGenreCheckboxes();
    updatePoolStatus();
  });
}

if (!isStandalone) {
  el.exportExhibitsBtn?.addEventListener("click", () => handleExportStandalone(true));
}

if (el.exportStandaloneBtn && !isStandalone) {
  el.exportStandaloneBtn.addEventListener("click", () => {
    handleExportStandalone();
  });
}

el.setupForm.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  if (isStandalone) {
    const sessionObj = buildSessionQuestions(state.allQuestions, {
      count: state.allQuestions.length,
      priorityMode: "random",
      history: null,
    });
    startSession(sessionObj);
    return;
  }
  const exhibitsOnly = ev.submitter?.id === "start-exhibits";
  if (starting || (!exhibitsOnly && getCurrentMatchingCount() === 0)) return;
  const { mode, priority } = state.config;
  const config = selectionConfig(exhibitsOnly);
  const { audience, genres } = config;
  starting = true;
  if (el.startExhibitsBtn) el.startExhibitsBtn.disabled = true;
  el.startQuizBtn.disabled = true;
  if (el.poolStatusBar) {
    el.poolStatusBar.classList.remove("is-warn", "is-error");
    el.poolStatusBar.textContent = "選択ジャンルの問題データを読み込んでいます…";
  }

  try {
    const loadedQuestions = await ensureGenresLoaded(genres);
    const pool = selectPool(loadedQuestions, config, exhibitsOnly);
    const count = exhibitsOnly ? Math.min(pool.length, MAX_EXPORT_QUESTIONS) : config.count;
    if (pool.length === 0) {
      if (exhibitsOnly) throw new Error("資料付きの問題がありません。");
      updatePoolStatus();
      return;
    }
    const sessionObj = buildSessionQuestions(pool, {
      count,
      priorityMode: priority,
      history: state.history?.enabled ? state.history : null,
    });
    startSession(sessionObj, { mode, audience });
  } catch (err) {
    const errText =
      err instanceof Error ? err.message : "問題データの読み込みに失敗しました。";
    if (el.poolStatusBar) {
      el.poolStatusBar.textContent = `問題の読み込みに失敗しました：${errText}`;
      el.poolStatusBar.classList.add("is-error");
    }
    announce(`問題の読み込みに失敗しました。${errText}`);
  } finally {
    starting = false;
    if (el.startExhibitsBtn) el.startExhibitsBtn.disabled = false;
    if (!el.viewSetup.hidden) {
      el.startQuizBtn.disabled = getCurrentMatchingCount() === 0;
    }
  }
});

if (el.historyEnabledToggle) {
  el.historyEnabledToggle.addEventListener("change", () => {
    const res = storage.setEnabled(el.historyEnabledToggle.checked);
    renderHistoryPanel();
    if (!res.saved) {
      el.storageErrorMsg.textContent = "学習履歴の設定を保存できませんでした（ブラウザの容量超過または保存制限の可能性があります）。テスト自体はそのまま利用できます。";
      el.storageErrorMsg.hidden = false;
    } else {
      el.storageErrorMsg.textContent = "";
      el.storageErrorMsg.hidden = true;
    }
  });
}

if (el.clearHistoryBtn) {
  el.clearHistoryBtn.addEventListener("click", async () => {
    const ok = await showConfirmDialog({
      title: "学習履歴を削除しますか？",
      message: "このブラウザに保存されている受験回数・正答率・問題別の履歴をすべて削除します。この操作は元に戻せません。",
      okLabel: "履歴を削除する",
    });
    if (!ok) return;
    storage.clear();
    renderHistoryPanel();
    announce("保存済みの学習履歴を削除しました。");
  });
}

el.abortQuizBtn.addEventListener("click", async () => {
  const ok = await showConfirmDialog({
    title: isStandalone ? "テストを中断して開始画面へ戻りますか？" : "テストを中断して設定へ戻りますか？",
    message: "現在の回答状況は保存されません。",
    okLabel: isStandalone ? "開始画面へ戻る" : "設定へ戻る",
  });
  if (!ok) return;
  renderHistoryPanel();
  updatePoolStatus();
  switchView("setup");
});

el.submitStudyBtn.addEventListener("click", () => {
  const q = state.session.questions[state.currentIndex];
  const selected = state.answers[q.id] || [];
  if (selected.length === 0) return;
  const grade = gradeQuestion(q, selected);
  state.studyChecked[q.id] = grade;
  renderCurrentQuestion();
  el.studyFeedback.focus();
  announce(grade.isCorrect ? "正解です。解説を確認できます。" : "不正解です。解説を確認できます。");
});

el.prevQuestionBtn.addEventListener("click", () => {
  if (state.currentIndex > 0) {
    state.currentIndex -= 1;
    renderCurrentQuestion();
    el.runnerHeading.focus();
  }
});

el.nextQuestionBtn.addEventListener("click", () => {
  if (state.currentIndex + 1 < state.session.questions.length) {
    state.currentIndex += 1;
    renderCurrentQuestion();
    el.runnerHeading.focus();
  } else {
    finalizeSession();
  }
});

el.finishTestBtn.addEventListener("click", async () => {
  const unansweredIdx = state.session.questions.findIndex(
    (q) => !Array.isArray(state.answers[q.id]) || state.answers[q.id].length === 0
  );
  if (unansweredIdx !== -1) {
    const unansweredCount = state.session.questions.filter(
      (q) => !Array.isArray(state.answers[q.id]) || state.answers[q.id].length === 0
    ).length;
    const ok = await showConfirmDialog({
      title: "未回答の問題があります",
      message: `未回答の問題が ${unansweredCount} 問あります。このまま採点しますか？（キャンセルすると最初の未回答問題へ移動します）`,
      okLabel: "このまま採点する",
      cancelLabel: "未回答へ戻る",
    });
    if (!ok) {
      state.currentIndex = unansweredIdx;
      renderCurrentQuestion();
      return;
    }
  }
  finalizeSession();
});

el.retryWrongBtn.addEventListener("click", () => {
  if (!state.lastResult || state.lastResult.wrongQuestions.length === 0) return;
  const retrySession = buildRetrySession(state.lastResult.wrongQuestions);
  startSession(retrySession, state.session);
});

el.printResultBtn.addEventListener("click", () => {
  window.print();
});

el.backToSetupBtn.addEventListener("click", () => {
  if (!isStandalone) {
    renderHistoryPanel();
    renderGenreCheckboxes();
  }
  updatePoolStatus();
  switchView("setup");
});

el.filterReviewAll.addEventListener("click", () => {
  state.reviewFilter = "all";
  renderReviewList();
});

el.filterReviewWrong.addEventListener("click", () => {
  state.reviewFilter = "wrong";
  renderReviewList();
});

if (el.retryLoadBtn) {
  el.retryLoadBtn.addEventListener("click", () => {
    loadBank();
  });
}

// Boot (on normal file:// without CORS bypass, browser blocks module/fetch and file-guard.js shows guidance)
loadBank();
