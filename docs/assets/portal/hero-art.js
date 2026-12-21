/**
 * Decorative hero canvas controller (pauses rAF completely when hidden).
 */

export function createHeroArt(canvasEl, isHomeVisibleFn) {
  if (!canvasEl) return { sync: () => {} };
  const x = canvasEl.getContext("2d");
  if (!x) return { sync: () => {} };

  const W = canvasEl.width;
  const H = canvasEl.height;
  const cx = 385;
  const cy = 245;
  const pts = [
    [385, 245], [220, 120], [492, 87], [578, 200], [495, 353], [239, 354],
    [120, 232], [643, 306], [342, 65], [354, 420], [601, 78], [112, 85],
  ];
  const links = [
    [0, 1], [0, 2], [0, 3], [0, 4], [0, 5], [0, 6], [1, 8], [1, 6], [1, 11],
    [2, 8], [2, 3], [2, 10], [3, 4], [3, 7], [3, 10], [4, 7], [4, 9], [5, 9],
    [5, 6], [6, 11], [1, 5], [2, 4],
  ];
  const glow = x.createRadialGradient(cx, cy, 0, cx, cy, 245);
  glow.addColorStop(0, "rgba(34,211,238,.17)");
  glow.addColorStop(0.5, "rgba(14,165,233,.06)");
  glow.addColorStop(1, "rgba(14,165,233,0)");

  function draw(t = 0) {
    x.clearRect(0, 0, W, H);
    x.fillStyle = glow;
    x.fillRect(0, 0, W, H);
    for (const r of [98, 153, 211]) {
      x.beginPath();
      x.ellipse(cx, cy, r, r * 0.82, -0.25, 0, Math.PI * 2);
      x.strokeStyle = "rgba(95,207,244,.18)";
      x.lineWidth = 1.1;
      x.stroke();
    }
    links.forEach(([a, b], i) => {
      const p = pts[a];
      const q = pts[b];
      x.beginPath();
      x.moveTo(...p);
      x.lineTo(...q);
      x.strokeStyle = i < 6 ? "rgba(101,221,248,.55)" : "rgba(97,184,226,.24)";
      x.lineWidth = i < 6 ? 1.8 : 1;
      x.stroke();
      if (i < 6) {
        const k = (t / 5000 + i / 6) % 1;
        x.fillStyle = "#7be8ff";
        x.beginPath();
        x.arc(p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k, 2.8, 0, Math.PI * 2);
        x.fill();
      }
    });
    pts.forEach(([a, b], i) => {
      if (i === 0) return;
      x.beginPath();
      x.arc(a, b, i < 6 ? 13 : 6, 0, Math.PI * 2);
      x.fillStyle = "#123a52";
      x.fill();
      x.strokeStyle = i < 6 ? "#75d9f3" : "#4d89a5";
      x.lineWidth = 1.6;
      x.stroke();
      x.beginPath();
      x.arc(a, b, i < 6 ? 3.8 : 2, 0, Math.PI * 2);
      x.fillStyle = "#8feaff";
      x.fill();
    });
    x.beginPath();
    x.arc(cx, cy, 57, 0, Math.PI * 2);
    x.fillStyle = "#0b2b47";
    x.fill();
    x.strokeStyle = "#7eeaff";
    x.lineWidth = 2;
    x.stroke();
    x.beginPath();
    x.moveTo(cx, cy - 31);
    x.lineTo(cx + 26, cy - 20);
    x.lineTo(cx + 24, cy + 10);
    x.quadraticCurveTo(cx + 20, cy + 26, cx, cy + 37);
    x.quadraticCurveTo(cx - 20, cy + 26, cx - 24, cy + 10);
    x.lineTo(cx - 26, cy - 20);
    x.closePath();
    x.fillStyle = "#45c6e7";
    x.fill();
    x.beginPath();
    x.moveTo(cx - 13, cy + 1);
    x.lineTo(cx - 3, cy + 11);
    x.lineTo(cx + 14, cy - 9);
    x.strokeStyle = "#08263d";
    x.lineWidth = 5;
    x.lineCap = "round";
    x.lineJoin = "round";
    x.stroke();
  }

  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  let raf = 0;

  function stop() {
    if (raf) {
      cancelAnimationFrame(raf);
      raf = 0;
    }
  }

  function tick(t) {
    if (reduce.matches || document.hidden || !isHomeVisibleFn()) {
      raf = 0;
      return;
    }
    draw(t);
    raf = requestAnimationFrame(tick);
  }

  function sync() {
    stop();
    draw();
    if (!reduce.matches && !document.hidden && isHomeVisibleFn()) {
      raf = requestAnimationFrame(tick);
    }
  }

  document.addEventListener("visibilitychange", sync);
  if (typeof reduce.addEventListener === "function") {
    reduce.addEventListener("change", sync);
  }

  return { sync };
}
