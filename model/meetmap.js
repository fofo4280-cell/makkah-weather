// «لقاء الأخدود بالرطوبة» (Fahad, 2 Jan 2027, on the cause map of his four-day video: «هذه الخريطة جميلة لماذا ليس لدينا مثلها في
// الموقع», «ارسمها لاكبر قدر ممكن من الأيام يغطيه الاوروبي»). Numbers come from server/climate/meetmap.py (ECMWF, 15 days):
// sand to teal = water of the air column, ink lines = height at 500 hPa, coral dashes = axis of the trough, moving strokes =
// wind at 850 hPa, coral when it blows from the south. The axis pales after day 5 and again after day 7, as it loses skill.
// A second view on the button «التقارب والتشتت» (Fahad, 2 Jan 2027: «لو وضعنا مكانها تشتت الرياح وتقاربها وهي تتحرك مع الاخدود»):
// where the air gathers and rises or spreads and sinks (ECMWF vertical motion at 700 hPa) and its wind, from ecmeetc.webp, fetched when first asked for.
// No times inside the map. The object answers the same calls as airmove.js, so ▶, the video and the joined picture use it.
(() => {
  const FAM = '"IBM Plex Sans Arabic",Tahoma,sans-serif', INK = "#0b2029", CORAL = "#fa765a", UP = 6, H3 = 108e5, DAY = 864e5;
  const COL = ["#f1e7d6", "#e6e3d3", "#cfe3da", "#a9d8cd", "#79c5ba", "#48a9a4", "#23848c"].map((c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16)));
  const LEV = [10, 15, 20, 25, 32, 40];
  const LUT = new Uint8Array(3 * 1024);      // 0..64 mm in 1/16 mm: bands with a soft edge
  for (let i = 0; i < 1024; i++) {
    let c = COL[0]; const q = i / 16;
    LEV.forEach((l, k) => { const f = Math.min(1, Math.max(0, (q - l) / .5 + .5)); c = c.map((a, j) => a + (COL[k + 1][j] - a) * f); });
    LUT.set(c.map(Math.round), 3 * i);
  }
  const ms = (t) => Date.parse(t + ":00:00Z"), calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const pic = (u, cors) => new Promise((ok, no) => { const i = new Image(); if (cors) i.crossOrigin = "anonymous"; i.onload = () => ok(i); i.onerror = () => no(new Error("picture " + u.slice(0, 80))); i.src = u; });
  const noise = (i) => { const v = Math.sin(i * 127.1 + 11.7) * 43758.5453; return v - Math.floor(v); };
  let logo = null; pic("logo.png").then((i) => { logo = i; }, () => {});

  let baseP = null;
  const base = () => baseP || (baseP = (async () => {
    const r = await fetch("meet-base.json?v=1"); if (!r.ok) throw new Error("meet-base " + r.status);
    const B = await r.json();
    try { await Promise.all([500, 700].map((w) => document.fonts.load(`${w} 20px "IBM Plex Sans Arabic"`, "مكة"))); } catch (_) {}
    return { ...B, L: new Path2D(B.land), O: new Path2D(B.bord) };
  })().catch((e) => { baseP = null; throw e; }));

  async function read(b, url) {
    const i = await pic(url, true), n = b.nx * b.ny, c = document.createElement("canvas");
    if (i.width !== b.nx || i.height !== 2 * b.ny * b.t.length) throw new Error("meeting data and its block differ");
    c.width = b.nx; c.height = 2 * b.ny;
    const x = c.getContext("2d", { willReadFrequently: true });
    return b.t.map((_, k) => {
      x.drawImage(i, 0, -2 * b.ny * k);
      const d = x.getImageData(0, 0, b.nx, 2 * b.ny).data, o = { q: new Float32Array(n), u: new Float32Array(n), v: new Float32Array(n), z: new Float32Array(n) };
      for (let p = 0; p < n; p++) {
        o.q[p] = d[4 * p] / 3; o.u[p] = (d[4 * p + 1] - 128) / 4; o.v[p] = (d[4 * p + 2] - 128) / 4;
        o.z[p] = 4800 + (d[4 * (p + n)] * 256 + d[4 * (p + n) + 1]) / 20;
      }
      return o;
    });
  }

  async function readC(b, url) {
    const i = await pic(url, true), n = b.nx * b.ny, c = document.createElement("canvas");
    if (i.width !== b.nx || i.height !== b.ny * b.t.length) throw new Error("gathering data and its block differ");
    c.width = b.nx; c.height = b.ny;
    const x = c.getContext("2d", { willReadFrequently: true });
    return b.t.map((_, k) => {
      x.drawImage(i, 0, -b.ny * k);
      const d = x.getImageData(0, 0, b.nx, b.ny).data, o = { gu: new Float32Array(n), gv: new Float32Array(n), g: new Float32Array(n) };
      for (let p = 0; p < n; p++) { const r = (d[4 * p + 2] - 128) / 16; o.gu[p] = (d[4 * p] - 128) / 16; o.gv[p] = (d[4 * p + 1] - 128) / 16; o.g[p] = r * Math.abs(r); }
      return o;
    });
  }

  function make(host, spec) {
    host.classList.add("storm-map", "meet-map"); host.dir = "rtl";
    host.innerHTML = `<canvas class="st-cv" role="img" aria-label="${spec.label}"></canvas>
      <div class="meet-key"><span>هواء جاف<i></i>رطب</span><span><b></b><u>رياح جنوبية</u></span><span><b class="o"></b><u>غيرها</u></span></div><p class="gl-wait">جارٍ تجهيز الخريطة…</p>`;
    const view = host.querySelector("canvas"), wait = host.querySelector(".gl-wait");
    const me = { ok: false, ready: Promise.resolve(false), cv: document.createElement("canvas") };
    const S = { key: "", gen: 0, t: null, goal: null, from: 0, at: 0, dur: 1, raf: 0, last: 0, seen: false, start: null, mode: "wind" };
    const WORDS = { wind: ["رياح جنوبية", "غيرها"], conv: ["تتقارب", "تتشتت"] }, conv = () => S.mode === "conv" && !!G.C;
    let G = null; const tmp = document.createElement("canvas"), still = document.createElement("canvas"), sv = document.createElement("canvas");
    me.cv.width = 990; me.cv.height = 1024;

    const seg = (t) => { let k = 0; while (k < G.T.length - 2 && t >= G.T[k + 1]) k++; return [k, Math.min(1, Math.max(0, (t - G.T[k]) / (G.T[k + 1] - G.T[k])))]; };
    const blend = (t, c) => { const [k, f] = seg(t), A = G.F[k][c], B = G.F[k + 1][c], r = new Float32Array(A.length); for (let i = 0; i < r.length; i++) r[i] = A[i] + (B[i] - A[i]) * f; return r; };
    const bil = (A, x, y) => { const nx = G.nx; if (!(x >= 0 && y >= 0 && x < nx - 1 && y < G.ny - 1)) return 0; const i = x | 0, j = y | 0, a = x - i, b = y - j, p = j * nx + i; return (A[p] * (1 - a) + A[p + 1] * a) * (1 - b) + (A[p + nx] * (1 - a) + A[p + nx + 1] * a) * b; };
    // the grid drawn finer by a smooth curve through four points, along the rows and then along the columns
    const W4 = (n) => Array.from({ length: n }, (_, k) => { const f = k / n; return [((2 - f) * f - 1) * f / 2, ((3 * f - 5) * f * f + 2) / 2, ((4 - 3 * f) * f + 1) * f / 2, (f - 1) * f * f / 2]; });
    function fine(A, n) {
      const { nx, ny } = G, w = (nx - 1) * n + 1, h = (ny - 1) * n + 1, M = new Float32Array(w * ny), R = new Float32Array(w * h), K = W4(n);
      for (let j = 0; j < ny; j++) for (let i = 0; i < w; i++) { const p = (i / n) | 0, k = K[i % n]; let s = 0; for (let q = 0; q < 4; q++) s += k[q] * A[j * nx + Math.min(nx - 1, Math.max(0, p + q - 1))]; M[j * w + i] = s; }
      for (let j = 0; j < h; j++) { const p = (j / n) | 0, k = K[j % n], o = [0, 1, 2, 3].map((q) => Math.min(ny - 1, Math.max(0, p + q - 1)) * w); for (let i = 0; i < w; i++) R[j * w + i] = k[0] * M[o[0] + i] + k[1] * M[o[1] + i] + k[2] * M[o[2] + i] + k[3] * M[o[3] + i]; }
      return { R, w, h };
    }
    // where the map units of a grid place are
    const X = (i) => (G.lon0 + i / 2 - G.B.geo[0]) * G.B.geo[2], Y = (j) => (G.B.geo[1] - G.lat0 + j / 2) * G.B.geo[3];
    function lines(z, step = 30, one = 0) {        // heights every 30 m, or the one level `one`
      const n = 2, { R, w, h } = fine(z, n), P = new Path2D();
      const pt = (x, y) => [X(x / n), Y(y / n)];
      for (let j = 0; j < h - 1; j++) for (let i = 0; i < w - 1; i++) {
        const o = j * w + i, a = R[o], b = R[o + 1], c = R[o + w + 1], d = R[o + w], lo = Math.min(a, b, c, d), hi = Math.max(a, b, c, d);
        for (let l = step ? Math.ceil(lo / step) * step : one; l < hi && l >= lo; l += step || 1e9) {
          const e = [];
          if ((a < l) !== (b < l)) e.push(pt(i + (l - a) / (b - a), j)); if ((b < l) !== (c < l)) e.push(pt(i + 1, j + (l - b) / (c - b)));
          if ((d < l) !== (c < l)) e.push(pt(i + (l - d) / (c - d), j + 1)); if ((a < l) !== (d < l)) e.push(pt(i, j + (l - a) / (d - a)));
          for (let q = 0; q + 1 < e.length; q += 2) { P.moveTo(...e[q]); P.lineTo(...e[q + 1]); }
        }
      }
      return P;
    }
    // everything that stands still at a moment, in base units; C already carries the scale
    function ground(C, t) {
      const B = G.B, { R, w, h } = fine(blend(t, "q"), UP), x = tmp.getContext("2d");
      if (tmp.width !== w || tmp.height !== h) { tmp.width = w; tmp.height = h; }
      const im = x.createImageData(w, h), d = im.data;
      for (let i = 0, o = 0; i < R.length; i++, o += 4) { const k = 3 * Math.min(1023, Math.max(0, (R[i] * 16) | 0)); d[o] = LUT[k]; d[o + 1] = LUT[k + 1]; d[o + 2] = LUT[k + 2]; d[o + 3] = 255; }
      x.putImageData(im, 0, 0);
      C.imageSmoothingEnabled = true; C.imageSmoothingQuality = "high";
      const px = .5 / UP; C.drawImage(tmp, X(-px), Y(-px), X(G.nx - 1 + px) - X(-px), Y(G.ny - 1 + px) - Y(-px));
      C.lineJoin = C.lineCap = "round"; C.strokeStyle = "#77807f"; C.lineWidth = 1.5; C.stroke(B.L); C.globalAlpha = .8; C.stroke(B.O);
      C.globalAlpha = .9; C.strokeStyle = INK; C.lineWidth = 2.4; C.stroke(lines(blend(t, "z"))); C.globalAlpha = 1;
    }
    function halo(C, s, x, y, px, col, al) {
      C.font = `700 ${px}px ${FAM}`; C.textAlign = al; C.direction = "rtl"; C.textBaseline = "alphabetic"; C.lineJoin = "round";
      C.strokeStyle = col === INK ? "#fbf8f1" : INK; C.lineWidth = px * .2; C.strokeText(s, x, y); C.fillStyle = col; C.fillText(s, x, y);
    }
    // the troughs of a moment: between two model hours each line passes evenly, and it fades where it begins or ends
    const sureAt = (t) => { const lead = (t - G.T[0]) / DAY; return lead <= 5 ? 1 : lead <= 5.5 ? 1 - .7 * (lead - 5) : lead <= 7 ? .65 : lead <= 7.5 ? .65 - .5 * (lead - 7) : .4; };
    function axes(t) {
      const [k, f] = seg(t), A = G.ax[k], B = G.ax[k + 1], o = [], sure = sureAt(t);
      for (const id of new Set([...A, ...B].map((a) => a[0]))) {
        const a = A.find((q) => q[0] === id), b = B.find((q) => q[0] === id), p = a || b, q = b || a;
        o.push({ v: p.map((z, i) => z + (q[i] - z) * f), al: (a ? 1 - f : 0) + (b ? f : 0), sure });
      }
      return o;
    }
    function top(C, t) {
      const [W, N, kx, ky] = G.B.geo;
      halo(C, "المملكة", (45.2 - W) * kx, (N - 23.9) * ky, 32, INK, "center");
      for (const { v, al, sure } of axes(t)) {
        const at = (y) => (v[1] + v[2] * (y - 31) - W) * kx, y0 = v[3], y1 = v[4];
        C.setLineDash([24, 14]); C.lineCap = "butt"; C.globalAlpha = al * sure;
        for (const [w, c] of [[13, INK], [7, CORAL]]) { C.strokeStyle = c; C.lineWidth = w; C.beginPath(); C.moveTo(at(y1), (N - y1) * ky); C.lineTo(at(y0), (N - y0) * ky); C.stroke(); }
        C.setLineDash([]); C.globalAlpha = al * Math.max(.7, sure);
        const s = sure < .6 ? "إشارة مبكرة لأخدود" : "محور الأخدود", x = at(y1); C.font = `700 32px ${FAM}`;
        const w = C.measureText(s).width, r = x + 22 + w < G.B.w - 8;
        if (x > -30 && x < G.B.w + 30) halo(C, s, r ? Math.max(8, x + 22) : Math.min(G.B.w - 8, x - 22), Math.max(40, (N - Math.min(y1, 37.2)) * ky + 16), 32, CORAL, r ? "left" : "right");
        C.globalAlpha = 1;
      }
    }
    function streaks(C, u, v, clock) {
      const [W, N, kx, ky] = G.B.geo, gx = (lo) => (lo - G.lon0) * 2, gy = (la) => (G.lat0 - la) * 2, L = 2.2;
      C.lineCap = "round"; C.lineWidth = 3.8;
      for (let i = 0; i < 420; i++) {
        const z = clock + noise(i + 500) * L, c = Math.floor(z / L), q = z - c * L;
        let la = 12 + 27 * noise(i * 3.1 + c * 17.3), lo = 24 + 36 * noise(i * 5.7 + c * 29.9), a = 0, b = 0; const P = [[lo, la]], n = Math.floor(q * 30);
        for (let k = 0; k < n; k++) { a = bil(u, gx(lo), gy(la)); b = bil(v, gx(lo), gy(la)); lo += a * .0042; la += b * .0042; P.push([lo, la]); }
        const sp = Math.hypot(a, b); if (sp < 4 || P.length < 3) continue;
        C.globalAlpha = .85 * Math.min(1, q / .4, (L - q) / .5) * Math.min(1, (sp - 4) / 5); C.strokeStyle = b > 3 ? "#e0533a" : "#3c6f86";
        C.beginPath(); P.slice(-16).forEach(([x, y], k) => (k ? C.lineTo((x - W) * kx, (N - y) * ky) : C.moveTo((x - W) * kx, (N - y) * ky))); C.stroke();
      }
      C.globalAlpha = 1;
    }
    // the places where the air gathers and rises (coral) or spreads and sinks (blue), by 2 hPa/h or more, and on a fixed net the
    // wind of that gathering: direction and length are those of the place
    const RISE = 2;
    let zone = { id: "" };
    function zones(C, t) {
      const g = wind(t).g, n = 8, id = `${t}|${S.gen}`;
      if (zone.id !== id) {
        const { R, w, h } = fine(g, n), cv = zone.cv || document.createElement("canvas"); if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
        const x = cv.getContext("2d"), im = x.createImageData(w, h), d = im.data;
        for (let j = 0, i = 0; j < h; j++) for (let k = 0; k < w; k++, i++) {
          const v = R[i], m = Math.abs(v), o = 4 * i, up = v > 0; if (m < RISE) continue;
          const line = ((up ? k + j : k - j + 9000) % 9) < 2.6;
          d[o] = up ? 224 : 47; d[o + 1] = up ? 72 : 111; d[o + 2] = up ? 48 : 168; d[o + 3] = 255 * (up ? (line ? Math.min(.8, .35 + m / 18) : .1) : (line ? .38 : .05));
        }
        x.putImageData(im, 0, 0); zone = { id, cv, L: lines(g, 0, RISE) };
      }
      const p = .5 / n; C.drawImage(zone.cv, X(-p), Y(-p), X(G.nx - 1 + p) - X(-p), Y(G.ny - 1 + p) - Y(-p));
      C.strokeStyle = "#e04830"; C.lineWidth = 3; C.lineCap = C.lineJoin = "round"; C.stroke(zone.L);
    }
    function arrows(C, a, sure) {
      const [W, N, kx, ky] = G.B.geo, gx = (lo) => (lo - G.lon0) * 2, gy = (la) => (G.lat0 - la) * 2;
      C.lineCap = C.lineJoin = "round";
      for (let la = 13, r = 0; la < 39; la += 2, r++) for (let lo = 24.8 + (r % 2) * 1.2; lo < 60; lo += 2.4) {
        const u = bil(a.gu, gx(lo), gy(la)), v = bil(a.gv, gx(lo), gy(la)), s = Math.hypot(u, v), g = bil(a.g, gx(lo), gy(la)), m = Math.abs(g); if (s < 1 || m < 1.2) continue;
        const l = Math.min(5, s) * 11.5, dx = u / s, dy = -v / s, x = (lo - W) * kx, y = (N - la) * ky, x1 = x + dx * l / 2, y1 = y + dy * l / 2, h = Math.min(13, 5 + l * .2), t = Math.atan2(dy, dx), L = new Path2D();
        L.moveTo(x - dx * l / 2, y - dy * l / 2); L.lineTo(x1, y1); L.moveTo(x1 - h * Math.cos(t - .55), y1 - h * Math.sin(t - .55)); L.lineTo(x1, y1); L.lineTo(x1 - h * Math.cos(t + .55), y1 - h * Math.sin(t + .55));
        C.globalAlpha = sure * Math.min(1, (s - 1) / .5) * Math.min(1, m - 1.2); C.strokeStyle = "#fbf8f1"; C.lineWidth = 7; C.stroke(L); C.strokeStyle = g > 0 ? "#c93a22" : "#2f6fa8"; C.lineWidth = 3.6; C.stroke(L);
      }
      C.globalAlpha = 1;
    }
    const moving = (C, t, clock) => { const a = wind(t); if (conv()) { const k = sureAt(t); C.globalAlpha = k; zones(C, t); arrows(C, a, k); } else streaks(C, a.u, a.v, clock); };
    let uv = { t: null };
    const wind = (t) => (uv.t === t && uv.n === S.gen && uv.c === !!G.C ? uv : (uv = { t, n: S.gen, c: !!G.C, u: blend(t, "u"), v: blend(t, "v"), ...(G.C ? { gu: blend(t, "gu"), gv: blend(t, "gv"), g: blend(t, "g") } : {}) }));
    const sizeTo = (c, w, h) => { if (c.width !== w || c.height !== h) { c.width = w; c.height = h; return true; } return false; };

    function draw() {
      const w = Math.round(view.clientWidth * Math.min(2, devicePixelRatio || 1)); if (!w) return;
      const h = Math.round(w * G.B.h / G.B.w), z = w / G.B.w, id = `${S.t}|${w}|${S.gen}`;
      sizeTo(view, w, h);
      if (S.shown !== id) { S.shown = id; sizeTo(still, w, h); const c = still.getContext("2d"); c.setTransform(z, 0, 0, z, 0, 0); ground(c, S.t); }
      const C = view.getContext("2d"); C.setTransform(1, 0, 0, 1, 0, 0); C.drawImage(still, 0, 0);
      C.setTransform(z, 0, 0, z, 0, 0); moving(C, S.t, calm() ? 1 : performance.now() / 1000); top(C, S.t);
    }
    function loop(now) {
      S.raf = 0; if (!me.ok || host.hidden) return;
      const move = S.t !== S.goal;
      if (now - S.last < 30 && !move) { kick(); return; }
      S.last = now; if (S.t == null) S.t = S.goal;
      if (S.t !== S.goal) { const u = Math.min(1, (performance.now() - S.at) / S.dur); S.t = u >= 1 ? S.goal : S.from + (S.goal - S.from) * u; }
      if (S.t != null) draw();
      if (S.t !== S.goal || (S.seen && !document.hidden && !calm())) kick();      // the wind moves only while the map is on screen
    }
    const kick = () => { if (!S.raf) S.raf = requestAnimationFrame(loop); };
    new ResizeObserver(kick).observe(view);
    document.addEventListener("visibilitychange", kick);
    new IntersectionObserver((e) => { S.seen = e[e.length - 1].isIntersecting; if (S.seen) kick(); }).observe(view);
    // the file (1 MB) is fetched when the card comes near the screen, or when the video or the joined picture asks
    const go = () => { const s = S.start; S.start = null; if (s) s(); };
    new IntersectionObserver((e) => { S.near = e[e.length - 1].isIntersecting; if (S.near) go(); }, { rootMargin: "900px 0px" }).observe(host);

    me.load = (b, url, scene) => {
      S.scene = scene; if (S.key === url) { kick(); return me.ready; }
      S.cp = null; S.curl = scene.conv; S.key = url; const gen = ++S.gen; me.ok = false; wait.hidden = false; go();
      me.ready = new Promise((ok) => { S.start = ok; }).then(() => (gen === S.gen ? Promise.all([base(), read(b, url)]) : [])).then(([B, F]) => {
        if (gen !== S.gen) return false;
        G = { ...b, B, F, T: b.t.map(ms) };
        view.style.aspectRatio = `${B.w}/${B.h}`; me.cv.height = 2 * Math.round((128 + B.h * me.cv.width / B.w + 72) / 2);
        me.ok = true; wait.hidden = true; S.shown = null; if (S.goal != null) S.t = S.goal; if (S.mode === "conv") me.mode("conv"); kick(); return true;
      }).catch((e) => { console.warn("[meet]", e); if (gen === S.gen) { S.key = ""; if (scene.fail) scene.fail(); } return false; });
      if (S.near) go();
      return me.ready;
    };
    me.to = (t) => {
      if (S.goal === t) { kick(); return; }
      const one = G && S.t != null && Math.abs(t - S.t) <= 7 * 36e5; S.goal = t; S.from = S.t; S.at = performance.now(); S.dur = one ? 880 : 420;
      if (S.t == null || !me.ok || calm()) S.t = t;
      kick();
    };
    // "wind" or "conv"; resolves to false when the gathering could not be read
    me.mode = (m) => {
      S.mode = m; host.querySelectorAll(".meet-key u").forEach((e, i) => { e.textContent = WORDS[m][i]; }); host.classList.toggle("conv", m === "conv");
      kick(); if (m !== "conv" || !me.ok || !S.curl) return Promise.resolve(m !== "conv" || !!S.curl);
      const gen = S.gen, g = G;
      return S.cp || (S.cp = readC(g, S.curl).then((R) => { if (gen === S.gen) { g.F.forEach((o, k) => Object.assign(o, R[k])); g.C = true; kick(); } return true; })
        .catch((e) => { console.warn("[meet]", e); S.cp = null; return false; }));
    };
    me.hide = (b) => { host.hidden = b; if (!b) kick(); };
    me.on = () => !host.hidden && me.ok; me.goal = () => S.goal; me.now = () => S.t;
    // a moment on demand, for the video and the joined picture: its day and model stand above the map, the key under it
    me.at = async (t) => {
      go(); await me.ready; if (!me.ok) return null; if (S.mode === "conv") await S.cp;
      const cv = me.cv, W = cv.width, C = cv.getContext("2d"), z = W / G.B.w, y0 = 128, mh = Math.round(G.B.h * z), K = WORDS[conv() ? "conv" : "wind"];
      const text = (s, x, y, px, col, w, al) => { C.font = `${w} ${px}px ${FAM}`; C.fillStyle = col; C.textAlign = al; C.direction = "rtl"; C.textBaseline = "alphabetic"; C.fillText(s, x, y); };
      C.setTransform(1, 0, 0, 1, 0, 0); C.globalAlpha = 1; C.fillStyle = "#f6f4ef"; C.fillRect(0, 0, W, cv.height);
      if (logo) { C.save(); C.beginPath(); C.arc(W - 62, 62, 34, 0, 7); C.clip(); C.drawImage(logo, W - 96, 28, 68, 68); C.restore(); }
      text("فهد العيسي", W - 110, 54, 28, INK, 700, "right"); text(S.scene.model, W - 110, 94, 25, "#5f6b76", 400, "right");
      text(S.scene.day(t), 30, 76, 34, INK, 700, "left");
      C.save(); C.setTransform(z, 0, 0, z, 0, y0); C.beginPath(); C.rect(0, 0, G.B.w, G.B.h); C.clip(); ground(C, t); moving(C, t, t / H3 % 5000); top(C, t); C.restore();
      const y = y0 + mh + 44; text("هواء جاف", W - 30, y, 26, "#3f4c58", 500, "right");
      COL.forEach((c, i) => { C.fillStyle = `rgb(${c})`; C.fillRect(W - 190 - i * 44, y - 21, 44, 24); }); text("رطب", W - 470, y, 26, "#3f4c58", 500, "right");
      [[430, "#e0533a", K[0]], [206, conv() ? "#2f6fa8" : "#3c6f86", K[1]]].forEach(([x, c, s]) => { C.strokeStyle = c; C.lineWidth = 6; C.lineCap = "round"; C.beginPath(); C.moveTo(x, y - 8); C.lineTo(x - 30, y - 8); C.stroke(); text(s, x - 44, y, 26, "#3f4c58", 500, "right"); });
      return cv;
    };
    // the water of the air column and the wind at a place at the shown moment
    me.value = (la, lo) => {
      if (!me.ok || S.t == null) return null; const x = (lo - G.lon0) * 2, y = (G.lat0 - la) * 2, a = wind(S.t); if (x < 0 || y < 0 || x > G.nx - 1 || y > G.ny - 1) return null;
      return { q: bil(blend(S.t, "q"), x, y), u: bil(a.u, x, y), v: bil(a.v, x, y), g: conv() ? bil(a.g, x, y) : null };
    };
    let dn = null;
    view.addEventListener("pointerdown", (e) => { dn = [e.clientX, e.clientY]; });
    view.addEventListener("pointerup", (e) => {
      if (!dn || !me.ok || Math.hypot(e.clientX - dn[0], e.clientY - dn[1]) > 8) return;
      const r = view.getBoundingClientRect(), [W, N, kx, ky] = G.B.geo;
      spec.tap(N - (e.clientY - r.top) / r.height * G.B.h / ky, W + (e.clientX - r.left) / r.width * G.B.w / kx);
    });
    return me;
  }
  window.SWRF_MEET = { make, ms };
})();
