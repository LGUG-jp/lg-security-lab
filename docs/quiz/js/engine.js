/**
 * LG-Security-Lab 理解度テスト コアエンジン（純粋関数・ES Modules）
 */

export function shuffleArray(items, rng = Math.random) {
  const arr = Array.from(items);
  for (let i = arr.length - 1; i > 0; i -= 1) {
    const j = Math.floor(rng() * (i + 1));
    [arr[i], arr[j]] = [arr[j], arr[i]];
  }
  return arr;
}

export function filterQuestions(questions, { audience = "all", genres = [], difficulty = "all" } = {}) {
  const genreSet = new Set(genres);
  if (genreSet.size === 0) return [];
  return questions.filter((q) => {
    if (!q || q.status !== "approved") return false;
    if (!genreSet.has(q.genre)) return false;
    if (audience !== "all" && !(Array.isArray(q.audiences) && q.audiences.includes(audience))) {
      return false;
    }
    if (difficulty !== "all" && q.difficulty !== difficulty) {
      return false;
    }
    return true;
  });
}

export function getQuestionPriorityBucket(question, history) {
  const entry = history && history.questions ? history.questions[question.id] : null;
  if (!entry || entry.version !== question.version) {
    return 0; // 未出題または問題改訂後の未出題
  }
  if (entry.lastCorrect === false) {
    return 1; // 前回誤答
  }
  return 2; // 前回正答
}

export function prepareDisplayQuestion(question, rng = Math.random) {
  const baseOptions = Array.isArray(question.options) ? question.options : [];
  const displayOptions =
    question.shuffle_options === false ? baseOptions.map((o) => ({ ...o })) : shuffleArray(baseOptions, rng).map((o) => ({ ...o }));
  return {
    ...question,
    displayOptions,
  };
}

function selectBalancedQuestions(pool, count, history, rng) {
  const genres = new Map();
  for (const q of pool) {
    if (!genres.has(q.genre)) genres.set(q.genre, { buckets: [[], [], []], size: 0, quota: 0 });
    const group = genres.get(q.genre);
    group.buckets[getQuestionPriorityBucket(q, history)].push(q);
    group.size += 1;
  }

  // 端数を受け取るジャンルを無作為にし、候補が尽きた分は他のジャンルに回す。
  const groups = shuffleArray(genres.values(), rng);
  let remaining = count;
  while (remaining > 0) {
    for (const group of groups) {
      if (group.quota === group.size) continue;
      group.quota += 1;
      remaining -= 1;
      if (remaining <= 0) break;
    }
  }

  const selected = [];
  const goalCounts = new Map();
  const choices = [];
  function select(q) {
    selected.push(q);
    const goal = q.learning?.goal;
    if (goal) goalCounts.set(goal, (goalCounts.get(goal) ?? 0) + 1);
  }

  // ジャンル枠と履歴で確定する問題は、他ジャンルの候補を選ぶ前に数える。
  for (const group of groups) {
    for (const bucket of group.buckets) {
      if (!group.quota) break;
      if (bucket.length <= group.quota) {
        bucket.forEach(select);
        group.quota -= bucket.length;
      } else {
        const candidates = shuffleArray(bucket, rng);
        const goals = new Set(candidates.map((q) => q.learning?.goal || q));
        choices.push({ candidates, quota: group.quota, goalCount: goals.size });
        break;
      }
    }
  }

  // 選べる目標が少ないジャンルから、同じ履歴順位の中で出題数の少ない目標を優先する。
  choices.sort((a, b) => a.goalCount - b.goalCount);
  for (const { candidates, quota } of choices) {
    for (let i = 0; i < quota; i += 1) {
      let best = i;
      let min = Infinity;
      for (let j = i; j < candidates.length; j += 1) {
        const used = goalCounts.get(candidates[j].learning?.goal) ?? 0;
        if (used < min) {
          best = j;
          min = used;
          if (min === 0) break;
        }
      }
      select(candidates[best]);
      candidates[best] = candidates[i];
    }
  }
  return selected;
}

export function buildSessionQuestions(
  pool,
  { count = 10, priorityMode = "weak_first", history = null, rng = Math.random } = {}
) {
  const uniqueMap = new Map();
  for (const q of pool) {
    if (q && q.status === "approved" && !uniqueMap.has(q.id)) {
      uniqueMap.set(q.id, q);
    }
  }
  const uniquePool = Array.from(uniqueMap.values());
  const requestedCount = Math.max(1, Number(count) || 1);
  if (uniquePool.length === 0) {
    return {
      questions: [],
      requestedCount,
      actualCount: 0,
      poolCount: 0,
      shortfall: true,
    };
  }

  const actualCount = Math.min(requestedCount, uniquePool.length);

  const selected = actualCount === uniquePool.length
    ? uniquePool
    : selectBalancedQuestions(uniquePool, actualCount, priorityMode === "weak_first" ? history : null, rng);
  const finalQuestions = shuffleArray(selected, rng).map((q) => prepareDisplayQuestion(q, rng));

  return {
    questions: finalQuestions,
    requestedCount,
    actualCount: finalQuestions.length,
    poolCount: uniquePool.length,
    shortfall: finalQuestions.length < requestedCount,
  };
}

export function gradeQuestion(question, selectedOptionIds) {
  const selectedSet = new Set(Array.isArray(selectedOptionIds) ? selectedOptionIds.filter(Boolean) : []);
  const correctSet = new Set(Array.isArray(question.correct_option_ids) ? question.correct_option_ids : []);
  const unanswered = selectedSet.size === 0;
  const isCorrect =
    !unanswered &&
    selectedSet.size === correctSet.size &&
    Array.from(correctSet).every((id) => selectedSet.has(id));

  return {
    questionId: question.id,
    version: question.version,
    genre: question.genre,
    isCorrect,
    unanswered,
    selectedIds: Array.from(selectedSet),
    correctIds: Array.from(correctSet),
  };
}

export function gradeSession(sessionQuestions, answersById) {
  const items = [];
  const byGenre = {};
  const wrongQuestions = [];
  let correctCount = 0;
  let unansweredCount = 0;

  for (const q of sessionQuestions) {
    const selected = answersById && answersById[q.id] ? answersById[q.id] : [];
    const result = gradeQuestion(q, selected);
    items.push({ question: q, ...result });

    if (!byGenre[q.genre]) {
      byGenre[q.genre] = { total: 0, correct: 0, accuracy: 0 };
    }
    byGenre[q.genre].total += 1;

    if (result.isCorrect) {
      correctCount += 1;
      byGenre[q.genre].correct += 1;
    } else {
      wrongQuestions.push(q);
      if (result.unanswered) {
        unansweredCount += 1;
      }
    }
  }

  for (const stats of Object.values(byGenre)) {
    stats.accuracy = stats.total > 0 ? Math.round((stats.correct / stats.total) * 100) : 0;
  }

  const total = sessionQuestions.length;
  const incorrectCount = total - correctCount;
  const accuracy = total > 0 ? Math.round((correctCount / total) * 100) : 0;

  return {
    total,
    correctCount,
    incorrectCount,
    unansweredCount,
    accuracy,
    byGenre,
    wrongQuestions,
    items,
  };
}

export function buildRetrySession(wrongQuestions, { rng = Math.random } = {}) {
  const prepared = shuffleArray(wrongQuestions, rng).map((q) => prepareDisplayQuestion(q, rng));
  return {
    questions: prepared,
    requestedCount: prepared.length,
    actualCount: prepared.length,
    poolCount: prepared.length,
    shortfall: false,
    isRetry: true,
  };
}

export function getManifestGenreCount(genreEntry, { audience = "all", difficulty = "all" } = {}) {
  const counts = genreEntry && genreEntry.counts;
  if (!counts || typeof counts !== "object") return null;
  const byAud = counts[audience];
  if (!byAud || typeof byAud !== "object") return null;
  const val = byAud[difficulty];
  return typeof val === "number" && Number.isInteger(val) && val >= 0 ? val : null;
}

export function buildGenreJsonUrl(file, bankVersion) {
  const base = `data/${file}`;
  if (typeof bankVersion === "string" && bankVersion.trim()) {
    return `${base}?v=${encodeURIComponent(bankVersion.trim())}`;
  }
  return base;
}
