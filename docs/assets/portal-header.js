/* Shared Portal, Topic & Quiz Header (Single Source of Truth)
 * Renders the unified header DOM into <header class="site-header"> and binds
 * the mobile hamburger drawer controller across all HTTP-based pages.
 */
(() => {
  "use strict";

  const BRAND_SVG =
    '<svg viewBox="0 0 40 40">' +
    '<path fill="#38d9f5" d="M20 2L35 8V19C35 29 28 35 20 38C12 35 5 29 5 19V8L20 2Z"/>' +
    '<path fill="none" stroke="#0b1f3a" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round" d="M13 20L18 25L28 14"/>' +
    "</svg>";

  const GITHUB_SVG =
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<path d="M9 19c-5 1.5-5-2.5-7-3m14 6v-3.87a3.37 3.37 0 0 0-.94-2.61c3.14-.35 6.44-1.54 6.44-7A5.44 5.44 0 0 0 20 4.77 5.07 5.07 0 0 0 19.91 1S18.73.65 16 2.48a13.38 13.38 0 0 0-7 0C6.27.65 5.09 1 5.09 1A5.07 5.07 0 0 0 5 4.77a5.44 5.44 0 0 0-1.5 3.78c0 5.42 3.3 6.61 6.44 7A3.37 3.37 0 0 0 9 18.13V22"/>' +
    "</svg>";

  const MENU_SVG =
    '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<line x1="4" y1="7" x2="20" y2="7"/>' +
    '<line x1="4" y1="12" x2="20" y2="12"/>' +
    '<line x1="4" y1="17" x2="20" y2="17"/>' +
    "</svg>";

  const NAV_ITEMS = [
    { nav: "learn", label: "学ぶ", mobileLabel: "学ぶ（研修・理解度テスト）", hash: "#catalog?purpose=learn" },
    { nav: "reference", label: "調べる", mobileLabel: "調べる（実務ガイド）", hash: "#catalog?purpose=research" },
    { nav: "practice", label: "実務に使う", mobileLabel: "実務に使う（様式・Webツール）", hash: "#catalog?purpose=practice" },
    { nav: "research", label: "研究・動向", mobileLabel: "研究・動向", hash: "#catalog?purpose=trends" },
    { nav: "catalog", label: "資料を探す", mobileLabel: "資料を探す（全件カタログ）", hash: "#catalog" },
  ];

  function normalizeRoot(raw) {
    if (!raw || raw === "./") return "";
    return raw.endsWith("/") ? raw : raw + "/";
  }

  function buildHeaderMarkup(mode, rootPrefix) {
    const isHome = mode === "home";
    const indexHref = rootPrefix + "index.html";

    const brandHtml = isHome
      ? '<button type="button" class="brand-btn" id="brand-home-btn" aria-label="LG-Security-Lab トップページへ戻る">' +
        '<span class="brand-mark" aria-hidden="true">' + BRAND_SVG + "</span>" +
        "<span>LG-Security-Lab</span>" +
        "</button>"
      : '<a class="brand-btn" href="' + indexHref + '" aria-label="LG-Security-Lab トップページへ戻る">' +
        '<span class="brand-mark" aria-hidden="true">' + BRAND_SVG + "</span>" +
        "<span>LG-Security-Lab</span>" +
        "</a>";

    const mainNavHtml = NAV_ITEMS.map((item) =>
      isHome
        ? '<button type="button" class="nav-btn" data-nav="' + item.nav + '">' + item.label + "</button>"
        : '<a class="nav-btn" data-nav="' + item.nav + '" href="' + indexHref + item.hash + '">' + item.label + "</a>"
    ).join("\n        ");

    const mobileHomeHtml = isHome
      ? '<button type="button" class="nav-btn" data-nav="home">トップページ</button>'
      : '<a class="nav-btn" data-nav="home" href="' + indexHref + '">トップページ</a>';

    const mobileNavHtml = [mobileHomeHtml]
      .concat(
        NAV_ITEMS.map((item) =>
          isHome
            ? '<button type="button" class="nav-btn" data-nav="' + item.nav + '">' + item.mobileLabel + "</button>"
            : '<a class="nav-btn" data-nav="' + item.nav + '" href="' + indexHref + item.hash + '">' + item.mobileLabel + "</a>"
        )
      )
      .join("\n        ");

    return (
      '<div class="wrap header-inner">' +
        '<div class="brand-group">' + brandHtml + "</div>" +
        '<nav class="main-nav" aria-label="メインナビゲーション">' +
          mainNavHtml +
        "</nav>" +
        '<div class="header-right">' +
          '<a class="github-link" href="https://github.com/LGUG-jp/lg-security-lab" target="_blank" rel="noopener">' +
            GITHUB_SVG +
            " GitHub" +
          "</a>" +
          '<button type="button" class="menu-toggle" id="menu-toggle" aria-expanded="false" aria-controls="mobile-drawer" aria-label="メニューを開く">' +
            MENU_SVG +
          "</button>" +
        "</div>" +
      "</div>" +
      '<div class="mobile-drawer" id="mobile-drawer">' +
        '<div class="mobile-nav-list">' +
          mobileNavHtml +
        "</div>" +
      "</div>"
    );
  }

  function renderSharedHeader() {
    const header = document.querySelector("header.site-header");
    if (!header || header.dataset.headerRendered === "true") return;
    if (!header.querySelector(".header-inner")) {
      const mode = header.dataset.headerMode === "home" ? "home" : "subpage";
      const rootPrefix = normalizeRoot(header.dataset.root || "");
      header.innerHTML = buildHeaderMarkup(mode, rootPrefix);
    }
    header.dataset.headerRendered = "true";
  }

  function bindHeaderEvents() {
    const toggle = document.getElementById("menu-toggle");
    const drawer = document.getElementById("mobile-drawer");
    if (!toggle || !drawer || toggle.dataset.headerBound === "true") return;
    toggle.dataset.headerBound = "true";

    function setOpen(open) {
      drawer.classList.toggle("is-open", open);
      toggle.setAttribute("aria-expanded", String(open));
      toggle.setAttribute("aria-label", open ? "メニューを閉じる" : "メニューを開く");
    }

    window.LGPortalHeader = {
      close() {
        setOpen(false);
      },
    };

    toggle.addEventListener("click", () => {
      setOpen(!drawer.classList.contains("is-open"));
    });

    drawer.addEventListener("click", (e) => {
      if (e.target.closest("a, button")) setOpen(false);
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && drawer.classList.contains("is-open")) {
        setOpen(false);
        toggle.focus();
      }
    });

    const desktopMq = window.matchMedia("(min-width: 761px)");
    const onDesktopChange = (ev) => {
      if (ev.matches && drawer.classList.contains("is-open")) setOpen(false);
    };
    if (desktopMq.addEventListener) {
      desktopMq.addEventListener("change", onDesktopChange);
    } else if (desktopMq.addListener) {
      desktopMq.addListener(onDesktopChange);
    }
  }

  renderSharedHeader();
  bindHeaderEvents();
})();
