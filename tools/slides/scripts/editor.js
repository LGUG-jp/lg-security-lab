(() => {
  "use strict";

  const root = document.documentElement;
  const stage = document.getElementById("stage");
  const bar = document.getElementById("editor-bar");
  const editBtn = document.getElementById("btn-edit");
  if (!stage || !bar || !editBtn) return;

  const get = (id) => document.getElementById(id);
  const slides = Array.from(stage.querySelectorAll("section.slide"));
  const counter = get("counter");
  const helpDialog = get("ed-help-dialog");

  // 元の原稿は編集版にだけ、不活性な template として保存する。
  const sources = slides.map((slide) => {
    const backup = slide.querySelector("template[data-ed-source]");
    if (!backup) return slide;
    const source = backup.content.querySelector("section.slide");
    backup.remove();
    return source;
  });
  const structure = slides.map((slide, i) => ({
    omitted: slide.hasAttribute("data-omitted"),
    example: slide === sources[i] ? null : {
      heading: slide.dataset.title,
      body: slide.querySelector(".slide-body p").textContent,
      note: slide.dataset.note,
    },
  }));
  const initialStructure = structure.slice();
  const sameStructure = (a, b) => a.omitted === b.omitted &&
    a.example?.heading === b.example?.heading &&
    a.example?.body === b.example?.body && a.example?.note === b.example?.note;

  const EDIT_SELECTOR = [
    "h1", "h2", "h3", "p", "li",
    ".accent-line", ".hero-line",
    ".slide-kicker", ".hero-eyebrow", ".callout > span:last-child",
    ".m-case-ask", ".m-score-q", ".m-score-cat",
    ".slide-foot > span:first-child"
  ].join(", ");

  /* 構造破壊を防ぐため、子要素を持たない純粋テキスト葉ノードのみ編集対象にする */
  const all = sources.flatMap((s) => Array.from(s.querySelectorAll(EDIT_SELECTOR))).filter((el) => {
    if (el.closest("svg, .m-pdf-stage, .print-rights-sheet, .slide-num, [aria-hidden='true'], button")) return false;
    if (el.childElementCount > 0) return false;
    return el.textContent.trim().length > 0;
  });

  all.forEach((el, idx) => {
    el.dataset.edSlot = String(idx);
  });

  const slideTitleMeta = sources.map((s) => {
    const orig = s.dataset.title || "";
    const m = orig.match(/^(\d+\s+|表紙[：:])/);
    const heading = s.querySelector("h2.slide-title, h1.hero-title, h2.hero-title");
    const origHeading = heading ? heading.textContent.replace(/\s+/g, " ").trim() : "";
    return { slide: s, prefix: m ? m[1] : "", orig, origHeading };
  });

  const read = (el) => [el.textContent, el.style.fontSize || ""];
  const same = (a, b) => a[0] === b[0] && a[1] === b[1];

  const write = (el, pair) => {
    if (same(read(el), pair)) return;
    el.textContent = pair[0];
    if (pair[1]) {
      el.style.fontSize = pair[1];
    } else {
      el.style.removeProperty("font-size");
      if (!el.getAttribute("style")) el.removeAttribute("style");
    }
  };

  function syncSlideTitles() {
    const tocButtons = document.querySelectorAll("#toc-list button");
    let visible = 0;
    slideTitleMeta.forEach((meta, idx) => {
      const s = meta.slide;
      const button = structure[idx].omitted ? null : tocButtons[visible++];
      const heading = s.querySelector("h2.slide-title, h1.hero-title, h2.hero-title");
      if (!heading) return;
      const cleanHeading = heading.textContent.replace(/\s+/g, " ").trim();
      if (!cleanHeading) return;
      const nextTitle = cleanHeading === meta.origHeading
        ? meta.orig
        : `${meta.prefix}${cleanHeading}`;
      if (s.dataset.title === nextTitle) return;
      s.dataset.title = nextTitle;
      if (button && s === slides[idx]) {
        button.querySelector(".num + span").textContent = nextTitle;
      }
    });
  }

  const originals = all.map(read);
  const stored = originals.map((a) => a.slice());
  const originalTitle = document.title;
  const changeEl = document.querySelector("#sources-dialog [data-change]");
  const previousChange = changeEl ? changeEl.textContent : "";

  const past = [];
  const future = [];
  let mode = "off"; // "off" | "edit" | "preview" | "before"
  let pick = null;
  let after = null;
  let latest = { text: originals, structure: initialStructure };
  let flash = "";
  let timer = null;
  let destination = null;
  let lastData = null;
  let busy = false;

  const active = () => mode === "edit";
  const snapshot = () => ({ text: all.map(read), structure: structure.slice() });
  const differs = (text, config) =>
    (after ? after.structure : structure).some((item, i) => !sameStructure(item, config[i])) ||
    all.some((el, i) => !same(after ? after.text[i] : read(el), text[i]));
  const changed = () => differs(latest.text, latest.structure);

  function updateCredit(doc) {
    const mod = differs(originals, initialStructure);
    const changeText = mod ? "利用者による改変あり（元の出典・権利表記は保持）" : previousChange;
    doc.querySelectorAll("#sources-dialog [data-change], .print-rights-sheet [data-change]").forEach((el) => {
      el.textContent = changeText;
    });
    const titleEl = doc.querySelector("title");
    if (titleEl) {
      titleEl.textContent = mod
        ? (originalTitle.startsWith("改変版｜") ? originalTitle : `改変版｜${originalTitle}`)
        : originalTitle;
    }
  }

  function report(msg) {
    flash = msg;
    clearTimeout(timer);
    timer = setTimeout(() => {
      flash = "";
      status();
    }, 3800);
    status();
  }

  function remember(el) {
    const i = all.indexOf(el);
    if (i < 0) return;
    const was = stored[i];
    const now = read(el);
    if (same(was, now)) return;
    stored[i] = now;
    record({ i, was, now });
  }

  function record(item) {
    past.push(item);
    if (past.length > 250) past.shift();
    future.length = 0;
    flash = "";
  }

  function finish() {
    const el = document.activeElement;
    if (el && el.hasAttribute && el.hasAttribute("data-ed-slot")) el.blur();
    if (pick) remember(pick);
  }

  function choose(el) {
    if (pick) pick.classList.remove("ed-picked");
    pick = el;
    if (pick) pick.classList.add("ed-picked");
  }

  function activeSlide() {
    return stage.querySelector("section.slide.is-active") || slides[0];
  }

  function status() {
    updateCredit(document);
    syncSlideTitles();
    editBtn.setAttribute("aria-pressed", String(mode !== "off"));
    editBtn.textContent = mode === "off" ? "編集" : "編集終了";
    if (mode === "off") return;

    const editing = active();
    structureBtn.disabled = !editing;
    const curSlide = activeSlide();
    const visible = Boolean(pick && curSlide && curSlide.contains(pick));

    get("ed-mode").textContent =
      mode === "before"
        ? "変更前（開いた時点）を表示中"
        : mode === "preview"
          ? "プレビュー表示中"
          : visible
            ? "Esc で確定 ／ 数値ボタンで標準サイズに戻す"
            : structure[slides.indexOf(curSlide)].example
              ? "差し替えた事例は「構成」で編集できます"
              : "点線の文章をクリックして編集できます";
    get("ed-dirty").textContent = changed() ? "未保存の変更あり" : "";
    get("ed-flash").textContent = flash;

    ["ed-less", "ed-size", "ed-more"].forEach((id) => {
      get(id).disabled = !editing || !visible;
    });
    get("ed-size").textContent =
      editing && visible ? `${Math.round(parseFloat(getComputedStyle(pick).fontSize))} px` : "文字";

    const hasPendingPick = Boolean(pick && !same(stored[all.indexOf(pick)], read(pick)));
    get("ed-undo").disabled = !editing || (!past.length && !hasPendingPick);
    get("ed-redo").disabled = !editing || !future.length;

    ["ed-overwrite", "ed-save-as", "ed-backup", "ed-publish"].forEach((id) => {
      get(id).disabled = busy || mode === "before";
    });

    get("ed-compare").classList.toggle("is-active", mode === "before");
    get("ed-compare").textContent = mode === "before" ? "編集に戻る" : "変更前";
    get("ed-preview").classList.toggle("is-active", mode === "preview");
    get("ed-preview").textContent = mode === "preview" ? "編集に戻る" : "プレビュー";
  }

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function caseSlide(id, example) {
    const slide = element("section", "slide");
    slide.id = id;
    slide.dataset.title = example.heading;
    slide.dataset.note = example.note;
    slide.dataset.layout = "Scenario";
    slide.dataset.compose = "center";
    const head = element("header", "slide-head");
    const title = element("h2", "slide-title", example.heading);
    title.style.overflowWrap = "anywhere";
    head.append(title);
    const body = element("div", "slide-body");
    const text = element("p", "", example.body);
    text.style.whiteSpace = "pre-wrap";
    text.style.overflowWrap = "anywhere";
    body.append(text);
    const foot = element("footer", "slide-foot");
    foot.append(element("span", "", "事例"), element("span", "slide-num"));
    slide.append(head, body, foot);
    return slide;
  }

  function setStructure(i, value) {
    const current = slides[i];
    const next = value.example ? caseSlide(current.id, value.example) : sources[i];
    if (current !== next) {
      next.classList.toggle("is-active", !value.omitted && current.classList.contains("is-active"));
      current.replaceWith(next);
      slides[i] = next;
    }
    next.toggleAttribute("data-omitted", value.omitted);
    structure[i] = value;
  }

  function refresh() {
    document.dispatchEvent(new Event("deck:refresh"));
    stage.querySelectorAll("button[data-toggle-target]").forEach((btn) => {
      btn.disabled = active();
    });
  }

  function restore(text, config) {
    all.forEach((el, i) => write(el, text[i]));
    let updated = false;
    config.forEach((value, i) => {
      if (sameStructure(value, structure[i])) return;
      setStructure(i, value);
      updated = true;
    });
    if (updated) refresh();
  }

  const structureBtn = element("button", "ed-btn", "構成");
  structureBtn.id = "ed-structure";
  structureBtn.type = "button";
  structureBtn.setAttribute("aria-haspopup", "dialog");
  structureBtn.dataset.editorOnly = "";
  get("ed-compare").before(structureBtn);

  const dialog = element("dialog", "deck-dialog");
  dialog.id = "ed-structure-dialog";
  dialog.dataset.editorOnly = "";
  dialog.setAttribute("aria-labelledby", "ed-structure-heading");
  const header = element("div", "dialog-head");
  const title = element("h2", "", "スライドの構成");
  title.id = "ed-structure-heading";
  const cancel = element("button", "ed-btn", "キャンセル");
  cancel.addEventListener("click", () => dialog.close());
  header.append(title, cancel);
  const panel = element("div", "dialog-body");
  dialog.append(header, panel);
  document.body.append(dialog);

  function field(parent, id, caption, tag, checkbox = false) {
    const label = element("label", checkbox ? "ed-check" : "ed-field");
    const control = element(tag);
    control.id = id;
    if (checkbox) {
      control.type = "checkbox";
      label.append(control, caption);
    } else {
      label.append(caption, control);
    }
    parent.append(label);
    return control;
  }

  const selector = field(panel, "ed-slide", "管理番号と見出し", "select");
  selector.autofocus = true;
  const visible = field(panel, "ed-visible", "このスライドを表示・印刷・配布する", "input", true);
  const replace = field(panel, "ed-case", "事例に差し替える（チェックを外すと元の内容に戻ります）", "input", true);
  const fields = element("fieldset", "ed-fields");
  fields.append(element("legend", "", "事例の内容"));
  const heading = field(fields, "ed-heading", "見出し", "input");
  const body = field(fields, "ed-body", "本文", "textarea");
  body.rows = 5;
  const note = field(fields, "ed-note", "講師ノート（配布用にも残ります）", "textarea");
  const apply = element("button", "ed-btn is-primary", "適用");
  apply.id = "ed-apply";
  panel.append(fields, element("p", "", "編集用には元の内容と非表示のスライドも保存されます。個人情報や非公開情報は入力しないでください。"), apply);

  function showFields() {
    fields.hidden = !replace.checked;
  }

  function selectSlide() {
    const { omitted, example } = structure[selector.selectedIndex];
    visible.checked = !omitted;
    visible.setCustomValidity("");
    replace.checked = Boolean(example);
    heading.value = example?.heading ?? "";
    body.value = example?.body ?? "";
    note.value = example?.note ?? "";
    showFields();
  }

  selector.addEventListener("change", selectSlide);
  replace.addEventListener("change", showFields);
  structureBtn.addEventListener("click", () => {
    finish();
    choose(null);
    selector.replaceChildren(...slides.map((slide, i) => {
      const state = structure[i];
      const label = `${state.omitted ? "【非表示】" : ""}${state.example ? "【事例】" : ""}`;
      const key = slide.id || String(i + 1);
      return new Option(`${key} ${label}${slide.dataset.title}`, key);
    }));
    selector.selectedIndex = slides.indexOf(activeSlide());
    selectSlide();
    dialog.showModal();
  });

  apply.addEventListener("click", () => {
    const i = selector.selectedIndex;
    const was = structure[i];
    const last = !visible.checked && !structure.some((s, j) => j !== i && !s.omitted);
    visible.setCustomValidity(last ? "少なくとも1枚は表示してください。" : "");
    if (!visible.reportValidity()) return;
    if (replace.checked) {
      for (const input of [heading, body]) {
        input.setCustomValidity(input.value.trim() ? "" : "入力してください。");
        if (!input.reportValidity()) return;
      }
    }
    const now = {
      omitted: !visible.checked,
      example: replace.checked ? { heading: heading.value.trim(), body: body.value, note: note.value } : null,
    };
    dialog.close();
    if (sameStructure(was, now)) return;
    record({ structure: true, i, was, now });
    setStructure(i, now);
    refresh();
    report(`管理番号 ${selector.value} の構成を変更しました`);
  });

  function setMode(next) {
    finish();
    choose(null);
    flash = "";

    if (mode === "before" && after) {
      restore(after.text, after.structure);
      after = null;
    }
    if (next === "before") {
      after = snapshot();
      restore(originals, initialStructure);
    }

    mode = next;
    bar.hidden = next === "off";
    document.body.classList.toggle("ed-writing", active());

    stage.querySelectorAll("button[data-toggle-target]").forEach((btn) => {
      btn.disabled = active();
    });

    all.forEach((el) => {
      if (active()) {
        el.setAttribute("contenteditable", "plaintext-only");
        el.spellcheck = false;
      } else {
        el.removeAttribute("contenteditable");
      }
    });
    status();
  }

  function historyStep(back) {
    finish();
    const from = back ? past : future;
    const to = back ? future : past;
    const item = from.pop();
    if (!item) return;
    const val = back ? item.was : item.now;
    to.push(item);
    if (item.structure) {
      choose(null);
      setStructure(item.i, val);
      refresh();
    } else {
      const el = all[item.i];
      write(el, val);
      stored[item.i] = val;
      choose(el);
    }
    status();
  }

  function adjustSize(delta) {
    finish();
    if (!pick) return;
    if (delta === 0) {
      pick.style.removeProperty("font-size");
      if (!pick.getAttribute("style")) pick.removeAttribute("style");
    } else {
      const px = parseFloat(getComputedStyle(pick).fontSize);
      const next = Math.max(12, Math.min(110, Math.round(px) + delta));
      pick.style.fontSize = `${next}px`;
    }
    remember(pick);
    status();
  }

  /**
   * 現在のドキュメントから実行時の一時DOM状態を完全にリセットしたHTML文字列を生成する。
   * publicCopy === true の場合は編集用UI・スタイル・スクリプトをすべて除去して配布用HTMLにする。
   */
  function serializeDocument(publicCopy) {
    syncSlideTitles();
    const out = root.cloneNode(true);
    out.querySelector("#ed-structure-dialog").remove();
    out.querySelector("#ed-structure").remove();
    if (publicCopy) {
      out.querySelectorAll("section.slide[data-omitted]").forEach((s) => s.remove());
      // ページ外の原稿コメントにも、非表示にした事例名が含まれる場合がある。
      const comments = document.createTreeWalker(out.querySelector("#stage"), NodeFilter.SHOW_COMMENT);
      const remove = [];
      while (comments.nextNode()) remove.push(comments.currentNode);
      remove.forEach((comment) => comment.remove());
    }

    // 1. <html> / <body> の実行時状態を初期値へ戻す
    out.className = "no-js";
    out.setAttribute("data-view", "study");
    out.removeAttribute("data-reveal-all");
    out.removeAttribute("data-print-format");
    out.removeAttribute("style");
    const outBody = out.querySelector("body");
    if (outBody) outBody.classList.remove("ed-writing");
    const outPrintPageStyle = out.querySelector("#print-page-style");
    if (outPrintPageStyle) outPrintPageStyle.textContent = "@page { size: 338.667mm 190.5mm; margin: 0; }";

    // 2. ステージのズーム・配置スタイルを除去
    const outStage = out.querySelector("#stage");
    if (outStage) outStage.removeAttribute("style");

    // 3. スライドのアクティブ状態を先頭スライド（0番目）にリセット
    const outSlides = Array.from(outStage.querySelectorAll("section.slide"));
    const included = outSlides.filter((s) => !s.hasAttribute("data-omitted"));
    const backups = [];
    outSlides.forEach((s, i) => {
      s.classList.toggle("is-active", s === included[0]);
      s.removeAttribute("style");
      if (!publicCopy && structure[i].example) {
        // 原稿の演習や編集状態も同じ初期化処理に通し、最後に template へ移す。
        const source = sources[i].cloneNode(true);
        source.classList.remove("is-active");
        source.removeAttribute("style");
        outBody.append(source);
        backups.push({ slide: s, source });
      }
    });

    // 4. 段階表示（data-step）・SVGフォーカス状態・inert を初期未展開へリセット
    out.querySelectorAll("[data-step]").forEach((el) => {
      el.classList.remove("is-visible");
      el.removeAttribute("inert");
    });
    out.querySelectorAll("[inert]").forEach((el) => {
      el.removeAttribute("inert");
    });
    out.querySelectorAll(".is-focus, .is-lit, .is-dim").forEach((el) => {
      el.classList.remove("is-focus", "is-lit", "is-dim");
    });

    // 5. インタラクティブ実演・回答トグルを初期閉状態へリセット
    out.querySelectorAll("button[data-toggle-target]").forEach((btn) => {
      btn.disabled = false;
      btn.setAttribute("aria-expanded", "false");
      const labelEl = btn.querySelector("[data-toggle-label]") || btn;
      if (btn.dataset.labelOpen) labelEl.textContent = btn.dataset.labelOpen;
      const targetId = btn.dataset.toggleTarget;
      const target = targetId ? out.querySelector(`#${CSS.escape(targetId)}`) : null;
      if (target) {
        if (btn.dataset.toggleClass) {
          target.classList.remove(btn.dataset.toggleClass);
        } else {
          target.setAttribute("hidden", "");
        }
      }
    });

    // 6. 動的生成された目次・ノート・ダイアログ・ツールバー状態を初期化
    const outToc = out.querySelector("#toc-list");
    if (outToc) outToc.replaceChildren();
    const outNotes = out.querySelector("#notes-drawer");
    if (outNotes) outNotes.setAttribute("hidden", "");
    const outRmNotice = out.querySelector("#reduced-motion-notice");
    if (outRmNotice) outRmNotice.setAttribute("hidden", "");
    const outNotesBody = out.querySelector("#notes-body");
    if (outNotesBody) outNotesBody.textContent = "";
    out.querySelectorAll("dialog[open]").forEach((d) => d.removeAttribute("open"));
    const outCounter = out.querySelector("#counter");
    if (outCounter) outCounter.textContent = `1 / ${included.length}`;
    const outProgress = out.querySelector("#progress-fill");
    if (outProgress) outProgress.removeAttribute("style");
    const outStepBadge = out.querySelector("#step-badge");
    if (outStepBadge) outStepBadge.setAttribute("hidden", "");
    const outModeBtn = out.querySelector("#btn-mode");
    if (outModeBtn) {
      outModeBtn.setAttribute("aria-pressed", "false");
      outModeBtn.textContent = "縦スクロール表示へ";
    }
    const outMenuBtn = out.querySelector("#btn-menu-toggle");
    if (outMenuBtn) outMenuBtn.setAttribute("aria-expanded", "false");
    const outControls = out.querySelector("#toolbar-controls");
    if (outControls) outControls.classList.remove("is-open");
    const outRevealBtn = out.querySelector("#btn-reveal");
    if (outRevealBtn) {
      outRevealBtn.setAttribute("aria-pressed", "true");
      outRevealBtn.textContent = "段階表示：ON";
      outRevealBtn.title = "図や文章を順番に表示する機能です";
    }
    const outNotesBtn = out.querySelector("#btn-notes");
    if (outNotesBtn) outNotesBtn.setAttribute("aria-pressed", "false");

    // 7. 編集属性・選択ハイライトを除去
    out.querySelectorAll("[data-ed-slot]").forEach((el) => {
      el.removeAttribute("contenteditable");
      el.removeAttribute("spellcheck");
      el.removeAttribute("data-ed-slot");
      el.classList.remove("ed-picked");
    });

    document.dispatchEvent(new CustomEvent("deck:serialize", { detail: out }));
    backups.forEach(({ slide, source }) => {
      const backup = element("template");
      backup.dataset.editorOnly = "";
      backup.dataset.edSource = "";
      backup.content.append(source);
      slide.append(backup);
    });

    // 8. 改変クレジット更新
    updateCredit(out);

    // 9. 配布用出力時は編集プラグイン一式を除去、編集用保存時はバーを閉じた状態に初期化
    if (publicCopy) {
      out.querySelectorAll("[data-editor-only]").forEach((n) => n.remove());
    } else {
      const outBar = out.querySelector("#editor-bar");
      if (outBar) outBar.setAttribute("hidden", "");
      const outEditBtn = out.querySelector("#btn-edit");
      if (outEditBtn) {
        outEditBtn.setAttribute("aria-pressed", "false");
        outEditBtn.textContent = "編集";
      }
      ["ed-dirty", "ed-flash", "ed-dest"].forEach((id) => {
        const el = out.querySelector(`#${id}`);
        if (el) el.textContent = "";
      });
    }

    return `<!DOCTYPE html>\n${out.outerHTML}`;
  }

  function suggestFilename(publicCopy) {
    let base = "slides";
    try {
      const rawName = decodeURIComponent(location.pathname.split("/").pop() || "");
      if (rawName) {
        base = rawName.replace(/\.html?$/i, "").replace(/_(?:view|edit)$/i, "");
      }
    } catch {
      /* ignore */
    }
    return publicCopy ? `${base}_view.html` : `${base}.html`;
  }

  async function saveFile(publicCopy, action = "overwrite") {
    if (busy || mode === "before") return;
    finish();

    const empty = all.some((el) =>
      (!publicCopy || (el.isConnected && !el.closest("[data-omitted]"))) && !el.textContent.trim()
    );
    if (empty && !confirm("空白になった文章があります。このまま保存しますか？")) return;

    const data = serializeDocument(publicCopy);
    const saved = snapshot();
    const blob = new Blob([data], { type: "text/html;charset=utf-8" });

    if (publicCopy || action === "download") {
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = suggestFilename(publicCopy);
      document.body.append(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 30000);
      report(
        publicCopy
          ? "配布用HTML（閲覧専用）のダウンロードを開始しました"
          : "編集用コピーのダウンロードを開始しました"
      );
      return;
    }

    if (typeof window.showSaveFilePicker !== "function") {
      alert("このブラウザでは直接上書き保存が使えません。「コピーを取得」から編集用HTMLをダウンロードしてください。");
      return;
    }

    busy = true;
    status();
    let stream = null;
    try {
      const existing = action === "overwrite" && destination;
      let handle = existing;
      if (!handle) {
        handle = await window.showSaveFilePicker({
          suggestedName: suggestFilename(false),
          types: [{ description: "編集用HTML", accept: { "text/html": [".html", ".htm"] } }],
          excludeAcceptAllOption: true,
        });
      }
      if (!/\.html?$/i.test(handle.name)) {
        alert("保存ファイル名の末尾は .html にしてください。");
        return;
      }
      const currentFile = await handle.getFile();
      if (existing && (await currentFile.text()) !== lastData) {
        alert("保存先ファイルが外部で変更されたため上書きを中止しました。「別名で保存」を使ってください。");
        return;
      }
      if (!existing && currentFile.size && !confirm(`「${handle.name}」を上書き保存しますか？`)) {
        return;
      }
      stream = await handle.createWritable();
      await stream.write(blob);
      await stream.close();
      stream = null;
      destination = handle;
      lastData = data;
      latest = saved;
      get("ed-dest").textContent = `保存先: ${handle.name}`;
      report("保存しました");
    } catch (err) {
      if (stream) {
        try { await stream.abort(); } catch { /* ignore */ }
      }
      if (err && err.name === "AbortError" && !stream) {
        report("保存をキャンセルしました");
      } else {
        alert("保存を完了できませんでした。「別名で保存」または「コピーを取得」をお試しください。");
      }
    } finally {
      busy = false;
      status();
    }
  }

  /* Events */
  editBtn.addEventListener("click", () => {
    setMode(mode === "off" ? "edit" : "off");
  });

  stage.addEventListener("focusin", (e) => {
    if (!active() || !e.target.hasAttribute("data-ed-slot")) return;
    choose(e.target);
    status();
  });

  stage.addEventListener("focusout", (e) => {
    if (!active() || !e.target.hasAttribute("data-ed-slot")) return;
    const el = e.target;
    if (el.childElementCount) el.textContent = el.innerText.replace(/\n$/, "");
    remember(el);
    status();
  });

  stage.addEventListener("input", (e) => {
    if (!active() || !e.target.hasAttribute("data-ed-slot")) return;
    flash = "";
    if (!e.isComposing) status();
  });

  stage.addEventListener("drop", (e) => {
    if (active()) e.preventDefault();
  });

  document.addEventListener(
    "keydown",
    (e) => {
      if (e.isComposing || e.keyCode === 229 || document.querySelector("dialog[open]")) return;
      const key = e.key.toLowerCase();
      const ctrl = e.ctrlKey || e.metaKey;
      const field = e.target && e.target.closest ? e.target.closest("[data-ed-slot][contenteditable]") : null;

      if (active() && ctrl && (key === "z" || key === "y")) {
        e.stopImmediatePropagation();
        e.preventDefault();
        if (!e.repeat) historyStep(key === "z" && !e.shiftKey);
        return;
      }
      if (field) {
        e.stopImmediatePropagation();
        if (key === "escape") {
          e.preventDefault();
          finish();
          choose(null);
          status();
        } else if (ctrl && key === "s") {
          e.preventDefault();
          saveFile(false, e.shiftKey ? "as" : "overwrite");
        }
        return;
      }
      if (mode !== "off" && ctrl && key === "s") {
        e.preventDefault();
        if (mode !== "before") saveFile(false, e.shiftKey ? "as" : "overwrite");
        return;
      }
      if (mode !== "off" && key === "escape" && !ctrl && !e.altKey) {
        e.preventDefault();
        e.stopImmediatePropagation();
        setMode(mode === "edit" ? "off" : "edit");
      }
    },
    true
  );

  get("ed-undo").addEventListener("click", () => historyStep(true));
  get("ed-redo").addEventListener("click", () => historyStep(false));
  get("ed-less").addEventListener("click", () => adjustSize(-1));
  get("ed-more").addEventListener("click", () => adjustSize(1));
  get("ed-size").addEventListener("click", () => adjustSize(0));
  get("ed-compare").addEventListener("click", () => setMode(mode === "before" ? "edit" : "before"));
  get("ed-preview").addEventListener("click", () => setMode(mode === "preview" ? "edit" : "preview"));
  get("ed-overwrite").addEventListener("click", () => saveFile(false, "overwrite"));
  get("ed-save-as").addEventListener("click", () => saveFile(false, "as"));
  get("ed-backup").addEventListener("click", () => saveFile(false, "download"));
  get("ed-publish").addEventListener("click", () => saveFile(true));
  get("ed-leave").addEventListener("click", () => setMode("off"));
  get("ed-help").addEventListener("click", () => {
    if (helpDialog && typeof helpDialog.showModal === "function") helpDialog.showModal();
  });

  window.addEventListener("beforeprint", () => updateCredit(document));
  const sourcesBtn = get("btn-sources");
  if (sourcesBtn) sourcesBtn.addEventListener("click", () => updateCredit(document), true);

  if (counter) {
    new MutationObserver(() => {
      choose(null);
      requestAnimationFrame(status);
    }).observe(counter, { childList: true });
  }

  window.addEventListener("beforeunload", (e) => {
    if (busy || changed()) {
      e.preventDefault();
      e.returnValue = "";
    }
  });
})();
