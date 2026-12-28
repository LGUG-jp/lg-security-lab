(() => {
  "use strict";

  function setupSwitch(root, choice) {
    const panels = root.querySelectorAll("[data-panel]");
    function select() {
      panels.forEach((panel) => panel.toggleAttribute("data-concealed", panel.dataset.panel !== choice.value));
    }
    choice.selectedIndex = 0;
    choice.addEventListener("change", select);
    select();
  }

  function setupSpots(root) {
    const spots = root.querySelectorAll("button[data-spot]");
    const answers = root.querySelectorAll("[data-answer]");
    const hint = root.querySelector("[data-hint]");
    const prompt = root.querySelector("[data-prompt]");
    function show(action, spot) {
      const all = action === "all";
      spots.forEach((button) => button.setAttribute("aria-pressed", String(all || button.dataset.spot === spot)));
      answers.forEach((answer) => answer.toggleAttribute("data-concealed", !all && answer.dataset.answer !== spot));
      hint?.toggleAttribute("data-concealed", action !== "hint");
      prompt?.toggleAttribute("data-concealed", action !== "reset");
    }
    root.addEventListener("click", (event) => {
      const button = event.target.closest("button[data-spot], button[data-action]");
      if (button) show(button.dataset.action, button.dataset.spot);
    });
    show("reset");
  }

  function initialize() {
    document.querySelectorAll("[data-exercise]:not([data-exercise-ready])").forEach((root) => {
      if (root.dataset.exercise === "switch") {
        const choice = root.querySelector("select[data-choice]");
        if (!choice) return;
        setupSwitch(root, choice);
      } else if (root.dataset.exercise === "spots") {
        setupSpots(root);
      } else {
        return;
      }
      root.setAttribute("data-exercise-ready", "");
    });
  }

  document.addEventListener("deck:refresh", initialize);
  document.addEventListener("deck:serialize", ({ detail }) => {
    detail.querySelectorAll("[data-exercise-ready]").forEach((root) => {
      root.removeAttribute("data-exercise-ready");
      const choice = root.querySelector("select[data-choice]");
      if (choice) choice.selectedIndex = 0;
      root.querySelectorAll("[data-concealed]").forEach((el) => el.removeAttribute("data-concealed"));
      root.querySelectorAll("button[data-spot]").forEach((el) => el.removeAttribute("aria-pressed"));
    });
  });
  initialize();
})();
