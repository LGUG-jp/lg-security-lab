import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DATA_DIR = path.resolve(__dirname, "../../docs/quiz/data");
const JS_DIR = path.resolve(__dirname, "../../docs/quiz/js");

async function importEsmFile(filename) {
  const code = fs.readFileSync(path.join(JS_DIR, filename), "utf8");
  const url = `data:text/javascript;base64,${Buffer.from(code, "utf8").toString("base64")}`;
  return import(url);
}

const {
  filterQuestions,
  buildSessionQuestions,
  gradeQuestion,
  gradeSession,
  buildRetrySession,
  getQuestionPriorityBucket,
  getManifestGenreCount,
  buildGenreJsonUrl,
} = await importEsmFile("engine.js");

const { createStorageAdapter, STORAGE_KEY } = await importEsmFile("storage.js");

function loadAllProductionQuestions() {
  const manifest = JSON.parse(fs.readFileSync(path.join(DATA_DIR, "manifest.json"), "utf8"));
  const all = [];
  for (const g of manifest.genres) {
    const gd = JSON.parse(fs.readFileSync(path.join(DATA_DIR, g.file), "utf8"));
    all.push(...gd.questions);
  }
  return { manifest, questions: all };
}

function makeSeededRng(seed = 42) {
  let s = seed >>> 0;
  return () => {
    s = (1664525 * s + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

function makeMemoryStorage() {
  const map = new Map();
  return {
    getItem: (k) => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => map.set(k, String(v)),
    removeItem: (k) => map.delete(k),
  };
}

test("filterQuestions excludes non-approved and filters by audience/genres/difficulty", () => {
  const { questions } = loadAllProductionQuestions();
  const withDraft = [
    ...questions,
    { ...questions[0], id: "draft-999", status: "draft" },
  ];
  const filtered = filterQuestions(withDraft, {
    audience: "general",
    genres: ["governance", "architecture"],
    difficulty: "basic",
  });
  assert.ok(filtered.length > 0);
  assert.ok(filtered.every((q) => q.status === "approved"));
  assert.ok(filtered.every((q) => q.audiences.includes("general")));
  assert.ok(filtered.every((q) => ["governance", "architecture"].includes(q.genre)));
  assert.ok(filtered.every((q) => q.difficulty === "basic"));
  assert.ok(!filtered.some((q) => q.id === "draft-999"));
});

test("buildSessionQuestions draws balanced questions across genres without duplicates", () => {
  const { questions } = loadAllProductionQuestions();
  const session = buildSessionQuestions(questions, {
    count: 8,
    priorityMode: "random",
    rng: makeSeededRng(100),
  });
  assert.equal(session.actualCount, 8);
  assert.equal(session.shortfall, false);
  const ids = session.questions.map((q) => q.id);
  assert.equal(new Set(ids).size, 8);

  const perGenre = {};
  for (const q of session.questions) {
    perGenre[q.genre] = (perGenre[q.genre] || 0) + 1;
  }
  assert.deepEqual(Object.values(perGenre).sort(), [2, 2, 2, 2]);
});

function goalQuestion(id, genre, goal) {
  return { id, genre, status: "approved", version: "1", learning: { theme: genre, goal } };
}

test("履歴なしでも同じ目標を繰り返す前に他の目標を選び、重複が必要なら回数を均す", () => {
  const pool = ["報告", "報告", "報告", "確認", "確認"].map((goal, i) => goalQuestion(`q${i}`, "管理", goal));
  const { questions } = buildSessionQuestions(pool, { count: 4, rng: () => 0.99 });
  assert.deepEqual(questions.map((q) => q.learning.goal).sort(), ["報告", "報告", "確認", "確認"]);
  assert.equal(new Set(questions.map((q) => q.id)).size, 4);
});

test("未出題と前回誤答を優先し、同じ順位では他ジャンルの確定分も含めて目標を分散する", () => {
  const pool = [
    goalQuestion("a", "管理", "報告"),
    goalQuestion("b", "管理", "報告"),
    goalQuestion("c", "管理", "確認"),
    goalQuestion("d", "管理", "記録"),
    goalQuestion("e", "運用", "報告"),
    goalQuestion("f", "運用", "報告"),
  ];
  const history = { questions: {
    b: { version: "1", lastCorrect: false },
    c: { version: "1", lastCorrect: false },
    d: { version: "1", lastCorrect: true },
  } };
  const { questions } = buildSessionQuestions(pool, { count: 4, history, rng: () => 0.99 });
  assert.deepEqual(questions.map((q) => q.id).sort(), ["a", "c", "e", "f"]);
});

test("目標のない旧問題は互いに別の目標として扱う", () => {
  const pool = [
    { id: "old1", genre: "管理", status: "approved" },
    { id: "old2", genre: "管理", status: "approved" },
    goalQuestion("new", "管理", "確認"),
  ];
  const { questions } = buildSessionQuestions(pool, { count: 2, rng: () => 0.99 });
  assert.deepEqual(questions.map((q) => q.id).sort(), ["old1", "old2"]);
});

test("buildSessionQuestions caps count and marks shortfall when pool is smaller than requested", () => {
  const { questions } = loadAllProductionQuestions();
  const govOnly = filterQuestions(questions, {
    audience: "all",
    genres: ["governance"],
    difficulty: "all",
  });
  const requestedCount = govOnly.length + 1;
  const session = buildSessionQuestions(govOnly, {
    count: requestedCount,
    rng: makeSeededRng(7),
  });
  assert.equal(session.requestedCount, requestedCount);
  assert.equal(session.actualCount, govOnly.length);
  assert.equal(session.shortfall, true);
});

test("shuffle_options: false preserves option order while shuffled options still grade accurately by ID", () => {
  const { questions } = loadAllProductionQuestions();
  const fixedQ = questions.find((q) => q.shuffle_options === false);
  const shuffledQ = questions.find((q) => q.shuffle_options === true && q.type === "single_choice");
  assert.ok(fixedQ && shuffledQ);

  for (let seed = 1; seed <= 10; seed += 1) {
    const session = buildSessionQuestions([fixedQ, shuffledQ], {
      count: 2,
      rng: makeSeededRng(seed),
    });
    const outFixed = session.questions.find((q) => q.id === fixedQ.id);
    assert.deepEqual(
      outFixed.displayOptions.map((o) => o.id),
      fixedQ.options.map((o) => o.id)
    );
    const outShuffled = session.questions.find((q) => q.id === shuffledQ.id);
    const res = gradeQuestion(outShuffled, outShuffled.correct_option_ids);
    assert.equal(res.isCorrect, true);
  }
});

test("multi_choice requires exact set match and handles unanswered", () => {
  const { questions } = loadAllProductionQuestions();
  const multiQ = questions.find((q) => q.type === "multi_choice");
  assert.ok(multiQ);
  assert.equal(gradeQuestion(multiQ, []).unanswered, true);
  assert.equal(gradeQuestion(multiQ, []).isCorrect, false);
  assert.equal(gradeQuestion(multiQ, [multiQ.correct_option_ids[0]]).isCorrect, false);
  assert.equal(gradeQuestion(multiQ, [...multiQ.correct_option_ids].reverse()).isCorrect, true);
});

test("priority mode prioritizes unseen and wrong questions over recently correct ones", () => {
  const { questions } = loadAllProductionQuestions();
  const govOnly = questions.filter((q) => q.genre === "governance").slice(0, 5);
  const history = {
    questions: {
      [govOnly[0].id]: { version: govOnly[0].version, lastCorrect: true },
      [govOnly[1].id]: { version: govOnly[1].version, lastCorrect: true },
      [govOnly[2].id]: { version: govOnly[2].version, lastCorrect: false },
      [govOnly[4].id]: { version: "0.9.0", lastCorrect: true },
    },
  };
  assert.equal(getQuestionPriorityBucket(govOnly[0], history), 2);
  assert.equal(getQuestionPriorityBucket(govOnly[2], history), 1);
  assert.equal(getQuestionPriorityBucket(govOnly[3], history), 0);
  assert.equal(getQuestionPriorityBucket(govOnly[4], history), 0);

  const session = buildSessionQuestions(govOnly, {
    count: 3,
    priorityMode: "weak_first",
    history,
    rng: makeSeededRng(12),
  });
  const picked = new Set(session.questions.map((q) => q.id));
  assert.ok(picked.has(govOnly[3].id));
  assert.ok(picked.has(govOnly[4].id));
  assert.ok(picked.has(govOnly[2].id));
});

test("gradeSession and buildRetrySession produce accurate per-genre stats and retry pool", () => {
  const { questions } = loadAllProductionQuestions();
  const session = buildSessionQuestions(questions, { count: 4, rng: makeSeededRng(5) });
  const answers = {
    [session.questions[0].id]: session.questions[0].correct_option_ids,
    [session.questions[1].id]: ["nonexistent_wrong"],
  };
  const graded = gradeSession(session.questions, answers);
  assert.equal(graded.total, 4);
  assert.equal(graded.correctCount, 1);
  assert.equal(graded.incorrectCount, 3);
  assert.equal(graded.unansweredCount, 2);
  assert.equal(graded.accuracy, 25);
  assert.equal(graded.wrongQuestions.length, 3);

  const retry = buildRetrySession(graded.wrongQuestions, { rng: makeSeededRng(9) });
  assert.equal(retry.actualCount, 3);
  assert.equal(retry.isRetry, true);
});

test("storage adapter supports opt-in recording, version bump resilience, clear, and unavailable storage fallback", () => {
  const mem = makeMemoryStorage();
  const adapter = createStorageAdapter(mem);
  assert.equal(adapter.isAvailable(), true);

  const { questions } = loadAllProductionQuestions();
  const session = buildSessionQuestions(questions.slice(0, 2), { count: 2, rng: makeSeededRng(1) });
  const graded = gradeSession(session.questions, {
    [session.questions[0].id]: session.questions[0].correct_option_ids,
  });

  // Disabled by default: should not record
  const recOff = adapter.recordSession(graded, { mode: "study" });
  assert.equal(recOff.recorded, false);

  // Enable and record
  adapter.setEnabled(true);
  const recOn = adapter.recordSession(graded, { mode: "test", bankVersion: "2026.12.1" });
  assert.equal(recOn.recorded, true);
  assert.equal(recOn.state.totals.sessions, 1);
  assert.equal(recOn.state.totals.answered, 2);
  assert.equal(recOn.state.totals.correct, 1);

  // Corrupted JSON recovers safely
  mem.setItem(STORAGE_KEY, "{invalid-json");
  const recovered = adapter.load();
  assert.equal(recovered.corruptedReset, true);
  assert.equal(recovered.totals.sessions, 0);

  // Clear works
  adapter.setEnabled(true);
  adapter.clear();
  assert.equal(mem.getItem(STORAGE_KEY), null);

  // Storage blocked / throwing QuotaExceededError falls back without crashing
  const brokenStorage = {
    getItem() { throw new Error("blocked"); },
    setItem() { throw new Error("blocked"); },
    removeItem() { throw new Error("blocked"); },
  };
  const fallback = createStorageAdapter(brokenStorage);
  assert.equal(fallback.isAvailable(), false);
  const loaded = fallback.load();
  assert.equal(loaded.available, false);
  assert.equal(fallback.recordSession(graded).recorded, false);
});

test("multi-genre weak_first balances genres first and prioritizes unseen/wrong within each genre (P2-1)", () => {
  const { questions } = loadAllProductionQuestions();
  const gov = questions.filter((q) => q.genre === "governance");
  const arch = questions.filter((q) => q.genre === "architecture");
  // governance は全問既答・正答済み、architecture は全問未出題
  const history = { questions: {} };
  for (const q of gov) {
    history.questions[q.id] = { version: q.version, lastCorrect: true };
  }
  // 2ジャンルから4問抽出 → ジャンル均等（各2問）が維持されること
  const session = buildSessionQuestions([...gov, ...arch], {
    count: 4,
    priorityMode: "weak_first",
    history,
    rng: makeSeededRng(21),
  });
  const govPicked = session.questions.filter((q) => q.genre === "governance");
  const archPicked = session.questions.filter((q) => q.genre === "architecture");
  assert.equal(govPicked.length, 2);
  assert.equal(archPicked.length, 2);
});

test("storage adapter returns recorded: false cleanly on mid-session QuotaExceededError (P2-3)", () => {
  let failOnWrite = false;
  const map = new Map();
  const flakyStorage = {
    getItem: (k) => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => {
      if (failOnWrite && k === STORAGE_KEY) {
        throw new Error("QuotaExceededError");
      }
      map.set(k, String(v));
    },
    removeItem: (k) => map.delete(k),
  };
  const adapter = createStorageAdapter(flakyStorage);
  assert.equal(adapter.setEnabled(true).saved, true);

  const { questions } = loadAllProductionQuestions();
  const session = buildSessionQuestions(questions.slice(0, 2), { count: 2, rng: makeSeededRng(3) });
  const graded = gradeSession(session.questions, {
    [session.questions[0].id]: session.questions[0].correct_option_ids,
  });

  failOnWrite = true;
  const rec = adapter.recordSession(graded, { mode: "study" });
  assert.equal(rec.recorded, false);
});

test("getManifestGenreCount matches filterQuestions across all combinations and handles missing counts", () => {
  const { manifest, questions } = loadAllProductionQuestions();
  const audiences = ["all", ...manifest.audiences.map((a) => a.id)];
  const difficulties = ["all", ...manifest.difficulties.map((d) => d.id)];

  for (const g of manifest.genres) {
    for (const audience of audiences) {
      for (const difficulty of difficulties) {
        const expected = filterQuestions(questions, {
          audience,
          genres: [g.id],
          difficulty,
        }).length;
        const actual = getManifestGenreCount(g, { audience, difficulty });
        assert.equal(actual, expected, `${g.id} ${audience}x${difficulty}`);
      }
    }
  }

  assert.equal(getManifestGenreCount({ id: "legacy", file: "legacy.json" }, { audience: "all", difficulty: "all" }), null);
});

test("buildGenreJsonUrl appends version query when bankVersion is provided", () => {
  assert.equal(buildGenreJsonUrl("governance.json", "2026.12.1"), "data/governance.json?v=2026.12.1");
  assert.equal(buildGenreJsonUrl("governance.json", ""), "data/governance.json");
  assert.equal(buildGenreJsonUrl("governance.json", null), "data/governance.json");
});
