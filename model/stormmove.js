// The moving storms of the card «العواصف الرعدية على مسار النهر» (Fahad, 30 Dec 2026: «يهمني فيها حركة العواصف الرعدية»;
// a calm light map after a busy one was refused, and no times inside the map: «احذف التواريخ داخل الخريطة»).
// Numbers come from server/climate/stormmove.py: chance, river and the storms' own movement per model hour. The storms are
// carried along that movement between two hours, and one line follows the centre of the main storm. The object answers the
// same calls as a globe of globe.js (load, to, at, goal, on, hide, ready), so ▶, the video and the joined picture use it.
(() => {
  const FAM = '"IBM Plex Sans Arabic",Tahoma,sans-serif', AR = (s) => String(s).replace(/\d/g, (c) => "٠١٢٣٤٥٦٧٨٩"[c]);
  const ST = [[8, 251, 224, 190, 0], [14, 251, 224, 190, .7], [25, 247, 190, 135, .86], [38, 240, 146, 92, .92], [52, 224, 90, 71, .94], [66, 176, 48, 68, .95], [82, 110, 18, 48, .96]];
  const LUT = Array.from({ length: 101 }, (_, v) => {
    let k = 0; while (k < ST.length - 2 && v > ST[k + 1][0]) k++;
    const a = ST[k], b = ST[k + 1], f = Math.min(1, Math.max(0, (v - a[0]) / (b[0] - a[0])));
    return a.slice(1).map((x, i) => x + (b[i + 1] - x) * f);
  });
  const RIVER = [124, 196, 192], INK = "#13293d", PAPER = "#fcfbf8", UP = 4;
  const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const ms = (t) => Date.parse(t + ":00:00Z");      // Makkah hours kept as they are
  const pic = (u, cors) => new Promise((ok, no) => { const i = new Image(); if (cors) i.crossOrigin = "anonymous"; i.onload = () => ok(i); i.onerror = () => no(new Error("picture " + u.slice(0, 80))); i.src = u; });
  let logo = null; pic("logo.png").then((i) => { logo = i; }, () => {});

  // the still map under the storms, the same for both models
  let baseP = null;
  const base = () => baseP || (baseP = (async () => {
    const r = await fetch("storm-base.json?v=3"); if (!r.ok) throw new Error("storm-base " + r.status);
    const B = await r.json(), relief = await pic(B.relief);
    try { await Promise.all([500, 700].map((w) => document.fonts.load(`${w} 20px "IBM Plex Sans Arabic"`, "مكة"))); } catch (_) {}
    return { ...B, relief, L: new Path2D(B.land), O: new Path2D(B.bord) };
  })().catch((e) => { baseP = null; throw e; }));

  async function read(b, url) {
    const i = await pic(url, true), n = b.nx * b.ny, c = document.createElement("canvas");
    if (i.width !== b.nx * 2 || i.height !== b.ny * b.t.length) throw new Error("storm data and its block differ");
    c.width = i.width; c.height = i.height;
    const x = c.getContext("2d", { willReadFrequently: true }); x.drawImage(i, 0, 0);
    return b.t.map((_, q) => {
      const d = x.getImageData(0, q * b.ny, i.width, b.ny).data, o = { p: new Float32Array(n), g: new Float32Array(n), x: new Float32Array(n), y: new Float32Array(n) };
      for (let j = 0, k = 0; j < b.ny; j++) for (let e = 0; e < b.nx; e++, k++) {
        const l = (j * 2 * b.nx + e) * 4, r = l + b.nx * 4;
        o.p[k] = d[l] / 2.5; o.g[k] = d[l + 1] * 4; o.x[k] = (d[r] - 128) / 20; o.y[k] = (d[r + 1] - 128) / 20;
      }
      return o;
    });
  }

  function make(host, spec) {
    host.classList.add("storm-map"); host.dir = "rtl";
    host.innerHTML = `<canvas class="st-cv" role="img" aria-label="${spec.label}"></canvas>
      <div class="st-key"><span>١٠٪</span><i></i><span>٨٠٪</span><span>احتمال العاصفة</span><em></em><span>النهر الجوي</span></div><p class="gl-wait">جارٍ تجهيز الخريطة…</p>`;
    const view = host.querySelector("canvas"), wait = host.querySelector(".gl-wait");
    const me = { ok: false, ready: Promise.resolve(false), cv: document.createElement("canvas") };
    const S = { key: "", gen: 0, t: null, goal: null, from: 0, at: 0, dur: 1, raf: 0, shown: null };
    let G = null, tmp = document.createElement("canvas");
    me.cv.width = 990; me.cv.height = 1074;

    const seg = (t) => { let k = 0; while (k < G.T.length - 2 && t >= G.T[k + 1]) k++; return [k, Math.min(1, Math.max(0, (t - G.T[k]) / (G.T[k + 1] - G.T[k])))]; };
    const smp = (A, x, y) => {
      const nx = G.nx, ny = G.ny; x = Math.min(nx - 1.001, Math.max(0, x)); y = Math.min(ny - 1.001, Math.max(0, y));
      const i = x | 0, j = y | 0, a = x - i, b = y - j, o = j * nx + i;
      return (A[o] * (1 - a) + A[o + 1] * a) * (1 - b) + (A[o + nx] * (1 - a) + A[o + nx + 1] * a) * b;
    };
    const soft = (a) => {
      const nx = G.nx, ny = G.ny, r = new Float32Array(nx * ny);
      for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
        let v = 0, w = 0;
        for (let b = -1; b < 2; b++) for (let c = -1; c < 2; c++) { const y = j + b, x = i + c; if (x < 0 || y < 0 || x >= nx || y >= ny) continue; const h = (b ? 1 : 2) * (c ? 1 : 2); v += h * a[y * nx + x]; w += h; }
        r[j * nx + i] = v / w;
      }
      return r;
    };
    // the storms are carried along their own movement between two model hours, not faded in place
    function field(t) {
      const [k, f] = seg(t), A = G.F[k], B = G.F[k + 1] || A, nx = G.nx, ny = G.ny, p = new Float32Array(nx * ny), q = new Float32Array(nx * ny);
      for (let j = 0, o = 0; j < ny; j++) for (let i = 0; i < nx; i++, o++) {
        const dx = A.x[o], dy = A.y[o];
        p[o] = smp(A.p, i - f * dx, j - f * dy) * (1 - f) + smp(B.p, i + (1 - f) * dx, j + (1 - f) * dy) * f;
        q[o] = A.g[o] * (1 - f) + B.g[o] * f;
      }
      const P = soft(p), Q = soft(q), w = (nx - 1) * UP, h = (ny - 1) * UP;
      if (tmp.width !== w || tmp.height !== h) { tmp.width = w; tmp.height = h; }
      const x = tmp.getContext("2d"), im = x.createImageData(w, h), d = im.data;
      for (let j = 0, o = 0; j < h; j++) for (let i = 0; i < w; i++, o += 4) {
        const gx = (i + .5) / UP, gy = (j + .5) / UP, r = .34 * Math.min(1, Math.max(0, (smp(Q, gx, gy) - 235) / 70));
        const c = LUT[Math.min(100, Math.max(0, Math.round(smp(P, gx, gy))))], a = c[3] + r * (1 - c[3]);
        if (!a) continue;
        for (let e = 0; e < 3; e++) d[o + e] = (c[e] * c[3] + RIVER[e] * r * (1 - c[3])) / a;
        d[o + 3] = a * 255;
      }
      x.putImageData(im, 0, 0);
    }
    const same = (a, b) => !!(a && b && a[5] === b[5]);
    // the centre between two hours of one spell, on a smooth curve through its neighbours
    const pt = (k, f) => {
      const c = G.c, a = c[k], b = same(a, c[k + 1]) ? c[k + 1] : null;
      if (!a) return null; if (!b || !f) return [a.X, a.Y];
      const p = same(a, c[k - 1]) ? c[k - 1] : a, q = same(b, c[k + 2]) ? c[k + 2] : b;
      const h = (i) => .5 * (2 * a[i] + (b[i] - p[i]) * f + (2 * p[i] - 5 * a[i] + 4 * b[i] - q[i]) * f * f + (3 * a[i] - p[i] - 3 * b[i] + q[i]) * f * f * f);
      return [h("X"), h("Y")];
    };
    function track(C, t) {
      const [k, f] = seg(t), c = G.c;
      // a spell that ends here fades out in the first half of the step, the next one appears in the second half
      let n = k, u = f, al = 1;
      if (f > 0 && !same(c[k], c[k + 1])) { if (f < .5) al = 1 - 2 * f; else { n = k + 1; al = 2 * f - 1; } u = 0; }
      if (!c[n] || al <= 0) return;
      let k0 = n; while (same(c[k0 - 1], c[n])) k0--;
      C.save(); C.globalAlpha = al; C.lineCap = C.lineJoin = "round";
      const now = pt(n, u), L = new Path2D(); L.moveTo(c[k0].X, c[k0].Y);
      for (let i = k0; i <= n; i++) for (let q = 0; q < 8; q++) { if (i === n && q / 8 > u) break; L.lineTo(...pt(i, q / 8)); }
      L.lineTo(...now);
      C.globalAlpha = al * .8; C.strokeStyle = PAPER; C.lineWidth = 6; C.stroke(L); C.globalAlpha = al; C.strokeStyle = INK; C.lineWidth = 2.6; C.stroke(L);
      let kept = null;
      for (let i = k0; i <= n; i++) {
        const q = c[i]; if (kept && Math.hypot(kept.X - q.X, kept.Y - q.Y) < 12) continue; kept = q;
        C.beginPath(); C.arc(q.X, q.Y, 3.2, 0, 7); C.fillStyle = INK; C.fill(); C.strokeStyle = PAPER; C.lineWidth = 1.6; C.stroke();
      }
      C.beginPath(); C.arc(now[0], now[1], 8, 0, 7); C.fillStyle = PAPER; C.fill(); C.strokeStyle = INK; C.lineWidth = 3.4; C.stroke();
      C.restore();
    }
    // the whole map in base units (B.w x B.h); C already carries the scale
    function map(C, t) {
      const B = G.B, [W, N, kx, ky] = B.geo;
      C.save(); C.beginPath(); C.rect(0, 0, B.w, B.h); C.clip();
      C.fillStyle = PAPER; C.fillRect(0, 0, B.w, B.h); C.fillStyle = "#efe9dc"; C.fill(B.L, "evenodd");
      C.save(); C.clip(B.L, "evenodd"); C.globalAlpha = .16; C.globalCompositeOperation = "multiply"; C.drawImage(B.relief, 0, 0, B.w, B.h); C.restore();
      field(t); C.imageSmoothingEnabled = true; C.imageSmoothingQuality = "high";
      C.drawImage(tmp, (G.lon0 - W) * kx, (N - G.lat0) * ky, (G.nx - 1) / 4 * kx, (G.ny - 1) / 4 * ky);
      C.globalAlpha = .5; C.strokeStyle = "#9a9282"; C.lineWidth = .9; C.stroke(B.O); C.globalAlpha = 1; C.strokeStyle = "#8b9698"; C.lineWidth = 1.1; C.stroke(B.L);
      C.font = `500 20px ${FAM}`; C.direction = "rtl"; C.textBaseline = "alphabetic"; C.lineJoin = "round";
      for (const [n, x, y, s] of B.town) {     // s: the name right of its dot, left of it (over the sea) or above it
        C.beginPath(); C.arc(x, y, 3, 0, 7); C.fillStyle = "#5f6b76"; C.fill();
        const [tx, ty] = s === "t" ? [x, y - 11] : [s === "l" ? x - 9 : x + 9, y + 6];
        C.textAlign = s === "t" ? "center" : s === "l" ? "right" : "left"; C.globalAlpha = .82; C.strokeStyle = PAPER; C.lineWidth = 5; C.strokeText(n, tx, ty); C.globalAlpha = 1; C.fillStyle = "#3f4c58"; C.fillText(n, tx, ty);
      }
      track(C, t); C.restore();
    }
    function draw() {
      const w = Math.round(view.clientWidth * Math.min(2.5, devicePixelRatio || 1)); if (!w) return;
      const h = Math.round(w * G.B.h / G.B.w), id = `${S.t}|${w}|${S.gen}`; if (S.shown === id) return; S.shown = id;
      if (view.width !== w || view.height !== h) { view.width = w; view.height = h; }
      const C = view.getContext("2d"); C.setTransform(w / G.B.w, 0, 0, w / G.B.w, 0, 0); map(C, S.t);
    }
    function loop() {
      S.raf = 0; if (!me.ok || host.hidden) return;
      if (S.t == null) S.t = S.goal;
      if (S.t !== S.goal) { const u = Math.min(1, (performance.now() - S.at) / S.dur); S.t = u >= 1 ? S.goal : S.from + (S.goal - S.from) * u; }
      if (S.t != null) draw();
      if (S.t !== S.goal) kick();
    }
    const kick = () => { if (!S.raf) S.raf = requestAnimationFrame(loop); };
    new ResizeObserver(kick).observe(view);

    me.load = (b, url, scene) => {
      S.scene = scene; if (S.key === url) { kick(); return me.ready; }
      S.key = url; const gen = ++S.gen; me.ok = false; wait.hidden = false; wait.textContent = "جارٍ تجهيز الخريطة…";
      me.ready = Promise.all([base(), read(b, url)]).then(([B, F]) => {
        if (gen !== S.gen) return false;
        const [W, N, kx, ky] = B.geo;
        G = { ...b, B, F, T: b.t.map(ms), c: b.c.map((c) => c && Object.assign(c.slice(), { X: (c[0] - W) * kx, Y: (N - c[1]) * ky })) };
        view.style.aspectRatio = `${B.w}/${B.h}`; me.cv.height = 2 * Math.round((128 + B.h * me.cv.width / B.w + 72) / 2); me.ok = true; wait.hidden = true; S.shown = null; if (S.goal != null) S.t = S.goal; kick(); return true;
      }).catch((e) => { console.warn("[storms]", e); if (gen === S.gen) { S.key = ""; if (scene.fail) scene.fail(); } return false; });
      return me.ready;
    };
    // one step of the slider takes most of a second, at an even pace, so ▶ moves the storms without a stop
    me.to = (t) => {
      if (S.goal === t) { kick(); return; }
      const one = G && S.t != null && Math.abs(t - S.t) <= 7 * 36e5; S.goal = t; S.from = S.t; S.at = performance.now(); S.dur = one ? 880 : 420;
      if (S.t == null || !me.ok || calm()) S.t = t;
      kick();
    };
    me.hide = (b) => { host.hidden = b; if (!b) kick(); };
    me.on = () => !host.hidden && me.ok; me.goal = () => S.goal; me.now = () => S.t;
    // a moment on demand, for the video and the joined picture: its day and model stand above the map, the key under it
    me.at = async (t) => {
      await me.ready; if (!me.ok) return null;
      const cv = me.cv, W = cv.width, C = cv.getContext("2d"), z = W / G.B.w, top = 128, mh = Math.round(G.B.h * z);
      const text = (s, x, y, px, col, w, al) => { C.font = `${w} ${px}px ${FAM}`; C.fillStyle = col; C.textAlign = al; C.direction = "rtl"; C.fillText(s, x, y); };
      C.setTransform(1, 0, 0, 1, 0, 0); C.fillStyle = "#f6f4ef"; C.fillRect(0, 0, W, cv.height);
      if (logo) { C.save(); C.beginPath(); C.arc(W - 62, 62, 34, 0, 7); C.clip(); C.drawImage(logo, W - 96, 28, 68, 68); C.restore(); }
      text("فهد العيسي", W - 110, 54, 28, INK, 700, "right"); text(S.scene.model, W - 110, 94, 25, "#5f6b76", 400, "right");
      text(S.scene.day(t), 30, 76, 34, INK, 700, "left");
      C.setTransform(z, 0, 0, z, 0, top); map(C, t); C.setTransform(1, 0, 0, 1, 0, 0);
      const y = top + mh + 36, g = C.createLinearGradient(130, 0, 560, 0);
      [["#fbe0be", 0], ["#f4a261", .3], ["#e05a47", .58], ["#8f1d3a", 1]].forEach(([c, s]) => g.addColorStop(s, c));
      C.fillStyle = g; C.beginPath(); C.roundRect(130, y - 7, 430, 14, 7); C.fill();
      text("١٠٪", 118, y + 9, 25, "#5f6b76", 400, "right"); text("٨٠٪", 572, y + 9, 25, "#5f6b76", 400, "left"); text("احتمال العاصفة", 645, y + 9, 25, "#5f6b76", 400, "left");
      C.fillStyle = "#c9e4e0"; C.beginPath(); C.roundRect(W - 176, y - 9, 26, 18, 5); C.fill(); text("النهر الجوي", W - 30, y + 9, 25, "#5f6b76", 400, "right");
      return cv;
    };
    // chance at a place at the shown moment
    me.value = (la, lo) => {
      if (!me.ok) return null; const x = (lo - G.lon0) * 4, y = (G.lat0 - la) * 4; if (x < 0 || y < 0 || x > G.nx - 1 || y > G.ny - 1) return null;
      const [k, f] = seg(S.t), B = G.F[k + 1] || G.F[k]; return smp(G.F[k].p, x, y) * (1 - f) + smp(B.p, x, y) * f;
    };
    // where the main storm is strongest at a model hour, and where it is heading
    me.say = (i) => {
      if (!G) return "";
      const c = G.c, a = c[i]; if (!a) return "لا عواصف واضحة على المملكة والبحر الأحمر في هذه الساعة";
      const [W, N, kx, ky] = G.B.geo, x = (a[3] - W) * kx, y = (N - a[4]) * ky, KM = 111 / ky;
      const D8 = (dx, dy, w) => w[Math.round((Math.atan2(dy, dx) + 2 * Math.PI) / (Math.PI / 4)) % 8];
      const [d, n, tx, ty] = G.B.town.map(([n, tx, ty]) => [Math.hypot(tx - x, ty - y) * KM, n, tx, ty]).sort((p, q) => p[0] - q[0])[0];
      const where = d < 90 ? `قرب ${n}` : `${D8(x - tx, ty - y, ["شرق", "شمال شرق", "شمال", "شمال غرب", "غرب", "جنوب غرب", "جنوب", "جنوب شرق"])} ${n}`;
      const j = same(a, c[i + 1]) ? i : same(a, c[i - 1]) ? i - 1 : -1;
      let dir = "";
      if (j >= 0) {
        const dx = c[j + 1].X - c[j].X, dy = c[j].Y - c[j + 1].Y, km = Math.hypot(dx, dy) * KM / ((G.T[j + 1] - G.T[j]) / 108e5);
        dir = km < 20 ? "، شبه ثابتة" : "، تتجه " + D8(dx, dy, ["شرقًا", "نحو الشمال الشرقي", "شمالًا", "نحو الشمال الغربي", "غربًا", "نحو الجنوب الغربي", "جنوبًا", "نحو الجنوب الشرقي"]);
      }
      return `أقواها ${where} ${AR(a[2])}٪${dir}`;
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
  window.SWRF_STORM = { make, ms };
})();
