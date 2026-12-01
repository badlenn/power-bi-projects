(() => {
  const ru = d3.formatLocale({ decimal: ",", thousands: " ", grouping: [3], currency: ["", ""], minus: "−" });
  const f0 = ru.format(",.0f"), f1 = ru.format(".1f"), f2 = ru.format(".2f");
  const fs1 = (v) => (Math.abs(v) < 0.05 ? "0,0" : ru.format("+.1f")(v));
  const fs2 = (v) => (Math.abs(v) < 0.005 ? "0,00" : ru.format("+.2f")(v));
  const pct = (v, d = 1) => (v == null ? "—" : ru.format(`.${d}f`)(v) + "%");
  const MON_NOM = ["январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август", "сентябрь", "октябрь", "ноябрь", "декабрь"];
  const parse = d3.utcParse("%Y-%m-%d");
  const monthNom = (s) => { const d = parse(s); return `${MON_NOM[d.getUTCMonth()]} ${d.getUTCFullYear()}`; };
  const dateRu = (s) => { const [y, m, d] = s.split("-"); return `${d}.${m}.${y}`; };
  const color = (k) => (k === "muted" ? "var(--cds-chart-muted)" : dash.colors[+k % dash.colors.length]);

  document.querySelectorAll("#overview [data-swatch]").forEach((s) => { s.style.borderTopColor = color(s.dataset.swatch); });

  /* ---------- tabs ---------- */
  const TABS = ["overview", "inflation", "banks", "rates"];
  function openTab(name) {
    document.querySelectorAll(".ui-tabpanel").forEach((s) => { s.hidden = s.id !== name; });
    document.querySelectorAll(".ui-tab").forEach((b) => {
      const on = b.dataset.tab === name;
      b.setAttribute("aria-selected", on ? "true" : "false");
      b.setAttribute("tabindex", on ? "0" : "-1");
      b.classList.toggle("is-active", on);
    });
    dash.setLink(name);
  }
  document.querySelectorAll(".ui-tab").forEach((b) => {
    b.addEventListener("click", () => openTab(b.dataset.tab));
    b.addEventListener("keydown", (ev) => {
      if (ev.key !== "ArrowRight" && ev.key !== "ArrowLeft") return;
      const i = TABS.indexOf(b.dataset.tab) + (ev.key === "ArrowRight" ? 1 : -1);
      const next = TABS[(i + TABS.length) % TABS.length];
      openTab(next);
      document.querySelectorAll(`.ui-tab[data-tab="${next}"]`).forEach((n) => n.focus());
    });
  });
  document.querySelectorAll("[data-open]").forEach((b) => b.addEventListener("click", () => {
    openTab(b.dataset.open);
    document.querySelectorAll("#monitor-head").forEach((h) => h.scrollIntoView({ behavior: "smooth", block: "start" }));
  }));
  const initial = (location.hash || "").slice(1);
  if (TABS.includes(initial) && initial !== "overview") openTab(initial);
  let shownBeforePrint = null;
  window.addEventListener("beforeprint", () => {
    if (shownBeforePrint) return;
    shownBeforePrint = TABS.find((t) => document.querySelectorAll(`#${t}:not([hidden])`).length) || "overview";
    document.querySelectorAll(".ui-tabpanel").forEach((s) => { s.hidden = false; });
  });
  window.addEventListener("afterprint", () => { if (shownBeforePrint) { openTab(shownBeforePrint); shownBeforePrint = null; } });

  /* ---------- calculation used only here ---------- */
  dash.calc("uzonia_passthrough", {
    inputs: ["uzonia_events"],
    title: "Передача ставки в UZONIA",
    description: "Средняя доля изменения основной ставки, перешедшая в UZONIA через 5 и 20 рабочих дней, по изменениям ставки с 2022 года, %.",
    fn: (events) => [{
      d5_pct: Math.round(d3.mean(events, (e) => e.passthrough_d5) * 100),
      d20_pct: Math.round(d3.mean(events, (e) => e.passthrough_d20) * 100),
      events: events.length,
    }],
  });

__HELPERS__
  /* ---------- KPI text ---------- */
  const L = (r) => r[0] || {};
  text("ov-cpi", ["latest"], (l) => pct(L(l).cpi_yoy));
  text("ov-cpi-month", ["latest"], (l) => (L(l).month ? monthNom(L(l).month) : null));
  text("ov-ye-month", ["year_end"], (y) => (L(y).month ? monthNom(L(y).month) : null));
  text("ov-ye", ["year_end"], (y) => pct(L(y).forecast));
  text("ov-ye-cbu", ["year_end"], (y) => (L(y).cbu_point == null ? null : "≈" + pct(L(y).cbu_point)));
  text("ov-policy", ["latest_rates"], (l) => pct(L(l).policy_rate));
  text("ov-uzonia", ["latest_rates"], (l) => pct(L(l).uzonia, 2));
  text("ov-uzonia-spread", ["latest_rates"], (l) => (L(l).uzonia_spread == null ? null : fs2(L(l).uzonia_spread)));
  text("ov-loan", ["latest_rates"], (l) => pct(L(l).loan_rate));
  text("ov-loan-spread", ["latest_rates"], (l) => (L(l).loan_spread == null ? null : fs1(L(l).loan_spread)));
  text("ov-npl", ["sector_latest"], (l) => pct(L(l).npl_ratio_all));
  text("ov-npl-chg", ["sector_latest"], (l) => (L(l).npl_change_12 == null ? null : fs1(L(l).npl_change_12)),
    (l) => (L(l).npl_change_12 > 0 ? "ui-bad" : L(l).npl_change_12 < 0 ? "ui-good" : null));
  text("ov-npl-amt", ["sector_latest"], (l) => (L(l).npl_trln == null ? null : f1(L(l).npl_trln)));
  text("ov-over5", ["sector_latest"], (l) => (L(l).banks_over5 == null ? null : String(L(l).banks_over5)));
  text("ov-banks", ["sector_latest"], (l) => (L(l).banks_total == null ? null : String(L(l).banks_total)));
  const total = (a) => a.find((r) => r.target === "Всего") || {};
  text("ov-mae-cbu", ["cbu_accuracy"], (a) => f2(total(a).mae_cbu));
  text("ov-mae-model", ["cbu_accuracy"], (a) => f2(total(a).mae_model));
  ["ov-b1", "ov-b2", "ov-b3"].forEach((name, i) => text(name, ["risk_ranking"], (r) => (r[i] ? r[i].bank : null)));
  text("ov-pt20", ["uzonia_passthrough"], (p) => (L(p).d20_pct == null ? null : f0(L(p).d20_pct) + "%"));
  dash.onData(() => {
    if (status(["sector_latest"]).state === "loading") return;
    document.querySelectorAll("#ov-kpi-npl-amount .dash-skeleton, #ov-kpi-over5 .dash-skeleton").forEach((n) => n.classList.remove("dash-skeleton"));
  });

  /* ---------- sparklines ---------- */
  function spark(el, cfg) {
    const w = el.clientWidth;
    if (!w) return;
    el.replaceChildren();
    const h = 120, m = { t: 10, r: 52, b: 20, l: 4 };
    const svg = d3.select(el).append("svg").attr("width", w).attr("height", h).attr("viewBox", `0 0 ${w} ${h}`)
      .attr("role", "img").attr("aria-label", cfg.label);
    const all = cfg.series.flatMap((s) => s.points.filter((p) => p.y != null));
    const x = d3.scaleUtc().domain(d3.extent(all, (p) => p.x)).range([m.l, w - m.r]);
    const lo = d3.min(all, (p) => p.lo ?? p.y), hi = d3.max(all, (p) => p.hi ?? p.y);
    const pad = (hi - lo) * 0.12 || 1;
    const y = d3.scaleLinear().domain([lo - pad, hi + pad]).range([h - m.b, m.t]);
    svg.append("line").attr("x1", m.l).attr("x2", w - m.r).attr("y1", h - m.b).attr("y2", h - m.b).style("stroke", "var(--cds-chart-axis)");
    const years = d3.utcYear.range(d3.utcYear.ceil(x.domain()[0]), x.domain()[1]);
    const step = Math.ceil(years.length / Math.max(2, Math.floor((w - m.r) / 70)));
    svg.append("g").selectAll("text").data(years.filter((d, i) => i % step === 0)).join("text")
      .attr("x", (d) => x(d)).attr("y", h - 4).attr("text-anchor", "middle").text((d) => d.getUTCFullYear());
    cfg.series.forEach((s) => {
      const pts = s.points.filter((p) => p.y != null);
      svg.append("path").datum(pts).attr("d", d3.line().x((p) => x(p.x)).y((p) => y(p.y)).curve(s.step ? d3.curveStepAfter : d3.curveLinear))
        .style("fill", "none").style("stroke", s.color).style("stroke-width", 2).style("stroke-dasharray", s.dashed ? "5 4" : null);
      if (s.label !== false) {
        const p = pts[pts.length - 1];
        svg.append("circle").attr("cx", x(p.x)).attr("cy", y(p.y)).attr("r", 3.5).style("fill", s.color).style("stroke", "var(--color-panel)").style("stroke-width", 2);
        svg.append("text").attr("class", "ui-end").attr("x", x(p.x) + 7).attr("y", y(p.y) + 4 + (s.dy || 0)).text(pct(p.y, s.digits ?? 1));
      }
    });
    const tip = makeTip(el);
    const xs = cfg.xs;
    svg.append("rect").attr("x", m.l).attr("y", 0).attr("width", Math.max(0, w - m.l - m.r)).attr("height", h - m.b).style("fill", "transparent")
      .on("pointermove pointerdown", (ev) => {
        const [px, py] = d3.pointer(ev, svg.node());
        const t = x.invert(px);
        const d = xs.reduce((a, b) => (Math.abs(b - t) < Math.abs(a - t) ? b : a));
        const r = cfg.tip(d);
        tip.show(r.title, r.rows, x(d), py);
      })
      .on("pointerleave", () => tip.hide());
  }

  dash.draw("ov-spark-infl", (el) => {
    const data = chartState(el, ["monthly", "forecast"]);
    if (!data) return;
    const [monthly, forecast] = data;
    const hist = monthly.filter((r) => r.date >= "2020-01-01").sort((a, b) => (a.date < b.date ? -1 : 1)).map((r) => ({ x: parse(r.date), y: r.cpi_yoy, date: r.date }));
    const last = hist[hist.length - 1];
    const fc = forecast.slice().sort((a, b) => (a.target_month < b.target_month ? -1 : 1)).map((r) => ({ x: parse(r.target_month), y: r.forecast, date: r.target_month }));
    spark(el, {
      label: "Годовая инфляция с 2020 года и прогноз модели на 12 месяцев",
      series: [
        { color: "var(--color-fg)", points: hist, label: false },
        { color: color(0), dashed: true, points: [last].concat(fc) },
      ],
      xs: hist.map((p) => p.x).concat(fc.map((p) => p.x)),
      tip: (d) => {
        const p = hist.find((q) => +q.x === +d);
        if (p) return { title: monthNom(p.date), rows: [["Инфляция", pct(p.y), "var(--color-fg)"]] };
        const f = fc.find((q) => +q.x === +d);
        return { title: monthNom(f.date), rows: [["Прогноз", pct(f.y), color(0), "dashed"]] };
      },
    });
  });

  dash.draw("ov-spark-bank", (el) => {
    const data = chartState(el, ["sector"]);
    if (!data) return;
    const rows = data[0].map((r) => ({ x: parse(r.date), y: r.npl_ratio_all, date: r.date, trln: r.npl_trln }));
    spark(el, {
      label: "Доля проблемных кредитов в банковской системе по месяцам",
      series: [{ color: "var(--color-fg)", points: rows }],
      xs: rows.map((p) => p.x),
      tip: (d) => { const p = rows.find((q) => +q.x === +d); return { title: monthNom(p.date), rows: [["Доля NPL", pct(p.y), "var(--color-fg)"], ["Проблемные кредиты", f1(p.trln) + " трлн сум"]] }; },
    });
  });

  dash.draw("ov-spark-rate", (el) => {
    const data = chartState(el, ["uzonia_daily"]);
    if (!data) return;
    const rows = data[0].slice().sort((a, b) => (a.date < b.date ? -1 : 1)).map((r) => ({ x: parse(r.date), u: r.uzonia, p: r.policy_rate, date: r.date }));
    spark(el, {
      label: "UZONIA и основная ставка ЦБ по дням с 2022 года",
      series: [
        { color: color(0), points: rows.map((r) => ({ x: r.x, y: r.u })), digits: 2, dy: 9 },
        { color: "var(--color-fg)", step: true, points: rows.map((r) => ({ x: r.x, y: r.p })), dy: -5 },
      ],
      xs: rows.map((r) => r.x),
      tip: (d) => { const r = rows.find((q) => +q.x === +d); return { title: dateRu(r.date), rows: [["Основная ставка", pct(r.p), "var(--color-fg)"], ["UZONIA", pct(r.u, 2), color(0)]] }; },
    });
  });
})();
