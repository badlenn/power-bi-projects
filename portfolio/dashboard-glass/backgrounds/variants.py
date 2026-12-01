"""Background variants for the glass dashboard: CSS between /* bg:start */ and /* bg:end */,
JS between /* bg-draw:start */ and /* bg-draw:end */."""

TOPO_CSS = """/* bg:start */
.gx { --gx-tint: rgba(4,20,30,0.42); --gx-th: rgba(7,27,38,0.97); --gx-tip: rgba(6,24,34,0.94);
  background:
    radial-gradient(ellipse 900px 640px at 0% 0%, rgba(255,106,61,0.36), transparent 68%),
    radial-gradient(ellipse 880px 720px at 100% 16%, rgba(20,184,166,0.30), transparent 68%),
    radial-gradient(ellipse 1000px 780px at 18% 68%, rgba(14,116,144,0.32), transparent 68%),
    radial-gradient(ellipse 900px 760px at 92% 100%, rgba(59,130,246,0.28), transparent 68%),
    linear-gradient(170deg, #05202b 0%, #0a1d31 55%, #061722 100%);
}
.gx-bg { mix-blend-mode: screen; opacity: 1; }
/* bg:end */"""

TOPO_JS = """  /* bg-draw:start */
  /* topographic contour lines of a smooth random relief, drawn on black and added with a screen blend */
  const BG_BASE = "#000";
  function bgPattern(ctx, w, H, rnd) {
    const cell = 8, pad = 6;
    const nx = Math.ceil(w / cell) + pad * 2 + 1, ny = Math.ceil(H / cell) + pad * 2 + 1;
    const blobs = d3.range(Math.round(14 + w / 90)).map(() => ({ x: rnd() * w, y: rnd() * H, s: 60 + rnd() * 170, a: (rnd() - 0.45) * 1.6 }));
    const p1 = rnd() * 6, p2 = rnd() * 6;
    const values = new Float64Array(nx * ny);
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
      const x = (i - pad) * cell, y = (j - pad) * cell;
      let v = 0.3 * Math.sin(x / 260 + p1) * Math.cos(y / 210 + p2) + 0.12 * Math.sin(x / 70 + y / 90 + p2);
      for (const b of blobs) v += b.a * Math.exp(-((x - b.x) ** 2 + (y - b.y) ** 2) / (2 * b.s * b.s));
      values[j * nx + i] = v;
    }
    const [lo, hi] = d3.extent(values);
    const levels = d3.range(lo, hi, (hi - lo) / 30).slice(1);
    const path = d3.geoPath(d3.geoIdentity().scale(cell).translate([-pad * cell, -pad * cell]), ctx);
    d3.contours().size([nx, ny]).thresholds(levels)(values).forEach((c, k) => {
      const major = k % 5 === 0;
      ctx.beginPath(); path(c);
      ctx.strokeStyle = major ? "rgba(110,231,214,0.36)" : "rgba(110,231,214,0.14)";
      ctx.lineWidth = major ? 1.4 : 1;
      ctx.stroke();
    });
  }
  /* bg-draw:end */"""

AURORA_CSS = """/* bg:start */
.gx { --gx-tint: rgba(6,10,26,0.46); --gx-th: rgba(10,14,34,0.97); --gx-tip: rgba(10,14,34,0.94);
  background:
    radial-gradient(ellipse 1200px 620px at 50% -8%, rgba(16,185,129,0.22), transparent 70%),
    radial-gradient(ellipse 900px 720px at 100% 42%, rgba(124,58,237,0.28), transparent 68%),
    radial-gradient(ellipse 900px 720px at 0% 78%, rgba(14,165,233,0.22), transparent 68%),
    linear-gradient(180deg, #030713 0%, #070c22 50%, #0a0b26 100%);
}
.gx-bg { mix-blend-mode: screen; opacity: 1; }
/* bg:end */"""

AURORA_JS = """  /* bg-draw:start */
  /* northern lights: curtains of light along slow waves, plus faint stars; drawn on black and added with a screen blend */
  const BG_BASE = "#000";
  function bgPattern(ctx, w, H, rnd) {
    for (let i = 0; i < Math.round(w * H / 5200); i++) {
      ctx.fillStyle = `rgba(255,255,255,${0.15 + rnd() * 0.55})`;
      ctx.beginPath(); ctx.arc(rnd() * w, rnd() * H, 0.35 + rnd() * 0.9, 0, Math.PI * 2); ctx.fill();
    }
    const bands = [
      { y: 0.2, amp: 70, len: 260, rgb: "52,211,153", k: 1 },
      { y: 0.52, amp: 90, len: 220, rgb: "34,211,238", k: 0.8 },
      { y: 0.84, amp: 70, len: 240, rgb: "167,139,250", k: 0.9 },
    ];
    for (const b of bands) {
      const f1 = 1 / (180 + rnd() * 160), f2 = 1 / (70 + rnd() * 60), f3 = 1 / (18 + rnd() * 14);
      const q1 = rnd() * 6, q2 = rnd() * 6, q3 = rnd() * 6;
      for (let x = -10; x < w + 10; x += 3) {
        const y = b.y * H + b.amp * Math.sin(x * f1 + q1) + b.amp * 0.4 * Math.sin(x * f2 + q2);
        const ray = 0.62 + 0.38 * Math.sin(x * f3 + q3) * Math.sin(x * f3 * 0.37 + q1);
        const a = b.k * ray;
        const g = ctx.createLinearGradient(0, y - b.len, 0, y + 26);
        g.addColorStop(0, `rgba(${b.rgb},0)`);
        g.addColorStop(0.7, `rgba(${b.rgb},${0.10 * a})`);
        g.addColorStop(0.93, `rgba(${b.rgb},${0.42 * a})`);
        g.addColorStop(1, `rgba(${b.rgb},0)`);
        ctx.fillStyle = g;
        ctx.fillRect(x, y - b.len, 3.4, b.len + 26);
      }
    }
  }
  /* bg-draw:end */"""

GRAPHITE_CSS = """/* bg:start */
.gx { --gx-tint: rgba(18,19,24,0.50); --gx-th: rgba(22,23,29,0.97); --gx-tip: rgba(20,21,27,0.95);
  background:
    radial-gradient(ellipse 1000px 720px at 10% -6%, rgba(255,122,69,0.32), transparent 65%),
    radial-gradient(ellipse 820px 620px at 100% 30%, rgba(56,189,248,0.13), transparent 65%),
    radial-gradient(ellipse 1000px 700px at 55% 108%, rgba(255,122,69,0.14), transparent 65%),
    linear-gradient(180deg, #14161b 0%, #0e1013 100%);
}
.gx-bg { mix-blend-mode: screen; opacity: 1; }
/* bg:end */"""

GRAPHITE_JS = """  /* bg-draw:start */
  /* fine dot grid with small crosses every fifth node, like drafting paper; drawn on black and added with a screen blend */
  const BG_BASE = "#000";
  function bgPattern(ctx, w, H) {
    const s = 24;
    ctx.fillStyle = "rgba(255,255,255,0.17)";
    for (let y = 0; y <= H; y += s) for (let x = s / 2; x < w; x += s) { ctx.beginPath(); ctx.arc(x, y, 1.05, 0, Math.PI * 2); ctx.fill(); }
    ctx.strokeStyle = "rgba(255,255,255,0.30)"; ctx.lineWidth = 1;
    for (let y = 0; y <= H; y += s * 5) for (let x = s / 2; x < w; x += s * 5) {
      ctx.beginPath(); ctx.moveTo(x - 4, y); ctx.lineTo(x + 4, y); ctx.moveTo(x, y - 4); ctx.lineTo(x, y + 4); ctx.stroke();
    }
  }
  /* bg-draw:end */"""

VARIANTS = {
    "topo": (TOPO_CSS, TOPO_JS),
    "aurora": (AURORA_CSS, AURORA_JS),
    "graphite": (GRAPHITE_CSS, GRAPHITE_JS),
}
