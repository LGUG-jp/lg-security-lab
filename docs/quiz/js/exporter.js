/**
 * LG-Security-Lab 理解度テスト 配布用単一HTMLエクスポーター（純粋関数・ES Modules）
 * JSON問題バンクおよび docs/quiz/ の CSS・JS 正本から、file:// 直開き・外部通信ゼロの
 * 1ファイル完結HTMLをオンデマンド生成する。
 */

import { buildSessionQuestions } from "./engine.js";

export const MAX_EXPORT_QUESTIONS = 50;

export function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function escapeJsonForInlineScript(value) {
  return JSON.stringify(value)
    .replace(/</g, "\\u003c")
    .replace(/>/g, "\\u003e")
    .replace(/&/g, "\\u0026")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}

export function escapeCssForInlineStyle(cssText) {
  return String(cssText ?? "").replace(/<\/style/gi, "<\\/style");
}

export function escapeJsForInlineScript(jsText) {
  return String(jsText ?? "").replace(/<\/script/gi, "<\\/script");
}

export function stripEsmSyntax(code) {
  return String(code ?? "")
    .replace(/^\s*import\s+[\s\S]*?\s+from\s+["'][^"']+["'];?\s*$/gm, "")
    .replace(/^\s*import\s+["'][^"']+["'];?\s*$/gm, "")
    .replace(/^\s*export\s+\{[\s\S]*?\};?\s*$/gm, "")
    .replace(/^\s*export\s+(?=(?:async\s+)?function\b|const\b|let\b|var\b|class\b)/gm, "");
}

export function buildExportFilename(date = new Date()) {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `security-quiz-${y}${m}${d}.html`;
}

export function selectQuestionsForExport(
  pool,
  { count = 10, maxCount = MAX_EXPORT_QUESTIONS, rng = Math.random } = {}
) {
  const rawCount = Math.max(1, Number(count) || 1);
  const effectiveMax = Math.max(1, Number(maxCount) || MAX_EXPORT_QUESTIONS);
  const cappedCount = Math.min(rawCount, effectiveMax);
  const capped = rawCount > effectiveMax;

  const session = buildSessionQuestions(pool, {
    count: cappedCount,
    priorityMode: "random",
    history: null,
    rng,
  });

  // 配布先で開くたびに選択肢シャッフルを再実行するため displayOptions は除いて正本形式で保持する
  const questions = session.questions.map((q) => {
    const copy = { ...q };
    delete copy.displayOptions;
    return copy;
  });

  return {
    questions,
    requestedCount: rawCount,
    cappedCount,
    capped,
    actualCount: questions.length,
    poolCount: session.poolCount,
    shortfall: questions.length < cappedCount,
  };
}

function formatJapaneseDate(date) {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function buildStandaloneHtml({
  manifest,
  questions,
  config = {},
  cssText = "",
  engineCode = "",
  appCode = "",
  exportedAt = new Date(),
}) {
  if (!manifest || typeof manifest !== "object") {
    throw new Error("manifest が指定されていません。");
  }
  if (!Array.isArray(questions) || questions.length === 0) {
    throw new Error("出力対象の問題が0件です。");
  }
  if (questions.length > MAX_EXPORT_QUESTIONS) {
    throw new Error(`出力問題数が上限（${MAX_EXPORT_QUESTIONS}問）を超えています。`);
  }

  const mode = config.mode === "test" ? "test" : "study";
  const audience = typeof config.audience === "string" ? config.audience : "all";
  const difficulty = typeof config.difficulty === "string" ? config.difficulty : "all";
  const genreIds = Array.isArray(config.genres) && config.genres.length > 0
    ? config.genres
    : Array.from(new Set(questions.map((q) => q.genre)));

  const audienceMap = new Map((manifest.audiences || []).map((a) => [a.id, a.label]));
  const difficultyMap = new Map((manifest.difficulties || []).map((d) => [d.id, d.label]));
  const genreMap = new Map((manifest.genres || []).map((g) => [g.id, g.label]));

  const audienceLabel = audience === "all" ? "すべて" : audienceMap.get(audience) || audience;
  const difficultyLabel = difficulty === "all" ? "すべて" : difficultyMap.get(difficulty) || difficulty;
  const counts = new Map();
  for (const { genre } of questions) {
    counts.set(genre, (counts.get(genre) || 0) + 1);
  }
  const breakdown = Array.from(counts, ([id, count]) =>
    `<li><span>${escapeHtml(genreMap.get(id) || id)}</span><b>${count} 問</b></li>`
  ).join("");
  const exportDateStr = formatJapaneseDate(exportedAt);
  const bankVersion = manifest.bank_version || "";

  const standaloneManifest = {
    schema_version: manifest.schema_version || "1.0",
    bank_version: bankVersion,
    updated_at: manifest.updated_at || exportDateStr,
    audiences: manifest.audiences || [],
    difficulties: manifest.difficulties || [],
    question_types: manifest.question_types || [],
    // 出題条件は config.genres に保持し、結果の未測定軸には全ジャンルの名称を使う。
    genres: (manifest.genres || [])
      .map((g) => ({
        id: g.id,
        label: g.label,
        ...(g.description ? { description: g.description } : {}),
        file: g.file,
      })),
  };

  const payload = {
    standalone: true,
    exportedAt: exportedAt.toISOString(),
    exportDate: exportDateStr,
    bankVersion,
    config: {
      mode,
      audience,
      genres: genreIds,
      difficulty,
      requestedCount: Number(config.requestedCount) || questions.length,
      actualCount: questions.length,
      poolCount: Number(config.poolCount) || questions.length,
      shortfall: Boolean(config.shortfall),
    },
    manifest: standaloneManifest,
    questions,
  };

  const inlineCss = escapeCssForInlineStyle(cssText);
  const bundledJs = escapeJsForInlineScript(
    `(function () {\n"use strict";\n${stripEsmSyntax(engineCode)}\n${stripEsmSyntax(appCode)}\n})();`
  );
  const payloadJson = escapeJsonForInlineScript(payload);

  const studyCheckedAttr = mode === "study" ? " checked" : "";
  const testCheckedAttr = mode === "test" ? " checked" : "";

  return `<!DOCTYPE html>
<html lang="ja">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="text-scale" content="scale">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none';">
  <title>自治体情報セキュリティ 理解度テスト（配布版）｜LG-Security-Lab</title>
  <link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%230b1f3a'/%3E%3Cpath fill='%2338d9f5' d='M16 3 27 7v8q0 9-11 14Q5 24 5 15V7Z'/%3E%3Cpath fill='none' stroke='%230b1f3a' stroke-width='3.4' stroke-linecap='round' stroke-linejoin='round' d='m10.5 15.5 4 4 7-8'/%3E%3C/svg%3E">
  <style>
${inlineCss}
  </style>
</head>
<body>
  <a class="skip-link" href="#main">本文へ移動</a>

  <header class="quiz-title-band offline-band">
    <div class="wrap quiz-title-inner">
      <div class="quiz-brand">
        <p class="standalone-kicker">LG-Security-Lab <span>オフライン版</span></p>
        <h1>自治体情報セキュリティ 理解度テスト</h1>
      </div>
      <span class="version-pill tabular" id="bank-version-badge">問題バンク v${escapeHtml(bankVersion)}</span>
    </div>
  </header>

  <main id="main" tabindex="-1">
    <div class="wrap">
      <div id="sr-status" class="sr-only" role="status" aria-live="polite" aria-atomic="true"></div>

      <noscript>
        <section class="alert-box alert-warn" aria-label="JavaScriptが無効です">
          <h2>JavaScriptを有効にしてください</h2>
          <p>この理解度テストはブラウザ内のJavaScriptで出題・採点を行います。JavaScriptを有効にして再度開いてください。</p>
        </section>
      </noscript>

      <section id="app-error" class="alert-box alert-error" hidden aria-labelledby="app-error-heading">
        <h2 id="app-error-heading">問題データの読み込みに失敗しました</h2>
        <p id="app-error-message"></p>
      </section>

      <section id="app-loading" class="loading-box" aria-label="読み込み中">
        <p>問題データを準備しています…</p>
      </section>

      <!-- VIEW 1: SETUP (STANDALONE START) -->
      <section id="view-setup" class="view" hidden aria-labelledby="setup-heading">
        <div class="setup-intro">
          <h2 id="setup-heading" tabindex="-1">研修のポイントを復習</h2>
          <p class="lead-text">日々の業務でどう判断するか、問題を解いて確かめましょう。<br>間違えた問題だけ、あとで解き直せます。</p>
        </div>

        <div class="offline-start">
          <form id="setup-form" class="card standalone-start-card">

            <fieldset class="field-group">
              <legend>受験モードを選ぶ</legend>
              <div class="radio-card-row">
                <label class="choice-card" for="mode-study">
                  <input type="radio" id="mode-study" name="mode" value="study"${studyCheckedAttr}>
                  <span class="choice-card-body">
                    <strong>学習モード</strong>
                    <span>１問ずつ、答えと解説を確認</span>
                  </span>
                </label>
                <label class="choice-card" for="mode-test">
                  <input type="radio" id="mode-test" name="mode" value="test"${testCheckedAttr}>
                  <span class="choice-card-body">
                    <strong>テストモード</strong>
                    <span>最後にまとめて採点・復習</span>
                  </span>
                </label>
              </div>
            </fieldset>

            <button type="submit" class="btn btn-primary btn-lg" id="start-quiz-btn">全${questions.length}問を始める<span aria-hidden="true"> →</span></button>
            <p class="offline-note">受験ごとに問題と選択肢の順番が変わります（固定順の選択肢を除く）。</p>
          </form>

          <section class="card quiz-contents" aria-labelledby="contents-heading">
            <h3 id="contents-heading">このファイルの出題内容</h3>
            <ul class="genre-counts tabular">${breakdown}</ul>
            <dl class="offline-facts">
              <div><dt>対象者</dt><dd>${escapeHtml(audienceLabel)}</dd></div>
              <div><dt>難易度</dt><dd>${escapeHtml(difficultyLabel)}</dd></div>
              <div><dt>作成日</dt><dd>${escapeHtml(exportDateStr)}</dd></div>
            </dl>
          </section>
        </div>
        <p class="offline-note">配布版は収録された問題で復習します。対象者・ジャンル・難易度・出題数を選ぶには、Web版の「出題条件の設定」を使ってください。</p>
        <p class="offline-note">自己学習・研修後の復習用です。外部通信は行わず、ブラウザに学習履歴を保存しません。</p>
      </section>

      <!-- VIEW 2: RUNNER -->
      <section id="view-runner" class="view" hidden aria-labelledby="runner-heading">
        <div class="runner-topbar card">
          <div class="runner-meta">
            <span class="mode-badge" id="runner-mode-badge"></span>
            <h2 id="runner-heading" tabindex="-1" class="runner-counter tabular"></h2>
          </div>
          <div class="runner-progress-wrap">
            <progress id="runner-progress" value="1" max="${questions.length}"></progress>
          </div>
          <button type="button" class="btn btn-ghost btn-sm" id="abort-quiz-btn">開始画面へ戻る</button>
        </div>

        <div id="runner-shortfall-banner" class="alert-box alert-info" hidden></div>

        <nav id="question-nav-strip" class="question-nav-strip" aria-label="問題番号ナビゲーション" hidden></nav>

        <article class="card question-card" id="question-card">
          <div class="question-tags" id="question-tags"></div>
          <div class="scenario-box" id="question-scenario" hidden></div>
          <h3 class="question-prompt" id="question-prompt"></h3>
          <p class="question-instruction" id="question-instruction"></p>

          <fieldset class="options-fieldset" id="options-fieldset">
            <legend class="sr-only">回答の選択肢</legend>
            <div id="options-container" class="options-list"></div>
          </fieldset>

          <section id="study-feedback" class="feedback-panel" tabindex="-1" aria-live="polite" hidden></section>

          <div class="runner-actions" id="runner-actions">
            <button type="button" class="btn btn-ghost" id="prev-question-btn" hidden>← 前の問題</button>
            <button type="button" class="btn btn-primary" id="submit-study-btn" hidden>回答を確定する</button>
            <button type="button" class="btn btn-outline" id="finish-test-btn" hidden>採点して結果を見る</button>
            <button type="button" class="btn btn-primary" id="next-question-btn" hidden>次の問題 →</button>
          </div>
        </article>
      </section>

      <!-- VIEW 3: RESULT -->
      <section id="view-result" class="view" hidden aria-labelledby="result-heading">
        <div class="card result-hero">
          <div class="result-hero-head">
            <div>
              <p class="result-kicker" id="result-meta-line"></p>
              <h2 id="result-heading" tabindex="-1">テスト結果</h2>
            </div>
            <div class="score-display tabular">
              <span class="score-percent" id="result-accuracy">0%</span>
              <span class="score-fraction" id="result-fraction">0 / 0 問正解</span>
            </div>
          </div>
          <p class="result-subnote" id="result-unanswered-note" hidden></p>
          <div class="alert-box alert-warn no-print" id="result-save-warning" role="alert" hidden></div>
          <div class="result-actions no-print">
            <button type="button" class="btn btn-primary" id="retry-wrong-btn" hidden>誤答のみ再出題する</button>
            <button type="button" class="btn btn-outline" id="print-result-btn">結果を印刷 / PDF保存</button>
            <button type="button" class="btn btn-ghost" id="back-to-setup-btn">開始画面へ戻る（もう一度受験）</button>
          </div>
        </div>

        <section class="card result-section" aria-labelledby="genre-stats-heading">
          <h3 id="genre-stats-heading">ジャンル別正答率</h3>
          <div id="genre-radar" class="genre-radar" hidden></div>
          <p class="genre-stats-note">出題がなかったジャンルは「未測定」と表示します。出題数が少ない場合の正答率は参考としてご覧ください。</p>
          <div class="table-wrap">
            <table class="stats-table">
              <thead>
                <tr>
                  <th scope="col">ジャンル</th>
                  <th scope="col" class="num">正答数</th>
                  <th scope="col" class="num">出題数</th>
                  <th scope="col" class="num">正答率</th>
                </tr>
              </thead>
              <tbody id="genre-stats-body"></tbody>
            </table>
          </div>
        </section>

        <section class="result-section" aria-labelledby="review-heading">
          <div class="review-header">
            <h3 id="review-heading">問題別の回答・解説</h3>
            <div class="review-filter no-print" role="group" aria-label="解説の表示切替">
              <button type="button" class="btn btn-sm btn-outline" id="filter-review-all" aria-pressed="true">すべて表示</button>
              <button type="button" class="btn btn-sm btn-outline" id="filter-review-wrong" aria-pressed="false">誤答・未回答のみ</button>
            </div>
          </div>
          <div id="review-list" class="review-list"></div>
        </section>
      </section>
    </div>
  </main>

  <footer class="app-footer">
    <div class="wrap app-footer-inner">
      <p>図：研修イラスト集 v1.0（© 2026 LGUG-jp and contributors、CC BY 4.0）</p>
      <p>配布元：LG-Security-Lab https://lgug-jp.github.io/lg-security-lab/quiz/ （問題バンク v${escapeHtml(bankVersion)} から抜粋）</p>
      <p>問題・解説：© 2026 LGUG-jp and contributors（第三者の著作物を除く）CC BY 4.0 https://creativecommons.org/licenses/by/4.0/</p>
      <details class="no-print">
        <summary>コード：MIT License</summary>
        <div lang="en">MIT License

Copyright (c) 2026 LGUG-jp and contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.</div>
      </details>
    </div>
  </footer>

  <!-- Native Dialog: Confirmation -->
  <dialog id="confirm-dialog" class="app-dialog" aria-labelledby="confirm-dialog-title">
    <h2 id="confirm-dialog-title">確認</h2>
    <p id="confirm-dialog-message"></p>
    <div class="dialog-actions">
      <button type="button" class="btn btn-outline" id="confirm-dialog-cancel">キャンセル</button>
      <button type="button" class="btn btn-primary" id="confirm-dialog-ok">続行する</button>
    </div>
  </dialog>

  <script>
window.__LG_QUIZ_STANDALONE__ = ${payloadJson};
  </script>
  <script>
${bundledJs}
  </script>
</body>
</html>
`;
}
