/* Shared mobile hamburger menu controller (Single Source of Truth)
 * Used by both Portal Top (docs/index.html) and all Topic Pages (docs/topics/<slug>/index.html).
 */
(() => {
  "use strict";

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
})();
