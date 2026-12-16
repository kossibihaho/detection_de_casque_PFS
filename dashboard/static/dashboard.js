/* Tableau de bord : tout fonctionne hors-ligne.
 *
 * Le navigateur interroge l'API (api/...) toutes les 15 secondes et dessine
 * les graphiques avec Chart.js (fichier local : static/vendor/chart.umd.js).
 * Tout texte venant de l'API est inséré avec textContent, jamais comme du
 * code HTML.
 */
(() => {
  'use strict';

  const SERIES = [
    { key: 'helmet', label: 'Avec casque', cls: 's-helmet' },
    { key: 'no_helmet', label: 'Sans casque', cls: 's-no-helmet' },
    { key: 'uncertain', label: 'Incertain', cls: 's-uncertain' },
  ];
  const REFRESH_MS = 15000;
  const STALE_FRAME_S = 60;  // sans image depuis plus longtemps : on le signale
  const CLOCK_SKEW_S = 300;  // écart serveur / appareil au-delà duquel on prévient
  const MAX_BAR = 24;   // épaisseur maximale d'une colonne (px)
  const RADIUS = 4;     // arrondi de l'extrémité d'une colonne (px)
  const NBSP = ' ';

  const $ = (id) => document.getElementById(id);
  const nf = new Intl.NumberFormat('fr-FR');
  const fmtInt = (n) => nf.format(n);
  const fmtPct = (x) =>
    (x * 100).toLocaleString('fr-FR', { maximumFractionDigits: 1 }) + NBSP + '%';
  const pad2 = (n) => String(n).padStart(2, '0');
  const round2 = (v) => Math.round(v * 100) / 100;

  /* ---------- Dates (sans fuseau : on manipule des textes AAAA-MM-JJ) ---------- */

  function parseDay(s) {
    const [y, m, d] = s.split('-').map(Number);
    return Date.UTC(y, m - 1, d);
  }
  const dayStr = (ms) => new Date(ms).toISOString().slice(0, 10);
  const addDays = (s, n) => dayStr(parseDay(s) + n * 86400000);

  function parseTs(s) {
    const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})$/.exec(s || '');
    return m ? Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +m[6]) : NaN;
  }
  const fmtTs = (ts) => `${ts.slice(8, 10)}/${ts.slice(5, 7)} ${ts.slice(11, 19)}`;

  function fmtDuration(s) {
    s = Math.round(s);
    if (s < 60) return `${s} s`;
    if (s < 3600) return `${Math.floor(s / 60)} min`;
    if (s < 86400) return `${Math.floor(s / 3600)} h`;
    return `${Math.floor(s / 86400)} j`;
  }

  // Secondes écoulées entre deux horodatages du serveur
  const secondsBetween = (ts, now) => (parseTs(now) - parseTs(ts)) / 1000;

  function since(ts, now) {
    const s = secondsBetween(ts, now);
    if (!(s >= 0) || s < 5) return 'à l’instant';
    return 'il y a ' + fmtDuration(s);
  }

  function presetRange(preset, today) {
    if (preset === 'today') return [today, today];
    if (preset === '7d') return [addDays(today, -6), today];
    if (preset === '30d') return [addDays(today, -29), today];
    return [null, null]; // tout
  }

  function queryString(debut, fin) {
    const p = new URLSearchParams();
    if (debut) p.set('debut', debut);
    if (fin) p.set('fin', fin);
    const s = p.toString();
    return s ? '?' + s : '';
  }

  /* ---------- Réseau ---------- */

  async function getJSON(url) {
    const r = await fetch(url, { headers: { Accept: 'application/json' }, cache: 'no-store' });
    if (!r.ok) {
      let msg = '';
      try { msg = (await r.json()).error; } catch (e) { /* corps non JSON */ }
      throw new Error(msg || `Erreur ${r.status}`);
    }
    return r.json();
  }

  /* ---------- Graphiques (Chart.js, fichier local vendor/chart.umd.js) ---------- */

  function fmtTick(n) {
    if (n >= 10000) return (n / 1000).toLocaleString('fr-FR', { maximumFractionDigits: 1 }) + 'K';
    return fmtInt(n);
  }

  const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const darkQuery = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;

  function themeColors() {
    return {
      helmet: css('--series-1'), no_helmet: css('--series-2'), uncertain: css('--series-ctx'),
      surface: css('--surface'), text: css('--text'), text2: css('--text-2'),
      grid: css('--grid'), baseline: css('--baseline'), border: css('--border'), wash: css('--wash'),
    };
  }

  // Fond clair derrière la colonne survolée (purement visuel)
  const washPlugin = {
    id: 'wash',
    beforeDatasetsDraw(chart) {
      const active = chart.getActiveElements();
      if (!active.length) return;
      const meta = chart.getDatasetMeta(0);
      const i = active[0].index;
      const el = meta.data[i];
      const area = chart.chartArea;
      const j = Math.min(i + 1, meta.data.length - 1);
      const k = Math.min(i, meta.data.length - 1);
      const slot = Math.abs(chart.scales.x.getPixelForTick(j) - chart.scales.x.getPixelForTick(k));
      const w = slot || area.width / meta.data.length;
      const ctx = chart.ctx;
      ctx.save();
      ctx.fillStyle = chart.$colors.wash;
      ctx.fillRect(el.x - w / 2, area.top, w, area.bottom - area.top);
      ctx.restore();
    },
  };

  const charts = {}; // id -> { chart, dark, sig }

  function destroyChart(id) {
    if (!charts[id]) return;
    charts[id].chart.$dead = true;
    charts[id].chart.destroy();
    delete charts[id];
  }

  function emptyMessage(host, text) {
    host.textContent = '';
    const p = document.createElement('p');
    p.className = 'empty';
    p.textContent = text;
    host.appendChild(p);
  }

  function makeCanvas(host, label, focusable) {
    host.textContent = '';
    const canvas = document.createElement('canvas');
    if (focusable) canvas.tabIndex = 0;
    canvas.setAttribute('role', 'img');
    canvas.setAttribute('aria-label', label);
    host.appendChild(canvas);
    return canvas;
  }

  function tooltipStyle(c) {
    return {
      backgroundColor: c.surface, titleColor: c.text2, bodyColor: c.text, footerColor: c.text,
      borderColor: c.border, borderWidth: 1, padding: 12, cornerRadius: 12,
      boxWidth: 12, boxHeight: 3, usePointStyle: false,
    };
  }

  function seriesTooltipCallbacks(rows, o) {
    return {
      title: (items) => o.title(rows[items[0].dataIndex]),
      label: (item) => ` ${item.dataset.label} : ${fmtInt(item.parsed.y)}`,
      labelColor: (item) => ({
        borderColor: item.dataset.borderColor, backgroundColor: item.dataset.borderColor,
        borderWidth: 0, borderRadius: 2,
      }),
      footer: (items) => `Total : ${fmtInt(rows[items[0].dataIndex].total)}`,
    };
  }

  // Clavier : flèches, début, fin, Échap
  function attachKeyboard(chart, canvas, count) {
    let current = -1;
    const show = (i) => {
      if (chart.$dead) return;
      current = i;
      const els = chart.data.datasets.map((_, d) => ({ datasetIndex: d, index: i }));
      chart.setActiveElements(els);
      chart.tooltip.setActiveElements(els, { x: chart.getDatasetMeta(0).data[i].x, y: chart.chartArea.top + 10 });
      chart.update();
    };
    const clear = () => {
      if (chart.$dead) return; // le graphique a été remplacé : le retrait du canvas déclenche un blur
      current = -1;
      chart.setActiveElements([]);
      chart.tooltip.setActiveElements([], { x: 0, y: 0 });
      chart.update();
    };
    canvas.addEventListener('keydown', (e) => {
      const last = count - 1;
      let next = null;
      if (e.key === 'ArrowRight') next = current < 0 ? 0 : Math.min(last, current + 1);
      else if (e.key === 'ArrowLeft') next = current < 0 ? last : Math.max(0, current - 1);
      else if (e.key === 'Home') next = 0;
      else if (e.key === 'End') next = last;
      else if (e.key === 'Escape') { clear(); return; }
      if (next === null) return;
      e.preventDefault();
      show(next);
    });
    canvas.addEventListener('blur', clear);
  }

  const axisTicks = (c) => ({ color: c.text2, font: { size: 12 } });

  /* Colonnes empilées (passages par heure) */
  function buildBars(host, rows, o) {
    const canvas = makeCanvas(host, `${o.label}. ${rows.length} colonnes. ` +
      'Flèches gauche et droite pour lire les valeurs, ou voir le tableau sous le graphique.', true);
    const c = themeColors();
    const order = SERIES.map((s) => s.key);
    // Arrondi sur l'extrémité haute de la colonne seulement (segment le plus haut)
    const radius = (key) => (ctx) => {
      const higher = order.slice(order.indexOf(key) + 1).some((k) => rows[ctx.dataIndex][k] > 0);
      return higher ? 0 : { topLeft: RADIUS, topRight: RADIUS, bottomLeft: 0, bottomRight: 0 };
    };
    const chart = new Chart(canvas, {
      type: 'bar',
      data: {
        labels: rows.map((r, i) => o.tick(r, i)),
        datasets: SERIES.map((s) => ({
          label: s.label,
          data: rows.map((r) => r[s.key]),
          backgroundColor: c[s.key],
          borderColor: c.surface,   // liseré de la couleur du fond : sépare les segments
          borderWidth: 1,
          borderSkipped: false,
          borderRadius: radius(s.key),
          maxBarThickness: MAX_BAR,
          categoryPercentage: 0.9,
          barPercentage: 0.75,
        })),
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        interaction: { mode: 'index', intersect: false },
        layout: { padding: { top: 6, right: 4 } },
        scales: {
          x: { stacked: true, grid: { display: false }, border: { color: c.baseline },
            ticks: { ...axisTicks(c), maxRotation: 0, autoSkip: true, autoSkipPadding: 8 } },
          y: { stacked: true, beginAtZero: true, grid: { color: c.grid }, border: { display: false },
            ticks: { ...axisTicks(c), precision: 0, maxTicksLimit: 5, callback: (v) => fmtTick(v) } },
        },
        plugins: {
          legend: { display: false }, // la légende HTML au-dessus du graphique fait foi
          tooltip: { ...tooltipStyle(c), callbacks: seriesTooltipCallbacks(rows, o) },
        },
      },
      plugins: [washPlugin],
    });
    chart.$colors = c;
    attachKeyboard(chart, canvas, rows.length);
    return chart;
  }

  /* Courbes lissées (passages par jour) */
  function buildLines(host, rows, o) {
    const canvas = makeCanvas(host, `${o.label}. ${rows.length} jours. ` +
      'Flèches gauche et droite pour lire les valeurs, ou voir le tableau sous le graphique.', true);
    const c = themeColors();
    const few = rows.length < 3; // une ou deux valeurs : on montre les points
    const gradient = (ctx) => {
      const area = ctx.chart.chartArea;
      if (!area) return 'transparent';
      const g = ctx.chart.ctx.createLinearGradient(0, area.top, 0, area.bottom);
      g.addColorStop(0, c.helmet + '55');
      g.addColorStop(1, c.helmet + '00');
      return g;
    };
    const chart = new Chart(canvas, {
      type: 'line',
      data: {
        labels: rows.map((r, i) => o.tick(r, i)),
        datasets: SERIES.map((s, idx) => ({
          label: s.label,
          data: rows.map((r) => r[s.key]),
          borderColor: c[s.key],
          backgroundColor: idx === 0 ? gradient : 'transparent',
          fill: idx === 0,
          borderWidth: 2.5,
          tension: 0.38,
          pointRadius: few ? 5 : 0,
          pointBackgroundColor: c[s.key],
          pointHoverRadius: 7,
          pointHoverBackgroundColor: c[s.key],
          pointHoverBorderColor: c.surface,
          pointHoverBorderWidth: 3,
        })),
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        interaction: { mode: 'index', intersect: false },
        layout: { padding: { top: 8, right: 10 } },
        scales: {
          x: { grid: { display: false }, border: { color: c.baseline },
            ticks: { ...axisTicks(c), maxRotation: 0, autoSkip: true, autoSkipPadding: 12 } },
          y: { beginAtZero: true, grid: { color: c.grid }, border: { display: false },
            ticks: { ...axisTicks(c), precision: 0, maxTicksLimit: 5, callback: (v) => fmtTick(v) } },
        },
        plugins: {
          legend: { display: false },
          tooltip: { ...tooltipStyle(c), callbacks: seriesTooltipCallbacks(rows, o) },
        },
      },
    });
    chart.$colors = c;
    attachKeyboard(chart, canvas, rows.length);
    return chart;
  }

  /* Jauge en demi-cercle : part avec casque parmi les passages jugés */
  function buildGauge(host, counts) {
    const judged = counts.helmet + counts.no_helmet;
    const canvas = makeCanvas(host, `Taux de port du casque : ${fmtPct(counts.helmet / judged)} ` +
      `(${fmtInt(counts.helmet)} avec casque, ${fmtInt(counts.no_helmet)} sans casque)`, false);
    const c = themeColors();
    const centre = {
      id: 'centre',
      afterDraw(chart) {
        const arc = chart.getDatasetMeta(0).data[0];
        if (!arc) return;
        const ctx = chart.ctx;
        ctx.save();
        ctx.textAlign = 'center';
        ctx.textBaseline = 'alphabetic';
        ctx.fillStyle = c.text;
        ctx.font = `700 34px ${css('--font')}`;
        ctx.fillText(fmtPct(counts.helmet / judged), arc.x, arc.y - arc.outerRadius * 0.2);
        ctx.fillStyle = c.text2;
        ctx.font = `13px ${css('--font')}`;
        ctx.fillText('avec casque', arc.x, arc.y - arc.outerRadius * 0.2 + 22);
        ctx.restore();
      },
    };
    return new Chart(canvas, {
      type: 'doughnut',
      data: {
        labels: ['Avec casque', 'Sans casque'],
        datasets: [{
          data: [counts.helmet, counts.no_helmet],
          backgroundColor: [c.helmet, c.no_helmet],
          borderColor: c.surface,
          borderWidth: 3,
          borderRadius: 6,
          hoverOffset: 4,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        rotation: -90,
        circumference: 180,
        cutout: '72%',
        layout: { padding: { top: 6, bottom: 2 } },
        plugins: {
          legend: { display: false },
          tooltip: {
            ...tooltipStyle(c),
            callbacks: {
              label: (item) => ` ${item.label} : ${fmtInt(item.parsed)} (${fmtPct(item.parsed / judged)})`,
            },
          },
        },
      },
      plugins: [centre],
    });
  }

  /* ---------- Tableaux ---------- */

  function fillTable(table, headers, bodyRows) {
    table.textContent = '';
    const thead = table.createTHead().insertRow();
    headers.forEach((h, i) => {
      const th = document.createElement('th');
      th.scope = 'col';
      th.textContent = h;
      if (i > 0) th.className = 'num';
      thead.appendChild(th);
    });
    const tbody = table.createTBody();
    bodyRows.forEach((cells) => {
      const tr = tbody.insertRow();
      cells.forEach((c, i) => {
        const td = tr.insertCell();
        td.textContent = c;
        if (i > 0) td.className = 'num';
      });
    });
  }

  function seriesCells(r) {
    return [fmtInt(r.helmet), fmtInt(r.no_helmet), fmtInt(r.uncertain), fmtInt(r.total)];
  }

  /* ---------- Dessin des graphiques ---------- */

  const lastDraw = {}; // dernières données reçues, pour redessiner si le thème change
  const BUILDERS = { bar: buildBars, line: buildLines, gauge: buildGauge };

  function draw(id, kind, data, o) {
    const host = $(id);
    lastDraw[id] = { kind, data, o };
    const dark = !!(darkQuery && darkQuery.matches);
    const empty = kind === 'gauge'
      ? data.helmet + data.no_helmet === 0
      : !data.length || data.every((r) => r.total === 0);
    if (empty) {
      destroyChart(id);
      emptyMessage(host, kind === 'gauge'
        ? 'Aucun passage jugé sur cette période.' : 'Aucun passage sur cette période.');
      return;
    }
    if (typeof Chart !== 'function') {
      emptyMessage(host, 'Bibliothèque Chart.js introuvable : voir les tableaux de données.');
      return;
    }
    const sig = JSON.stringify(data);
    const entry = charts[id];
    // Rien n'a changé : on ne touche à rien (l'infobulle ouverte reste en place)
    if (entry && entry.dark === dark && entry.sig === sig) return;
    destroyChart(id);
    charts[id] = { chart: BUILDERS[kind](host, data, o), dark, sig };
  }

  const hourOpts = {
    label: 'Passages par heure de la journée',
    tick: (r) => `${r.hour} h`,
    title: (r) => `${pad2(r.hour)} h – ${pad2((r.hour + 1) % 24)} h`,
  };
  const dayOpts = {
    label: 'Passages par jour',
    tick: (r) => `${r.day.slice(8, 10)}/${r.day.slice(5, 7)}`,
    title: (r) => new Date(parseDay(r.day)).toLocaleDateString('fr-FR',
      { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' }),
  };

  // Changement de thème clair/sombre : on redessine avec les nouvelles couleurs
  if (darkQuery) {
    const onTheme = () => {
      for (const id in lastDraw) draw(id, lastDraw[id].kind, lastDraw[id].data, lastDraw[id].o);
    };
    if (darkQuery.addEventListener) darkQuery.addEventListener('change', onTheme);
    else if (darkQuery.addListener) darkQuery.addListener(onTheme);
  }

  /* ---------- Répartition chiffrée (sous la jauge) ---------- */

  function renderShare(p) {
    const list = $('share-list');
    list.textContent = '';
    SERIES.forEach((s) => {
      const li = document.createElement('li');
      const k = document.createElement('span');
      k.className = 'key ' + s.cls;
      const name = document.createElement('span');
      name.textContent = s.label;
      const n = document.createElement('span');
      n.className = 'n';
      n.textContent = fmtInt(p[s.key]);
      const pc = document.createElement('span');
      pc.className = 'p';
      pc.textContent = p.total ? fmtPct(p[s.key] / p.total) : '–';
      li.append(k, name, n, pc);
      list.appendChild(li);
    });
  }

  /* ---------- Casque par créneau ---------- */

  const SLOTS = [
    { name: 'Matin', range: '6 h – 12 h', from: 6, to: 12 },
    { name: 'Midi', range: '12 h – 14 h', from: 12, to: 14 },
    { name: 'Après-midi', range: '14 h – 18 h', from: 14, to: 18 },
    { name: 'Soir', range: '18 h – 24 h', from: 18, to: 24 },
    { name: 'Nuit', range: '0 h – 6 h', from: 0, to: 6, onlyIfData: true },
  ];

  function renderSlots(hourly) {
    const ul = $('slots');
    ul.textContent = '';
    SLOTS.forEach((slot) => {
      const rows = hourly.filter((r) => r.hour >= slot.from && r.hour < slot.to);
      const helmet = rows.reduce((a, r) => a + r.helmet, 0);
      const no = rows.reduce((a, r) => a + r.no_helmet, 0);
      const total = rows.reduce((a, r) => a + r.total, 0);
      if (slot.onlyIfData && total === 0) return;
      const rate = helmet + no ? helmet / (helmet + no) : null;

      const li = document.createElement('li');
      li.className = 'slot';
      const top = document.createElement('div');
      top.className = 'slot-top';
      const name = document.createElement('span');
      name.className = 'slot-name';
      name.textContent = slot.name;
      const small = document.createElement('small');
      small.textContent = `${slot.range} · ${fmtInt(total)} passage${total > 1 ? 's' : ''}`;
      name.appendChild(small);
      const pct = document.createElement('span');
      pct.className = 'slot-pct';
      pct.textContent = rate === null ? '–' : fmtPct(rate);
      top.append(name, pct);
      const bar = document.createElement('div');
      bar.className = 'bar';
      bar.setAttribute('role', 'img');
      bar.setAttribute('aria-label', `${slot.name} : ${rate === null ? 'aucun passage jugé' : fmtPct(rate) + ' avec casque'}`);
      const fill = document.createElement('span');
      fill.className = 'fill';
      fill.style.width = rate === null ? '0%' : (rate * 100) + '%';
      bar.appendChild(fill);
      li.append(top, bar);
      ul.appendChild(li);
    });
  }

  /* ---------- Points clés ---------- */

  function addInsight(dl, label, value, small) {
    const row = document.createElement('div');
    const dt = document.createElement('dt');
    dt.textContent = label;
    const dd = document.createElement('dd');
    dd.textContent = value;
    if (small) {
      const sm = document.createElement('small');
      sm.textContent = small;
      dd.appendChild(sm);
    }
    row.append(dt, dd);
    dl.appendChild(row);
  }

  function renderInsights(summary, hourly, daily) {
    const dl = $('insights');
    dl.textContent = '';
    const p = summary.period;
    if (!p.total) {
      addInsight(dl, 'Aucune donnée', '–', 'sur cette période');
      return;
    }
    const peak = hourly.reduce((a, r) => (r.total > a.total ? r : a), hourly[0]);
    addInsight(dl, 'Heure de pointe', hourOpts.title(peak), `${fmtInt(peak.total)} passages`);
    const busy = daily.reduce((a, r) => (r.total > a.total ? r : a), daily[0]);
    addInsight(dl, 'Jour le plus chargé', busy.day.slice(8, 10) + '/' + busy.day.slice(5, 7),
      `${fmtInt(busy.total)} passages`);
    addInsight(dl, 'Moyenne par jour', (p.total / Math.max(1, daily.length)).toLocaleString('fr-FR',
      { maximumFractionDigits: 1 }), `sur ${fmtInt(daily.length)} jour${daily.length > 1 ? 's' : ''}`);
    addInsight(dl, 'Sans casque', fmtInt(p.no_helmet),
      p.helmet + p.no_helmet ? fmtPct(p.no_helmet / (p.helmet + p.no_helmet)) + ' des passages jugés' : '');
  }

  /* ---------- Affichage ---------- */

  // Anneau d'un chiffre clé : proportion 0..1 (le dessin est fait en CSS)
  function setRing(id, share) {
    const v = share === null || !isFinite(share) ? 0 : Math.max(0, Math.min(1, share));
    $(id).style.setProperty('--p', String(Math.round(v * 100)));
  }

  function setKpi(id, value, note, ring, share) {
    $('kpi-' + id).textContent = value;
    $('kpi-' + id + '-note').textContent = note;
    setRing('ring-' + id, share);
  }

  function render(summary, hourly, daily, recent) {
    const p = summary.period;
    const t = summary.today;
    const part = (n) => (p.total ? fmtPct(n / p.total) + ' des passages' : 'aucun passage');

    setKpi('today', fmtInt(t.total),
      t.helmet_rate === null ? 'depuis minuit' : `${fmtPct(t.helmet_rate)} avec casque`,
      'today', t.helmet_rate);
    setKpi('total', fmtInt(p.total), `sur ${fmtInt(summary.total.total)} depuis le début`,
      'total', summary.total.total ? p.total / summary.total.total : 0);
    setKpi('helmet', fmtInt(p.helmet), part(p.helmet), 'helmet', p.total ? p.helmet / p.total : 0);
    setKpi('no', fmtInt(p.no_helmet), part(p.no_helmet), 'no', p.total ? p.no_helmet / p.total : 0);
    setKpi('uncertain', fmtInt(p.uncertain), part(p.uncertain), 'uncertain',
      p.total ? p.uncertain / p.total : 0);

    draw('chart-hour', 'bar', hourly, hourOpts);
    draw('chart-day', 'line', daily, dayOpts);
    draw('chart-gauge', 'gauge', { helmet: p.helmet, no_helmet: p.no_helmet }, null);
    renderShare(p);
    renderSlots(hourly);
    renderInsights(summary, hourly, daily);
    fillTable($('table-hour').querySelector('table'),
      ['Heure', 'Avec casque', 'Sans casque', 'Incertain', 'Total'],
      hourly.map((r) => [hourOpts.title(r), ...seriesCells(r)]));
    fillTable($('table-day').querySelector('table'),
      ['Jour', 'Avec casque', 'Sans casque', 'Incertain', 'Total'],
      daily.map((r) => [r.day, ...seriesCells(r)]));

    renderRecent(recent);
  }

  /* Filtre des derniers passages (champ de recherche) */
  function applyRecentFilter() {
    const q = $('search').value.trim().toLowerCase();
    const rows = Array.from($('recent').tBodies[0].rows);
    let shown = 0;
    rows.forEach((tr) => {
      const match = !q || tr.textContent.toLowerCase().includes(q);
      tr.hidden = !match;
      if (match) shown += 1;
    });
    $('recent-none').hidden = !(q && rows.length && shown === 0);
  }

  function renderRecent(events) {
    const body = $('recent').tBodies[0];
    body.textContent = '';
    $('recent-empty').hidden = events.length > 0;
    $('recent').hidden = events.length === 0;
    events.forEach((e) => {
      const s = SERIES.find((x) => x.key === e.status) || SERIES[2];
      const tr = body.insertRow();
      // Sur téléphone, les colonnes confiance / images / caméra sont masquées :
      // la même information apparaît alors sous l'heure (ligne « meta »)
      const when = tr.insertCell();
      const meta = document.createElement('span');
      meta.className = 'meta';
      meta.textContent = `Confiance ${Math.round(e.confidence * 100)}${NBSP}% · ` +
        `${fmtInt(e.frames_observed)} images · ${e.camera_id}`;
      when.append(document.createTextNode(fmtTs(e.timestamp)), meta);
      const st = tr.insertCell();
      const badge = document.createElement('span');
      badge.className = 'badge';
      const key = document.createElement('span');
      key.className = 'key ' + s.cls;
      badge.append(key, document.createTextNode(s.label));
      st.appendChild(badge);
      const conf = tr.insertCell();
      conf.className = 'num';
      const wrap = document.createElement('span');
      wrap.className = 'conf';
      const bar = document.createElement('span');
      bar.className = 'conf-bar';
      const fill = document.createElement('span');
      fill.className = 'conf-fill';
      fill.style.width = Math.round(e.confidence * 100) + '%';
      bar.appendChild(fill);
      wrap.append(bar, document.createTextNode(Math.round(e.confidence * 100) + NBSP + '%'));
      conf.appendChild(wrap);
      const fr = tr.insertCell();
      fr.className = 'num';
      fr.textContent = fmtInt(e.frames_observed);
      tr.insertCell().textContent = e.camera_id;
    });
    applyRecentFilter();
  }

  // Alertes en cours (cloche du bandeau) : connexion, caméra, horloge
  const alerts = { lost: false, stale: false, clock: false };

  function renderAlerts() {
    const msgs = [];
    if (alerts.lost) msgs.push('Connexion au serveur perdue');
    if (alerts.stale) msgs.push('Aucune image reçue de la caméra');
    if (alerts.clock) msgs.push('Horloge du serveur déréglée');
    const el = $('alerts');
    el.dataset.count = String(msgs.length);
    $('alert-count').textContent = String(msgs.length);
    el.title = msgs.length ? msgs.join(' · ') : 'Aucune alerte';
  }

  function setLive(state, text) {
    $('live').dataset.state = state;
    $('live-text').textContent = text;
  }

  function addChip(host, label, value, bad) {
    const chip = document.createElement('span');
    chip.className = 'chip' + (bad ? ' bad' : '');
    const k = document.createElement('span');
    k.className = 'chip-k';
    k.textContent = label;
    const v = document.createElement('span');
    v.className = 'chip-v';
    v.textContent = value;
    chip.append(k, v);
    host.appendChild(chip);
  }

  function renderStatus(status, lost) {
    const el = $('status');
    el.textContent = '';
    el.classList.toggle('lost', !!lost);
    alerts.lost = !!lost;
    if (lost) {
      renderAlerts();
      setLive('bad', 'Connexion perdue');
      addChip(el, 'Serveur', 'injoignable : dernières données affichées', true);
      return;
    }
    const sys = status.system;
    let stale = false;
    if (!status.last_event) {
      addChip(el, 'Dernier passage', 'aucun');
    } else {
      addChip(el, 'Dernier passage', `${since(status.last_event.timestamp, status.now)} (${fmtTs(status.last_event.timestamp)})`);
    }
    if (sys) {
      if (typeof sys.fps === 'number') {
        addChip(el, 'Images/s', sys.fps.toLocaleString('fr-FR', { maximumFractionDigits: 1 }));
      }
      if (typeof sys.temperature_c === 'number') {
        addChip(el, 'Température', sys.temperature_c.toLocaleString('fr-FR', { maximumFractionDigits: 1 }) + ' °C');
      }
      if (sys.last_frame_at) {
        const age = secondsBetween(sys.last_frame_at, status.now);
        if (age > STALE_FRAME_S) {
          stale = true;
          addChip(el, 'Dernière image', `aucune depuis ${fmtDuration(age)}`, true);
        } else {
          addChip(el, 'Dernière image', since(sys.last_frame_at, status.now));
        }
      }
    }
    addChip(el, 'Heure du serveur', status.now.slice(11, 16));
    el.classList.toggle('lost', stale);
    alerts.stale = stale;
    renderAlerts();
    if (stale) setLive('bad', 'Caméra silencieuse');
    else if (sys && sys.last_frame_at) setLive('ok', 'En direct');
    else setLive('unknown', 'Serveur actif');
  }

  // Détecte une horloge de serveur déréglée (le Raspberry Pi n'a pas de pile d'horloge)
  function clockProblem(status) {
    if (typeof status.server_epoch === 'number') {
      const skew = Math.abs(Date.now() / 1000 - status.server_epoch);
      if (skew > CLOCK_SKEW_S) {
        return `L’heure du serveur diffère de ${fmtDuration(skew)} de celle de cet appareil : ` +
          'l’un des deux est mal réglé. Si c’est le Raspberry Pi, les graphiques par heure sont faux.';
      }
    }
    const last = status.last_event;
    if (last && parseTs(last.timestamp) - parseTs(status.now) > 60000) {
      return 'Un passage est daté dans le futur : l’horloge du serveur a changé ou est fausse. ' +
        'Les graphiques par heure peuvent être faux.';
    }
    return null;
  }

  function renderClockWarning(status) {
    const el = $('clock-warning');
    const message = clockProblem(status);
    el.textContent = message || '';
    el.hidden = !message;
    alerts.clock = !!message;
    renderAlerts();
  }

  /* ---------- Période et rafraîchissement ---------- */

  const state = { preset: '7d', debut: null, fin: null };
  let seq = 0;

  function syncControls(debut, fin) {
    document.querySelectorAll('.presets button').forEach((b) => {
      b.setAttribute('aria-pressed', String(b.dataset.preset === state.preset));
    });
    $('debut').value = debut || '';
    $('fin').value = fin || '';
    document.querySelectorAll('.export-link').forEach((link) => {
      link.href = link.dataset.base + queryString(debut, fin);
    });
    const fr = (d) => `${d.slice(8, 10)}/${d.slice(5, 7)}/${d.slice(0, 4)}`;
    $('period-label').textContent = debut || fin
      ? `Période : ${debut ? fr(debut) : 'début'} → ${fin ? fr(fin) : 'aujourd’hui'}`
      : 'Période : toutes les données';
  }

  async function refresh() {
    const mine = ++seq;
    const content = $('content');
    content.classList.add('loading');
    try {
      const status = await getJSON('api/status');
      // La date « d'aujourd'hui » est celle du serveur, comme les horodatages des passages
      const today = status.now.slice(0, 10);
      const [debut, fin] = state.preset === 'custom'
        ? [state.debut, state.fin]
        : presetRange(state.preset, today);
      const qs = queryString(debut, fin);
      const [summary, hourly, daily, recent] = await Promise.all([
        getJSON('api/summary' + qs),
        getJSON('api/hourly' + qs),
        getJSON('api/daily' + qs),
        getJSON('api/recent?limit=20'),
      ]);
      if (mine !== seq) return; // une requête plus récente a pris le relais
      syncControls(debut, fin);
      render(summary, hourly, daily, recent);
      renderStatus(status, false);
      renderClockWarning(status);
    } catch (err) {
      if (mine === seq) renderStatus(null, true);
    } finally {
      if (mine === seq) content.classList.remove('loading');
    }
  }

  function showFormError(message) {
    const el = $('form-error');
    el.textContent = message || '';
    el.hidden = !message;
  }

  document.querySelectorAll('.presets button').forEach((b) => {
    b.addEventListener('click', () => {
      state.preset = b.dataset.preset;
      showFormError('');
      refresh();
    });
  });

  $('filters').addEventListener('submit', (e) => {
    e.preventDefault();
    const debut = $('debut').value || null;
    const fin = $('fin').value || null;
    if (debut && fin && debut > fin) {
      showFormError('La date de début doit précéder la date de fin.');
      return;
    }
    showFormError('');
    if (!debut && !fin) {
      state.preset = 'all';
    } else {
      state.preset = 'custom';
      state.debut = debut;
      state.fin = fin;
    }
    refresh();
  });

  $('search').addEventListener('input', applyRecentFilter);

  // Menu latéral : met en avant la section visible
  const spied = document.querySelectorAll('[data-spy]');
  if (spied.length && 'IntersectionObserver' in window) {
    const obs = new IntersectionObserver((entries) => {
      entries.forEach((en) => {
        if (!en.isIntersecting) return;
        spied.forEach((a) => a.classList.toggle('active', a.dataset.spy === en.target.id));
      });
    }, { rootMargin: '-30% 0px -60% 0px' });
    spied.forEach((a) => { const t = document.getElementById(a.dataset.spy); if (t) obs.observe(t); });
    // En haut de page, c'est toujours « Vue d'ensemble »
    const top = () => {
      if (window.scrollY < 120) spied.forEach((a) => a.classList.toggle('active', a.dataset.spy === 'apercu'));
    };
    window.addEventListener('scroll', top, { passive: true });
    top();
  }

  document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
  setInterval(() => { if (!document.hidden) refresh(); }, REFRESH_MS);
  refresh();
})();
