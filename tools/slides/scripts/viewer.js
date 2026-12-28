(() => {
  "use strict";

  const root = document.documentElement;
  root.classList.remove("no-js");
  root.classList.add("js-ready");

  const visibleSlides = () => Array.from(document.querySelectorAll("#stage section.slide:not([data-omitted])"));
  let slides = visibleSlides();
  if (slides.length === 0) return;

  const toolbar = document.getElementById("toolbar");
  const viewport = document.getElementById("main-content");
  const counter = document.getElementById("counter");
  const stepBadge = document.getElementById("step-badge");
  const progressFill = document.getElementById("progress-fill");
  const themeSelect = document.getElementById("theme-select");
  const btnMode = document.getElementById("btn-mode");
  const btnMenuToggle = document.getElementById("btn-menu-toggle");
  const btnPrev = document.getElementById("btn-prev");
  const btnNext = document.getElementById("btn-next");
  const btnReveal = document.getElementById("btn-reveal");
  const btnToc = document.getElementById("btn-toc");
  const btnNotes = document.getElementById("btn-notes");
  const btnNotesClose = document.getElementById("btn-notes-close");
  const btnFs = document.getElementById("btn-fs");
  const btnPrint = document.getElementById("btn-print");
  const btnSources = document.getElementById("btn-sources");
  const tocDialog = document.getElementById("toc-dialog");
  const tocList = document.getElementById("toc-list");
  const printDialog = document.getElementById("print-dialog");
  const btnPrintExec = document.getElementById("btn-print-exec");
  const printPageStyle = document.getElementById("print-page-style");
  const rmNotice = document.getElementById("reduced-motion-notice");
  const btnRmNoticeClose = document.getElementById("btn-rm-notice-close");
  const sourcesDialog = document.getElementById("sources-dialog");
  const notesDrawer = document.getElementById("notes-drawer");
  const notesTitle = document.getElementById("notes-title");
  const notesBody = document.getElementById("notes-body");

  const reducedMotionMq = window.matchMedia("(prefers-reduced-motion: reduce)");
  const prefersReduced = () => reducedMotionMq.matches;
  const shouldAutoStudy = () => window.innerWidth <= 768 || window.innerHeight < 520;
  const showLayoutLabels = root.dataset.showLayoutLabels === "true";

  let current = 0;
  let currentStep = 0;
  let manualMode = null;
  let revealAll = false;
  let printSnapshot = null;
  let rmNoticeDismissed = false;
  let printFormat = "16-9";

  let hasStepSlides = slides.some((s) => s.querySelector("[data-step]") !== null);

  function syncRevealButton() {
    if (!btnReveal) return;
    if (prefersReduced()) {
      btnReveal.textContent = "段階表示：OFF（端末設定）";
      btnReveal.removeAttribute("aria-pressed");
      btnReveal.title = "端末の「動きを減らす」設定により段階表示が無効になっています（クリックで案内を表示）";
    } else if (revealAll) {
      btnReveal.textContent = "段階表示：OFF";
      btnReveal.setAttribute("aria-pressed", "false");
      btnReveal.title = "図や文章を順番に表示する機能です（クリックで段階表示に戻す）";
    } else {
      btnReveal.textContent = "段階表示：ON";
      btnReveal.setAttribute("aria-pressed", "true");
      btnReveal.title = "図や文章を順番に表示する機能です（クリックで一括表示に切替）";
    }
  }

  function syncReducedMotionNotice() {
    if (!rmNotice) return;
    if (prefersReduced() && hasStepSlides && !rmNoticeDismissed) {
      rmNotice.hidden = false;
    } else {
      rmNotice.hidden = true;
    }
    syncRevealButton();
  }

  function applyPrintFormat(fmt) {
    printFormat = fmt === "a4" ? "a4" : "16-9";
    root.dataset.printFormat = printFormat;
    if (printPageStyle) {
      printPageStyle.textContent = printFormat === "a4"
        ? "@page { size: A4 landscape; margin: 0; }"
        : "@page { size: 338.667mm 190.5mm; margin: 0; }";
    }
    if (printDialog) {
      printDialog.querySelectorAll('input[name="print-format"]').forEach((inp) => {
        inp.checked = inp.value === printFormat;
      });
    }
  }

  function getMaxStep(slide) {
    let max = 0;
    slide.querySelectorAll("[data-step]").forEach((el) => {
      const n = Number(el.dataset.step) || 0;
      if (n > max) max = n;
    });
    return max;
  }

  function getInitialStep(slide) {
    const maxStep = getMaxStep(slide);
    if (maxStep === 0) return 0;
    if (slide.dataset.stepStart !== undefined) {
      const parsed = Number(slide.dataset.stepStart);
      if (!Number.isNaN(parsed)) return Math.max(0, Math.min(maxStep, parsed));
    }
    return 1;
  }

  function applyScale() {
    if (root.dataset.view !== "present" || !viewport) {
      root.style.setProperty("--stage-scale", "1");
      return;
    }
    const rect = viewport.getBoundingClientRect();
    const availW = Math.max(160, rect.width - 24);
    const availH = Math.max(90, rect.height - 24);
    const s = Math.max(0.1, Math.min(availW / 1600, availH / 900, 1.35));
    root.style.setProperty("--stage-scale", s.toFixed(4));
  }

  function syncSteps(slide) {
    const maxStep = getMaxStep(slide);
    const full = revealAll || prefersReduced() || root.dataset.view === "study";
    const effStep = full ? maxStep : currentStep;

    slide.querySelectorAll("[data-step]").forEach((el) => {
      const n = Number(el.dataset.step) || 0;
      const visible = n <= effStep;
      el.classList.toggle("is-visible", visible);
      el.classList.toggle("is-focus", !full && maxStep > 0 && n === effStep);
      el.inert = !visible;
    });

    if (slide.dataset.svgSync === "layers") {
      slide.querySelectorAll("[data-svg-layer]").forEach((g) => {
        const lid = Number(g.dataset.svgLayer) || 0;
        const dim = !full && effStep > 0 && lid !== effStep;
        const lit = !full && effStep > 0 && lid === effStep;
        g.classList.toggle("is-dim", dim);
        g.classList.toggle("is-lit", lit);
      });
    }

    if (stepBadge) {
      if (root.dataset.view === "present" && maxStep > 0 && !full) {
        stepBadge.hidden = false;
        stepBadge.textContent = `Step ${effStep}/${maxStep}`;
      } else {
        stepBadge.hidden = true;
      }
    }
  }

  function renderSlide() {
    slides.forEach((s, idx) => {
      s.classList.toggle("is-active", idx === current);
    });
    const slide = slides[current];
    syncSteps(slide);

    if (root.dataset.view === "present") {
      document.querySelectorAll("button[data-toggle-target]").forEach((btn) => {
        if (!slide.contains(btn)) setToggleState(btn, false);
      });
    }

    if (counter) counter.textContent = `${current + 1} / ${slides.length}`;
    if (progressFill) progressFill.style.inlineSize = `${((current + 1) / slides.length) * 100}%`;

    const maxStep = getMaxStep(slide);
    const initialStep = getInitialStep(slide);
    const isStudy = root.dataset.view === "study";
    if (btnPrev) btnPrev.disabled = isStudy ? current === 0 : (current === 0 && currentStep <= initialStep);
    const atEnd = isStudy
      ? current === slides.length - 1
      : (current === slides.length - 1 && (revealAll || prefersReduced() || currentStep >= maxStep));
    if (btnNext) btnNext.disabled = atEnd;

    if (notesTitle) {
      const layoutLabel = (showLayoutLabels && slide.dataset.layout) ? `：${slide.dataset.layout}` : "";
      notesTitle.textContent = `発表者ノート（${current + 1} / ${slides.length}${layoutLabel}）`;
    }
    if (notesBody) {
      notesBody.textContent = slide.dataset.note || "（このスライドの発表者ノートはありません）";
    }

    if (tocList) {
      tocList.querySelectorAll(".toc-btn").forEach((b, idx) => {
        b.setAttribute("aria-current", idx === current ? "true" : "false");
      });
    }
  }

  function closeMobileMenu() {
    if (!toolbar || !btnMenuToggle) return;
    toolbar.classList.remove("is-menu-open");
    btnMenuToggle.setAttribute("aria-expanded", "false");
    btnMenuToggle.textContent = "メニュー ▾";
  }

  function setMode(mode, isManual = false) {
    if (isManual) manualMode = mode;
    root.dataset.view = mode;
    const isStudy = mode === "study";
    if (btnMode) {
      btnMode.setAttribute("aria-pressed", String(isStudy));
      btnMode.textContent = isStudy ? "スライド表示へ" : "縦スクロール表示へ";
      btnMode.title = isStudy ? "1枚ずつ切り替えるプレゼン表示へ戻る" : "全スライドを縦に並べて閲覧（スマホ・復習向け）";
    }
    if (btnReveal) btnReveal.hidden = isStudy;
    if (btnFs) btnFs.hidden = isStudy;
    closeMobileMenu();
    applyScale();
    requestAnimationFrame(applyScale);
    renderSlide();
    if (isStudy && slides[current]) {
      slides[current].scrollIntoView({ block: "start" });
    }
  }

  function goToSlide(index, stepMode = "initial") {
    const nextIdx = Math.max(0, Math.min(slides.length - 1, index));
    current = nextIdx;
    const maxStep = getMaxStep(slides[current]);
    currentStep = stepMode === "full" ? maxStep : getInitialStep(slides[current]);
    renderSlide();
    if (root.dataset.view === "study") {
      slides[current].scrollIntoView({ behavior: prefersReduced() ? "auto" : "smooth", block: "start" });
    }
  }

  function nextAction() {
    if (root.dataset.view === "study") {
      goToSlide(current + 1, "initial");
      return;
    }
    const maxStep = getMaxStep(slides[current]);
    if (!revealAll && !prefersReduced() && currentStep < maxStep) {
      currentStep += 1;
      renderSlide();
    } else if (current < slides.length - 1) {
      goToSlide(current + 1, "initial");
    }
  }

  function prevAction() {
    if (root.dataset.view === "study") {
      goToSlide(current - 1, "initial");
      return;
    }
    const initialStep = getInitialStep(slides[current]);
    if (!revealAll && !prefersReduced() && currentStep > initialStep) {
      currentStep -= 1;
      renderSlide();
    } else if (current > 0) {
      goToSlide(current - 1, "full");
    }
  }

  /* Generic accessible reveal/demo toggles (data-toggle-target / data-toggle-class) */
  function setToggleState(btn, open) {
    const targetId = btn.dataset.toggleTarget;
    const target = targetId ? document.getElementById(targetId) : null;
    if (!target) return;
    btn.setAttribute("aria-expanded", String(open));
    const cls = btn.dataset.toggleClass;
    if (cls) {
      target.classList.toggle(cls, open);
    } else {
      target.hidden = !open;
    }
    const labelEl = btn.querySelector("[data-toggle-label]") || btn;
    const openLabel = btn.dataset.labelOpen;
    const closeLabel = btn.dataset.labelClose;
    if (openLabel && closeLabel) {
      labelEl.textContent = open ? closeLabel : openLabel;
    }
  }

  viewport?.addEventListener("click", (event) => {
    const btn = event.target.closest("button[data-toggle-target]");
    if (btn) setToggleState(btn, btn.getAttribute("aria-expanded") !== "true");
  });

  function populateToc() {
    if (!tocList) return;
    tocList.replaceChildren();
    document.getElementById("toc-heading").textContent = `スライド目次（全${slides.length}枚）`;
    slides.forEach((s, idx) => {
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "toc-btn";

      const numSpan = document.createElement("span");
      numSpan.className = "num";
      numSpan.style.minInlineSize = "28px";
      numSpan.style.fontWeight = "800";
      numSpan.textContent = String(idx + 1).padStart(2, "0");

      const titleSpan = document.createElement("span");
      titleSpan.textContent = s.dataset.title || `スライド ${idx + 1}`;

      btn.appendChild(numSpan);
      btn.appendChild(titleSpan);

      if (showLayoutLabels && s.dataset.layout) {
        const badgeSpan = document.createElement("span");
        badgeSpan.className = "badge badge-theme";
        badgeSpan.style.marginInlineStart = "auto";
        badgeSpan.style.fontSize = "12px";
        badgeSpan.textContent = s.dataset.layout;
        btn.appendChild(badgeSpan);
      }

      btn.addEventListener("click", () => {
        tocDialog?.close();
        goToSlide(idx, "initial");
        const destination = slides[idx];
        destination.tabIndex = -1;
        destination.focus({ preventScroll: true });
      });
      li.appendChild(btn);
      tocList.appendChild(li);
    });
  }
  populateToc();

  document.addEventListener("deck:refresh", () => {
    const previous = slides[current];
    previous.classList.remove("is-active");
    slides = visibleSlides();
    slides.forEach((slide, i) => {
      const number = slide.querySelector(".slide-num");
      if (number) number.textContent = `${String(i + 1).padStart(2, "0")} / ${slides.length}`;
    });
    hasStepSlides = slides.some((s) => s.querySelector("[data-step]") !== null);
    syncReducedMotionNotice();
    populateToc();
    observeSlides();
    const index = slides.findIndex((s) => s === previous || (s.id && s.id === previous.id));
    goToSlide(index < 0 ? current : index);
  });

  /* Controls */
  themeSelect?.addEventListener("change", (e) => {
    root.dataset.theme = e.target.value;
  });

  btnMode?.addEventListener("click", () => {
    setMode(root.dataset.view === "present" ? "study" : "present", true);
  });

  btnMenuToggle?.addEventListener("click", () => {
    const open = toolbar.classList.toggle("is-menu-open");
    btnMenuToggle.setAttribute("aria-expanded", String(open));
    btnMenuToggle.textContent = open ? "メニュー ▴" : "メニュー ▾";
    requestAnimationFrame(applyScale);
  });

  btnNext?.addEventListener("click", nextAction);
  btnPrev?.addEventListener("click", prevAction);

  btnReveal?.addEventListener("click", () => {
    if (prefersReduced()) {
      if (rmNotice) {
        rmNoticeDismissed = false;
        rmNotice.hidden = false;
      }
      syncRevealButton();
      return;
    }
    revealAll = !revealAll;
    root.dataset.revealAll = String(revealAll);
    syncRevealButton();
    renderSlide();
  });

  btnToc?.addEventListener("click", () => {
    closeMobileMenu();
    tocDialog?.showModal();
  });

  btnSources?.addEventListener("click", () => {
    closeMobileMenu();
    sourcesDialog?.showModal();
  });

  btnNotes?.addEventListener("click", () => {
    if (!notesDrawer) return;
    const open = notesDrawer.hidden;
    notesDrawer.hidden = !open;
    btnNotes.setAttribute("aria-pressed", String(open));
  });

  btnNotesClose?.addEventListener("click", () => {
    if (!notesDrawer || !btnNotes) return;
    notesDrawer.hidden = true;
    btnNotes.setAttribute("aria-pressed", "false");
    btnNotes.focus();
  });

  btnFs?.addEventListener("click", () => {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen?.().catch(() => {});
    } else {
      document.exitFullscreen?.().catch(() => {});
    }
  });

  btnRmNoticeClose?.addEventListener("click", () => {
    rmNoticeDismissed = true;
    if (rmNotice) rmNotice.hidden = true;
  });

  btnPrint?.addEventListener("click", () => {
    closeMobileMenu();
    if (printDialog?.showModal) {
      applyPrintFormat(printFormat);
      printDialog.showModal();
    } else {
      applyPrintFormat(printFormat);
      window.print();
    }
  });

  btnPrintExec?.addEventListener("click", () => {
    const chosen = printDialog?.querySelector('input[name="print-format"]:checked')?.value || "16-9";
    applyPrintFormat(chosen);
    printDialog?.close();
    requestAnimationFrame(() => window.print());
  });

  document.querySelectorAll("[data-close-dialog]").forEach((b) => {
    b.addEventListener("click", () => b.closest("dialog")?.close());
  });

  [tocDialog, printDialog, sourcesDialog].filter(Boolean).forEach((d) => {
    d.addEventListener("click", (e) => {
      if (e.target === d) d.close();
    });
  });

  /* Keyboard navigation (respecting focused interactive controls & modifiers) */
  document.addEventListener("keydown", (e) => {
    if (e.defaultPrevented || document.querySelector("dialog[open]")) return;
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    const target = e.target instanceof Element ? e.target : null;
    if (target?.closest("select, input, textarea, [contenteditable='true']")) return;
    const isInteractive = Boolean(target?.closest("button, a, summary, [role='button']"));

    if (e.key === " ") {
      if (isInteractive) return;
      if (root.dataset.view === "present") {
        e.preventDefault();
        nextAction();
      }
    } else if (e.key === "ArrowRight" || e.key === "PageDown") {
      if (root.dataset.view === "present") {
        e.preventDefault();
        nextAction();
      }
    } else if (e.key === "ArrowLeft" || e.key === "PageUp") {
      if (root.dataset.view === "present") {
        e.preventDefault();
        prevAction();
      }
    } else if (e.key === "Home") {
      if (root.dataset.view === "present") {
        e.preventDefault();
        goToSlide(0, "initial");
      }
    } else if (e.key === "End") {
      if (root.dataset.view === "present") {
        e.preventDefault();
        goToSlide(slides.length - 1, "initial");
      }
    }
  });

  /* Touch swipe navigation in Presentation mode */
  let touchStartX = null;
  let touchStartY = null;
  viewport?.addEventListener("touchstart", (e) => {
    touchStartX = null;
    if (root.dataset.view !== "present" || e.touches.length !== 1 ||
        e.target.closest("button, select, input, textarea, [contenteditable='true']")) return;
    const t = e.touches[0];
    touchStartX = t.clientX;
    touchStartY = t.clientY;
  }, { passive: true });

  viewport?.addEventListener("touchend", (e) => {
    if (root.dataset.view !== "present" || touchStartX === null || e.changedTouches.length !== 1) return;
    const t = e.changedTouches[0];
    const dx = t.clientX - touchStartX;
    const dy = t.clientY - touchStartY;
    touchStartX = null;
    touchStartY = null;
    if (Math.abs(dx) >= 48 && Math.abs(dx) > Math.abs(dy) * 1.3) {
      if (dx < 0) nextAction();
      else prevAction();
    }
  }, { passive: true });

  /* Print state preservation */
  window.addEventListener("beforeprint", () => {
    printSnapshot = {
      view: root.dataset.view,
      current,
      currentStep,
      revealAll,
      notesHidden: notesDrawer ? notesDrawer.hidden : true,
      scrollX: window.scrollX,
      scrollY: window.scrollY,
    };
  });

  window.addEventListener("afterprint", () => {
    if (!printSnapshot) return;
    const snap = printSnapshot;
    printSnapshot = null;
    root.dataset.view = snap.view;
    current = snap.current;
    currentStep = snap.currentStep;
    revealAll = snap.revealAll;
    root.dataset.revealAll = String(revealAll);
    if (notesDrawer) notesDrawer.hidden = snap.notesHidden;
    applyScale();
    renderSlide();
    requestAnimationFrame(() => {
      applyScale();
      if (snap.view === "study") {
        window.scrollTo({ left: snap.scrollX, top: snap.scrollY, behavior: "instant" });
      }
    });
  });

  /* Track current slide while scrolling in Study mode */
  let io;
  function observeSlides() {
    if (!("IntersectionObserver" in window)) return;
    io?.disconnect();
    io = new IntersectionObserver((entries) => {
      if (root.dataset.view !== "study") return;
      let best = null;
      for (const ent of entries) {
        if (ent.isIntersecting && (!best || ent.intersectionRatio > best.intersectionRatio)) {
          best = ent;
        }
      }
      if (best) {
        const idx = slides.indexOf(best.target);
        if (idx >= 0 && idx !== current) {
          current = idx;
          renderSlide();
        }
      }
    }, { threshold: [0.35, 0.6] });
    slides.forEach((s) => io.observe(s));
  }
  observeSlides();

  /* Observe viewport resize & reduced-motion preference changes */
  if ("ResizeObserver" in window && viewport) {
    new ResizeObserver(() => applyScale()).observe(viewport);
  }

  reducedMotionMq.addEventListener?.("change", () => {
    syncReducedMotionNotice();
    renderSlide();
  });

  window.addEventListener("resize", () => {
    if (!manualMode) {
      const target = shouldAutoStudy() ? "study" : "present";
      if (root.dataset.view !== target) setMode(target, false);
    }
    applyScale();
  });

  document.addEventListener("fullscreenchange", () => {
    requestAnimationFrame(applyScale);
  });

  applyPrintFormat("16-9");
  currentStep = getInitialStep(slides[0]);
  setMode(shouldAutoStudy() ? "study" : "present", false);
  syncReducedMotionNotice();
})();
