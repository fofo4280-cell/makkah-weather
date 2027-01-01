// «حركة الهواء: أين يصعد وأين يهبط» (Fahad, 1 Jan 2027: «اعتمد هذا» on the clip with the regions' borders and seats).
// Numbers come from server/climate/airmove.py (ECMWF, every 3 hours): the rise of the lowest 3 km and the spreading part of
// the wind. Coral = the air gathers and rises, blue = it spreads and sinks; the arrows show where it goes; the seat of each
// region takes the colour of the air over it. No times inside the map. The object answers the same calls as stormmove.js
// (load, to, at, goal, on, hide, ready), so ▶, the video and the joined picture use it.
(() => {
  const FAM = '"IBM Plex Sans Arabic",Tahoma,sans-serif', INK = "#13293d", PAPER = "#fcfbf8", UP = 4;
  const RED = [224, 82, 63], BLUE = [47, 127, 184], GREY = [139, 146, 153];
  const mix = (a, b, k) => a.map((x, i) => x + (b[i] - x) * k), rgb = (c) => `rgb(${c.map(Math.round).join()})`;
  const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const ms = (t) => Date.parse(t + ":00:00Z");      // Makkah hours kept as they are
  const pic = (u, cors) => new Promise((ok, no) => { const i = new Image(); if (cors) i.crossOrigin = "anonymous"; i.onload = () => ok(i); i.onerror = () => no(new Error("picture " + u.slice(0, 80))); i.src = u; });
  let logo = null; pic("logo.png").then((i) => { logo = i; }, () => {});

  let baseP = null;
  const base = () => baseP || (baseP = (async () => {
    const r = await fetch("air-base.json?v=2"); if (!r.ok) throw new Error("air-base " + r.status);
    const B = await r.json(), relief = await pic(B.relief);
    try { await Promise.all([500, 700].map((w) => document.fonts.load(`${w} 20px "IBM Plex Sans Arabic"`, "مكة"))); } catch (_) {}
    return { ...B, relief, L: new Path2D(B.land), O: new Path2D(B.bord), R: new Path2D(B.reg) };
  })().catch((e) => { baseP = null; throw e; }));

  async function read(b, url) {
    const i = await pic(url, true), n = b.nx * b.ny, c = document.createElement("canvas");
    if (i.width !== b.nx || i.height !== b.ny * b.t.length) throw new Error("air data and its block differ");
    c.width = i.width; c.height = i.height;
    const x = c.getContext("2d", { willReadFrequently: true }); x.drawImage(i, 0, 0);
    return b.t.map((_, q) => {
      const d = x.getImageData(0, q * b.ny, b.nx, b.ny).data, o = { y: new Float32Array(n), u: new Float32Array(n), v: new Float32Array(n) };
      for (let k = 0; k < n; k++) { o.y[k] = (d[4 * k] - 128) / 8; o.u[k] = (d[4 * k + 1] - 128) / 20; o.v[k] = (d[4 * k + 2] - 128) / 20; }
      return o;
    });
  }

  function make(host, spec) {
    host.classList.add("storm-map", "air-map"); host.dir = "rtl";
    host.innerHTML = `<canvas class="st-cv" role="img" aria-label="${spec.label}"></canvas>
      <div class="air-key"><span><i class="up"></i>يتجمع ويصعد</span><span><i class="dn"></i>يتفرق ويهبط</span></div><p class="gl-wait">جارٍ تجهيز الخريطة…</p>`;
    const view = host.querySelector("canvas"), wait = host.querySelector(".gl-wait");
    const me = { ok: false, ready: Promise.resolve(false), cv: document.createElement("canvas") };
    const S = { key: "", gen: 0, t: null, goal: null, from: 0, at: 0, dur: 1, raf: 0, shown: null };
    let G = null, tmp = document.createElement("canvas");
    me.cv.width = 990; me.cv.height = 1180;

    const seg = (t) => { let k = 0; while (k < G.T.length - 2 && t >= G.T[k + 1]) k++; return [k, Math.min(1, Math.max(0, (t - G.T[k]) / (G.T[k + 1] - G.T[k])))]; };
    // a smooth curve through the four points around the place: no squares of the half-degree grid
    const w4 = (f) => [((2 - f) * f - 1) * f / 2, ((3 * f - 5) * f * f + 2) / 2, ((4 - 3 * f) * f + 1) * f / 2, (f - 1) * f * f / 2];
    const smp = (A, x, y) => {
      const nx = G.nx, ny = G.ny; x = Math.min(nx - 1.001, Math.max(0, x)); y = Math.min(ny - 1.001, Math.max(0, y));
      const i = x | 0, j = y | 0, a = w4(x - i), b = w4(y - j); let s = 0;
      for (let q = 0; q < 4; q++) { const o = Math.min(ny - 1, Math.max(0, j + q - 1)) * nx; let r = 0; for (let p = 0; p < 4; p++) r += a[p] * A[o + Math.min(nx - 1, Math.max(0, i + p - 1))]; s += b[q] * r; }
      return s;
    };
    const gx = (X) => (X / G.B.geo[2] + G.B.geo[0] - G.lon0) * 2, gy = (Y) => (G.lat0 - G.B.geo[1] + Y / G.B.geo[3]) * 2;
    // the air between two model hours passes evenly from one to the other
    const blend = (t) => {
      const [k, f] = seg(t), s = f * f * (3 - 2 * f), A = G.F[k], B = G.F[k + 1] || A, o = {};
      for (const c of ["y", "u", "v"]) { const r = o[c] = new Float32Array(A[c].length); for (let i = 0; i < r.length; i++) r[i] = A[c][i] * (1 - s) + B[c][i] * s; }
      return o;
    };
    function shade(F) {
      const w = (G.nx - 1) * UP, h = (G.ny - 1) * UP;
      if (tmp.width !== w || tmp.height !== h) { tmp.width = w; tmp.height = h; }
      const x = tmp.getContext("2d"), im = x.createImageData(w, h), d = im.data;
      for (let j = 0, o = 0; j < h; j++) for (let i = 0; i < w; i++, o += 4) {
        const v = smp(F.y, (i + .5) / UP, (j + .5) / UP), c = mix([255, 255, 255], v > 0 ? [217, 64, 47] : [31, 111, 174], Math.min(1, Math.abs(v) / 13));
        d[o] = c[0]; d[o + 1] = c[1]; d[o + 2] = c[2]; d[o + 3] = 255 * .68 * Math.min(1, Math.abs(v) / 8);
      }
      x.putImageData(im, 0, 0);
    }
    const ST = 1.45, SL = 1.3, TAG = 23;
    function tags(C) {        // where each name stands; the arrows under a name are left out
      C.font = `700 ${TAG}px ${FAM}`;
      return G.B.town.map(([n, x, y, s]) => {
        const w = C.measureText(n).width + 16, h = TAG + 9;
        const X = s === "e" ? x + 10 : s === "w" ? x - 10 - w : x - w / 2, Y = s === "n" ? y - 10 - h : s === "s" ? y + 10 : y - h / 2;
        return { n, x, y, X, Y, w, h };
      });
    }
    function arrows(C, F, P) {
      const B = G.B, [W, N, kx, ky] = B.geo, E = W + B.w / kx, Z = N - B.h / ky;
      C.lineCap = C.lineJoin = "round";
      for (let la = Z + .8; la < N - .3; la += SL) for (let lo = W + .9; lo < E - .3; lo += ST) {
        const x = (lo - W) * kx, y = (N - la) * ky, a = (lo - G.lon0) * 2, b = (G.lat0 - la) * 2;
        if (P.some((p) => x > p.X - 13 && x < p.X + p.w + 13 && y > Math.min(p.Y, p.y) - 12 && y < Math.max(p.Y + p.h, p.y) + 12)) continue;
        const u = smp(F.u, a, b), v = smp(F.v, a, b), sp = Math.hypot(u, v); if (sp < .2) continue;
        const L = Math.min(3.3, Math.max(1.35, sp)) * 14.6, dx = u / sp, dy = -v / sp, hd = Math.min(12, L * .42);
        const k = Math.min(1, Math.max(0, smp(F.y, a, b) / 2.4 + .5)), x1 = x + dx * L / 2, y1 = y + dy * L / 2;
        const p = new Path2D(); p.moveTo(x - dx * L / 2, y - dy * L / 2); p.lineTo(x1 - dx * hd * .7, y1 - dy * hd * .7);
        const q = new Path2D(); q.moveTo(x1, y1); q.lineTo(x1 - dx * hd + dy * hd * .5, y1 - dy * hd - dx * hd * .5); q.lineTo(x1 - dx * hd - dy * hd * .5, y1 - dy * hd + dx * hd * .5); q.closePath();
        C.globalAlpha = Math.min(1, (sp - .2) / .25);      // a wind too weak to point anywhere fades out
        C.strokeStyle = PAPER; C.lineWidth = 6.4; C.stroke(p); C.lineWidth = 3; C.stroke(q);
        C.strokeStyle = C.fillStyle = rgb(mix(BLUE, RED, k)); C.lineWidth = 3.4; C.stroke(p); C.fill(q);
      }
      C.globalAlpha = 1;
    }
    // the whole map in base units (B.w x B.h); C already carries the scale
    function map(C, t) {
      const B = G.B, [W, N, kx, ky] = B.geo, F = blend(t);
      C.save(); C.beginPath(); C.rect(0, 0, B.w, B.h); C.clip();
      C.fillStyle = PAPER; C.fillRect(0, 0, B.w, B.h); C.fillStyle = "#efe9dc"; C.fill(B.L, "evenodd");
      C.save(); C.clip(B.L, "evenodd"); C.globalAlpha = .2; C.globalCompositeOperation = "multiply"; C.drawImage(B.relief, 0, 0, B.w, B.h); C.restore();
      shade(F); C.imageSmoothingEnabled = true; C.imageSmoothingQuality = "high";
      C.drawImage(tmp, (G.lon0 - W) * kx, (N - G.lat0) * ky, (G.nx - 1) / 2 * kx, (G.ny - 1) / 2 * ky);
      C.lineJoin = "round"; C.globalAlpha = .6; C.strokeStyle = "#9a9282"; C.lineWidth = 1; C.stroke(B.O);
      C.globalAlpha = 1; C.strokeStyle = "#8b9698"; C.lineWidth = 1.1; C.stroke(B.L);
      C.globalAlpha = .66; C.strokeStyle = "#3f4f5c"; C.lineWidth = 1.5; C.stroke(B.R); C.globalAlpha = 1;
      const P = tags(C); arrows(C, F, P);
      C.font = `700 ${TAG}px ${FAM}`; C.direction = "rtl"; C.textAlign = "center"; C.textBaseline = "alphabetic";
      for (const p of P) {
        const v = smp(F.y, gx(p.x), gy(p.y)), k = Math.min(1, Math.abs(v)) ** 2;
        C.fillStyle = INK; C.strokeStyle = "#fff"; C.lineWidth = 2; C.beginPath(); C.arc(p.x, p.y, 4.6, 0, 7); C.fill(); C.stroke();
        C.fillStyle = rgb(mix(GREY, v > 0 ? RED : BLUE, k)); C.beginPath(); C.roundRect(p.X, p.Y, p.w, p.h, 9); C.fill(); C.stroke();
        C.fillStyle = "#fff"; C.fillText(p.n, p.X + p.w / 2, p.Y + p.h * .735);
      }
      C.restore();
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
        G = { ...b, B, F, T: b.t.map(ms) };
        view.style.aspectRatio = `${B.w}/${B.h}`; me.cv.height = 2 * Math.round((128 + B.h * me.cv.width / B.w + 72) / 2);
        me.ok = true; wait.hidden = true; S.shown = null; if (S.goal != null) S.t = S.goal; kick(); return true;
      }).catch((e) => { console.warn("[air]", e); if (gen === S.gen) { S.key = ""; if (scene.fail) scene.fail(); } return false; });
      return me.ready;
    };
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
      const y = top + mh + 36;
      [[W - 60, RED, "الهواء يتجمع ويصعد"], [W / 2 - 60, BLUE, "الهواء يتفرق ويهبط"]].forEach(([x, c, s]) => {
        C.fillStyle = rgb(c); C.beginPath(); C.arc(x, y, 10, 0, 7); C.fill(); text(s, x - 24, y + 9, 26, "#3f4c58", 500, "right");
      });
      return cv;
    };
    // hPa/h at a place at the shown moment
    me.value = (la, lo) => {
      if (!me.ok || S.t == null) return null; const x = (lo - G.lon0) * 2, y = (G.lat0 - la) * 2; if (x < 0 || y < 0 || x > G.nx - 1 || y > G.ny - 1) return null;
      return smp(blend(S.t).y, x, y);
    };
    // the regions' seats the air rises over and those it sinks over at a model hour, as their tags show
    me.say = (i) => {
      if (!G || !G.F[i]) return "";
      const v = G.B.town.map(([n, x, y]) => [smp(G.F[i].y, gx(x), gy(y)), n]).sort((a, b) => b[0] - a[0]);
      const list = (a) => a.map((q) => q[1]).join("، "), up = v.filter((q) => q[0] >= 1), dn = v.filter((q) => q[0] <= -1).reverse();
      const some = (a) => a.length > 6 ? list(a.slice(0, 5)) + " وغيرها" : list(a);
      return [up.length ? "يصعد الهواء على " + some(up) : "", dn.length ? (up.length ? "ويهبط على " : "يهبط الهواء على ") + some(dn) : ""].filter(Boolean).join("، ") || "الهواء شبه ساكن رأسيًا على مدن المناطق";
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
  window.SWRF_AIR = { make, ms, base };
})();
