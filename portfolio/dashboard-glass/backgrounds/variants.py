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

FLOW_CSS = """/* bg:start */
.gx { --gx-tint: rgba(10,9,34,0.44); --gx-th: rgba(16,13,44,0.97); --gx-tip: rgba(16,13,44,0.94);
  background:
    radial-gradient(ellipse 900px 680px at 0% 8%, rgba(59,130,246,0.36), transparent 68%),
    radial-gradient(ellipse 900px 700px at 100% 30%, rgba(217,70,239,0.30), transparent 68%),
    radial-gradient(ellipse 1000px 760px at 40% 100%, rgba(255,106,61,0.26), transparent 68%),
    linear-gradient(170deg, #0a0a24 0%, #120d33 55%, #0b0b26 100%);
}
.gx-bg { mix-blend-mode: screen; opacity: 1; }
/* bg:end */"""

FLOW_JS = """  /* bg-draw:start */
  /* flowing bundles of thin lines that gather and spread, coloured blue to violet to pink; drawn on black and added with a screen blend */
  const BG_BASE = "#000";
  function bgPattern(ctx, w, H, rnd) {
    const groups = [{ y: 0.22, n: 34, gap: 7 }, { y: 0.68, n: 30, gap: 8 }];
    for (const gp of groups) {
      const f1 = 1 / (240 + rnd() * 140), f2 = 1 / (110 + rnd() * 60), f3 = 1 / (300 + rnd() * 200);
      const q1 = rnd() * 6, q2 = rnd() * 6, q3 = rnd() * 6;
      const grad = ctx.createLinearGradient(0, 0, w, 0);
      grad.addColorStop(0, "rgba(56,189,248,0.85)");
      grad.addColorStop(0.5, "rgba(167,139,250,0.85)");
      grad.addColorStop(1, "rgba(244,114,182,0.85)");
      for (let i = 0; i < gp.n; i++) {
        const k = i - gp.n / 2;
        ctx.beginPath();
        for (let x = -20; x <= w + 20; x += 6) {
          const spread = 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(x * f3 + q3));
          const y = gp.y * H + 90 * Math.sin(x * f1 + q1 + i * 0.035) + 34 * Math.sin(x * f2 + q2) + k * gp.gap * spread;
          if (x === -20) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        }
        ctx.globalAlpha = 0.25 + 0.75 * (1 - Math.abs(k) / (gp.n / 2));
        ctx.strokeStyle = grad; ctx.lineWidth = 1; ctx.stroke();
      }
      ctx.globalAlpha = 1;
    }
  }
  /* bg-draw:end */"""

NET_CSS = """/* bg:start */
.gx { --gx-tint: rgba(5,14,32,0.44); --gx-th: rgba(9,20,42,0.97); --gx-tip: rgba(9,20,42,0.94);
  background:
    radial-gradient(ellipse 900px 640px at 0% 0%, rgba(255,106,61,0.28), transparent 68%),
    radial-gradient(ellipse 900px 700px at 100% 10%, rgba(34,211,238,0.24), transparent 68%),
    radial-gradient(ellipse 1000px 760px at 50% 100%, rgba(37,99,235,0.30), transparent 68%),
    linear-gradient(175deg, #071226 0%, #0a1733 55%, #06101f 100%);
}
.gx-bg { mix-blend-mode: screen; opacity: 1; }
/* bg:end */"""

NET_JS = """  /* bg-draw:start */
  /* a network: random nodes joined to their near neighbours, a few glowing hubs; drawn on black and added with a screen blend */
  const BG_BASE = "#000";
  function bgPattern(ctx, w, H, rnd) {
    const pts = d3.range(Math.round(w * H / 7000)).map(() => [rnd() * (w + 80) - 40, rnd() * (H + 80) - 40]);
    const del = d3.Delaunay.from(pts);
    const { halfedges, triangles } = del;
    ctx.lineWidth = 1;
    for (let e = 0; e < halfedges.length; e++) {
      if (e < halfedges[e]) continue;
      const a = pts[triangles[e]], b = pts[triangles[e % 3 === 2 ? e - 2 : e + 1]];
      const len = Math.hypot(a[0] - b[0], a[1] - b[1]);
      if (len > 150) continue;
      ctx.strokeStyle = `rgba(125,211,252,${(0.26 * (1 - len / 150) + 0.03).toFixed(3)})`;
      ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
    }
    for (const [x, y] of pts) {
      const hub = rnd() < 0.06;
      if (hub) {
        const g = ctx.createRadialGradient(x, y, 0, x, y, 14);
        g.addColorStop(0, "rgba(255,138,90,0.55)"); g.addColorStop(1, "rgba(255,138,90,0)");
        ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, 14, 0, Math.PI * 2); ctx.fill();
      }
      ctx.fillStyle = hub ? "rgba(255,170,130,0.95)" : "rgba(186,230,253,0.55)";
      ctx.beginPath(); ctx.arc(x, y, hub ? 2.2 : 1.3, 0, Math.PI * 2); ctx.fill();
    }
  }
  /* bg-draw:end */"""

HEX_CSS = """/* bg:start */
.gx { --gx-tint: rgba(12,14,26,0.48); --gx-th: rgba(17,19,34,0.97); --gx-tip: rgba(17,19,34,0.95);
  background:
    radial-gradient(ellipse 950px 680px at 0% 0%, rgba(255,106,61,0.30), transparent 66%),
    radial-gradient(ellipse 900px 700px at 100% 40%, rgba(45,212,191,0.16), transparent 66%),
    radial-gradient(ellipse 1000px 760px at 30% 100%, rgba(99,102,241,0.22), transparent 66%),
    linear-gradient(175deg, #0e1020 0%, #111427 55%, #0b0d1a 100%);
}
.gx-bg { mix-blend-mode: screen; opacity: 1; }
/* bg:end */"""

HEX_JS = """  /* bg-draw:start */
  /* honeycomb heat map: hexagon outlines, cells lit by a smooth random field (warm high, cool low); drawn on black and added with a screen blend.
     30 rows fit the 900px tile exactly, so the mirrored copy continues the honeycomb */
  const BG_BASE = "#000";
  function bgPattern(ctx, w, H, rnd) {
    const r = H / 45, dx = Math.sqrt(3) * r, dy = 1.5 * r;
    const blobs = d3.range(Math.round(6 + w / 200)).map(() => ({ x: rnd() * w, y: rnd() * H, s: 70 + rnd() * 150, a: (rnd() - 0.45) * 2.2 }));
    const field = (x, y) => blobs.reduce((v, b) => v + b.a * Math.exp(-((x - b.x) ** 2 + (y - b.y) ** 2) / (2 * b.s * b.s)), 0);
    const hex = (cx, cy) => { ctx.beginPath(); for (let k = 0; k < 6; k++) { const a = Math.PI / 3 * k + Math.PI / 6; const px = cx + (r - 1.2) * Math.cos(a), py = cy + (r - 1.2) * Math.sin(a); if (k) ctx.lineTo(px, py); else ctx.moveTo(px, py); } ctx.closePath(); };
    ctx.lineWidth = 1;
    for (let row = 0; row * dy <= H + r; row++) {
      const cy = row * dy;
      for (let cx = (row % 2 ? dx / 2 : 0) - dx; cx < w + dx; cx += dx) {
        const v = field(cx, cy) + (rnd() - 0.5) * 0.25;
        hex(cx, cy);
        if (v > 0.45) { ctx.fillStyle = `rgba(255,122,69,${Math.min(0.5, (v - 0.45) * 0.7).toFixed(3)})`; ctx.fill(); }
        else if (v < -0.45) { ctx.fillStyle = `rgba(45,212,191,${Math.min(0.32, (-v - 0.45) * 0.5).toFixed(3)})`; ctx.fill(); }
        ctx.strokeStyle = v > 0.45 ? "rgba(255,160,120,0.36)" : v < -0.45 ? "rgba(94,234,212,0.28)" : "rgba(255,255,255,0.11)";
        ctx.stroke();
      }
    }
  }
  /* bg-draw:end */"""

VARIANTS.update({"flow": (FLOW_CSS, FLOW_JS), "network": (NET_CSS, NET_JS), "hex": (HEX_CSS, HEX_JS)})
