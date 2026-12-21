/**
 * LG-Security-Lab 理解度テスト 学習履歴ストレージ（オプトイン・localStorage耐障害ラッパー）
 */

export const STORAGE_KEY = "lg_security_lab_quiz_history_v1";
export const HISTORY_SCHEMA_VERSION = 1;
const MAX_SESSIONS = 50;

export function createEmptyHistory(enabled = false) {
  return {
    schemaVersion: HISTORY_SCHEMA_VERSION,
    enabled: Boolean(enabled),
    updatedAt: null,
    totals: {
      sessions: 0,
      answered: 0,
      correct: 0,
    },
    byGenre: {},
    questions: {},
    sessions: [],
  };
}

function sanitizeHistory(raw) {
  if (!raw || typeof raw !== "object" || raw.schemaVersion !== HISTORY_SCHEMA_VERSION) {
    return createEmptyHistory(false);
  }
  const base = createEmptyHistory(Boolean(raw.enabled));
  base.updatedAt = typeof raw.updatedAt === "string" ? raw.updatedAt : null;

  if (raw.totals && typeof raw.totals === "object") {
    base.totals.sessions = Math.max(0, Number(raw.totals.sessions) || 0);
    base.totals.answered = Math.max(0, Number(raw.totals.answered) || 0);
    base.totals.correct = Math.max(0, Number(raw.totals.correct) || 0);
  }

  if (raw.byGenre && typeof raw.byGenre === "object") {
    for (const [genreId, stats] of Object.entries(raw.byGenre)) {
      if (stats && typeof stats === "object") {
        base.byGenre[genreId] = {
          answered: Math.max(0, Number(stats.answered) || 0),
          correct: Math.max(0, Number(stats.correct) || 0),
        };
      }
    }
  }

  if (raw.questions && typeof raw.questions === "object") {
    for (const [qid, entry] of Object.entries(raw.questions)) {
      if (entry && typeof entry === "object" && typeof entry.version === "string") {
        base.questions[qid] = {
          version: entry.version,
          attempts: Math.max(0, Number(entry.attempts) || 0),
          correct: Math.max(0, Number(entry.correct) || 0),
          lastCorrect: Boolean(entry.lastCorrect),
          lastAt: typeof entry.lastAt === "string" ? entry.lastAt : null,
        };
      }
    }
  }

  if (Array.isArray(raw.sessions)) {
    base.sessions = raw.sessions
      .filter((s) => s && typeof s === "object")
      .slice(-MAX_SESSIONS)
      .map((s) => ({
        at: typeof s.at === "string" ? s.at : "",
        mode: typeof s.mode === "string" ? s.mode : "study",
        audience: typeof s.audience === "string" ? s.audience : "all",
        total: Math.max(0, Number(s.total) || 0),
        correct: Math.max(0, Number(s.correct) || 0),
        accuracy: Math.max(0, Math.min(100, Number(s.accuracy) || 0)),
        bankVersion: typeof s.bankVersion === "string" ? s.bankVersion : "",
      }));
  }

  return base;
}

export function createStorageAdapter(storageProvider = null) {
  let provider = storageProvider;
  if (!provider) {
    try {
      provider = typeof globalThis !== "undefined" && globalThis.localStorage ? globalThis.localStorage : null;
    } catch (_) {
      provider = null;
    }
  }

  function isAvailable() {
    if (!provider) return false;
    const probeKey = "__lg_quiz_probe__";
    try {
      provider.setItem(probeKey, "1");
      provider.removeItem(probeKey);
      return true;
    } catch (_) {
      return false;
    }
  }

  let memoryState = createEmptyHistory(false);

  function load() {
    if (!isAvailable()) {
      return { ...memoryState, available: false };
    }
    try {
      const text = provider.getItem(STORAGE_KEY);
      if (!text) {
        memoryState = createEmptyHistory(false);
        return { ...memoryState, available: true };
      }
      memoryState = sanitizeHistory(JSON.parse(text));
      return { ...memoryState, available: true };
    } catch (_) {
      memoryState = createEmptyHistory(false);
      return { ...memoryState, available: true, corruptedReset: true };
    }
  }

  function save(nextState) {
    memoryState = sanitizeHistory(nextState);
    if (!isAvailable()) {
      return { saved: false, available: false, state: memoryState };
    }
    try {
      provider.setItem(STORAGE_KEY, JSON.stringify(memoryState));
      return { saved: true, available: true, state: memoryState };
    } catch (_) {
      return { saved: false, available: false, state: memoryState };
    }
  }

  function setEnabled(enabled) {
    const current = load();
    const next = { ...current, enabled: Boolean(enabled) };
    if (!next.enabled) {
      // 無効化時は履歴の自動保存を止める（既存データは保持し、削除ボタンで明示消去可能）
      return save(next);
    }
    return save(next);
  }

  function recordSession(gradeResult, { mode = "study", audience = "all", bankVersion = "", timestamp = null } = {}) {
    const current = load();
    if (!current.enabled) {
      return { recorded: false, state: current };
    }

    const now = timestamp || new Date().toISOString();
    const next = sanitizeHistory(current);
    next.enabled = true;
    next.updatedAt = now;
    next.totals.sessions += 1;
    next.totals.answered += gradeResult.total;
    next.totals.correct += gradeResult.correctCount;

    for (const [genreId, gStats] of Object.entries(gradeResult.byGenre || {})) {
      if (!next.byGenre[genreId]) {
        next.byGenre[genreId] = { answered: 0, correct: 0 };
      }
      next.byGenre[genreId].answered += gStats.total;
      next.byGenre[genreId].correct += gStats.correct;
    }

    for (const item of gradeResult.items || []) {
      const prev = next.questions[item.questionId];
      if (!prev || prev.version !== item.version) {
        // 新規または問題バージョン更新時は最新バージョンとして集計を更新
        next.questions[item.questionId] = {
          version: item.version,
          attempts: 1,
          correct: item.isCorrect ? 1 : 0,
          lastCorrect: item.isCorrect,
          lastAt: now,
        };
      } else {
        prev.attempts += 1;
        if (item.isCorrect) prev.correct += 1;
        prev.lastCorrect = item.isCorrect;
        prev.lastAt = now;
      }
    }

    next.sessions.push({
      at: now,
      mode,
      audience,
      total: gradeResult.total,
      correct: gradeResult.correctCount,
      accuracy: gradeResult.accuracy,
      bankVersion,
    });
    if (next.sessions.length > MAX_SESSIONS) {
      next.sessions = next.sessions.slice(-MAX_SESSIONS);
    }

    const res = save(next);
    return { recorded: res.saved, state: res.state };
  }

  function clear() {
    memoryState = createEmptyHistory(false);
    if (isAvailable()) {
      try {
        provider.removeItem(STORAGE_KEY);
      } catch (_) {
        // ignore
      }
    }
    return { ...memoryState, available: isAvailable() };
  }

  return {
    isAvailable,
    load,
    save,
    setEnabled,
    recordSession,
    clear,
  };
}
