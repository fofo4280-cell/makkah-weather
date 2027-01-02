// «اجتماع عناصر المطر» (Fahad, 1 Jan 2027: «بيئة محفزة، نهر جوي، رفع، رطوبة، أخدود: تتعزز فرص الأمطار»): per day, which of
// the four ingredients ECMWF puts over each region (server/climate/rainmix.py). The more that meet, the stronger the region's
// colour; the signs under its name say which. Same still map as airmove.js, and the object answers the same calls
// (load, to, at, goal, on, hide, ready), so ▶, the video and the joined picture use it.
(() => {
  const FAM = '"IBM Plex Sans Arabic",Tahoma,sans-serif', INK = "#13293d", PAPER = "#fcfbf8", GR = "#5f6b76", RED = "#e0523f";
  const ALPHA = [0, .09, .27, .56, .86], SIGN = ["رفع", "رطوبة عميقة", "نهر جوي", "أخدود"];
  const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const ms = (d) => Date.parse(d + "T15:00:00Z"), DAY = 864e5;
  let logo = null; { const i = new Image(); i.onload = () => { logo = i; }; i.src = "logo.png"; }
  // the name's place (lat, lon); two more numbers: the region's own place when its name stands over the sea
  const NAME = { "تبوك": ["تبوك", 27.75, 37.3], "الجوف": ["الجوف", 29.5, 39.1], "الحدود الشمالية": ["الحدود الشمالية", 30.45, 43], "حائل": ["حائل", 27.5, 41.3],
    "القصيم": ["القصيم", 25.9, 43.9], "المدينة المنورة": ["المدينة", 25, 39.2], "مكة المكرمة": ["مكة", 22.2, 41.4], "الباحة": ["الباحة", 19.9, 38.2, 20.15, 41.35],
    "عسير": ["عسير", 19.5, 43.45], "جازان": ["جازان", 16.75, 39.8, 17.1, 42.6], "نجران": ["نجران", 18.35, 47.3], "الرياض": ["الرياض", 23.3, 45.9], "الشرقية": ["الشرقية", 23, 50] };

  // the four signs: an arrow up, a drop, two waves, a trough
  function sign(C, k, x, y, s, on) {
    C.save(); C.translate(x, y); C.scale(s, s); C.lineCap = C.lineJoin = "round"; C.lineWidth = .17; C.globalAlpha = .2 + .8 * on;
    C.strokeStyle = C.fillStyle = on > .5 ? INK : "#7d868e"; C.beginPath();
    if (k === 0) { C.moveTo(0, .42); C.lineTo(0, -.4); C.moveTo(-.3, -.1); C.lineTo(0, -.42); C.lineTo(.3, -.1); C.stroke(); }
    if (k === 1) { C.moveTo(0, -.46); C.bezierCurveTo(.12, -.2, .34, 0, .34, .16); C.arc(0, .14, .34, 0, Math.PI); C.bezierCurveTo(-.34, 0, -.12, -.2, 0, -.46); C.fill(); }
    if (k === 2) { for (const q of [-.18, .18]) { C.moveTo(-.44, q); C.bezierCurveTo(-.24, q - .26, -.16, q - .26, 0, q); C.bezierCurveTo(.16, q + .26, .24, q + .26, .44, q); } C.stroke(); }
    if (k === 3) { C.moveTo(-.44, -.32); C.bezierCurveTo(-.16, -.32, -.18, .38, 0, .38); C.bezierCurveTo(.18, .38, .16, -.32, .44, -.32); C.stroke(); }
    C.restore();
  }

  function make(host, spec) {
    host.classList.add("storm-map", "air-map"); host.dir = "rtl";
    host.innerHTML = `<canvas class="st-cv" role="img" aria-label="${spec.label}"></canvas><div class="mix-key">${SIGN.map((s) => `<span><canvas width="44" height="44"></canvas>${s}</span>`).join("")}</div><p class="gl-wait">جارٍ تجهيز الخريطة…</p>`;
    host.querySelectorAll(".mix-key canvas").forEach((c, k) => sign(c.getContext("2d"), k, 22, 22, 38, 1));
    const view = host.querySelector("canvas"), wait = host.querySelector(".gl-wait");
    const me = { ok: false, ready: Promise.resolve(false), cv: document.createElement("canvas") };
    const S = { key: null, gen: 0, t: null, goal: null, from: 0, at: 0, dur: 1, raf: 0, shown: null };
    let G = null; me.cv.width = 990; me.cv.height = 1240;

    function map(C, t) {
      const B = G.B, [W, N, kx, ky] = B.geo, last = G.days.length - 1;
      const q = Math.min(last, Math.max(0, (t - G.T[0]) / DAY)), i = Math.min(Math.max(0, last - 1), Math.floor(q)), u = q - i, f = u * u * (3 - 2 * u);
      const P = G.days[i].r, Q = (G.days[i + 1] || G.days[i]).r, sum = (a) => a.reduce((x, y) => x + y, 0);
      C.save(); C.beginPath(); C.rect(0, 0, B.w, B.h); C.clip();
      C.fillStyle = PAPER; C.fillRect(0, 0, B.w, B.h); C.fillStyle = "#efe9dc"; C.fill(B.L, "evenodd");
      C.save(); C.clip(B.L, "evenodd"); C.globalAlpha = .2; C.globalCompositeOperation = "multiply"; C.drawImage(B.relief, 0, 0, B.w, B.h); C.restore();
      C.fillStyle = RED;
      for (const n in G.fill) { if (!P[n] || !Q[n]) continue; C.globalAlpha = ALPHA[sum(P[n])] * (1 - f) + ALPHA[sum(Q[n])] * f; if (C.globalAlpha > 0) C.fill(G.fill[n], "evenodd"); }
      C.lineJoin = "round"; C.globalAlpha = .6; C.strokeStyle = "#9a9282"; C.lineWidth = 1; C.stroke(B.O);
      C.globalAlpha = 1; C.strokeStyle = "#8b9698"; C.lineWidth = 1.1; C.stroke(B.L);
      C.globalAlpha = .66; C.strokeStyle = "#3f4f5c"; C.lineWidth = 1.4; C.stroke(B.R); C.globalAlpha = 1;
      C.direction = "rtl"; C.textAlign = "center"; C.textBaseline = "alphabetic"; C.font = `700 22px ${FAM}`;
      for (const n in NAME) {
        if (!P[n] || !Q[n]) continue;
        const [s, la, lo, la2, lo2] = NAME[n], x = (lo - W) * kx, y = (N - la) * ky, w = Math.max(90, C.measureText(s).width + 14);
        if (la2) { C.strokeStyle = "#3f4f5c"; C.lineWidth = 1.3; C.beginPath(); C.moveTo(x + w / 2, y); C.lineTo((lo2 - W) * kx, (N - la2) * ky); C.stroke(); }
        C.fillStyle = "rgba(252,251,248,.93)"; C.beginPath(); C.roundRect(x - w / 2, y - 28, w, 56, 10); C.fill();
        C.fillStyle = INK; C.fillText(s, x, y - 6);
        for (let k = 0; k < 4; k++) sign(C, k, x + 31.5 - k * 21, y + 13, 18, P[n][k] * (1 - f) + Q[n][k] * f);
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

    me.load = (b, scene) => {
      S.scene = scene; if (S.key === b) { kick(); return me.ready; }
      S.key = b; const gen = ++S.gen; me.ok = false; wait.hidden = false;
      me.ready = window.SWRF_AIR.base().then((B) => {
        if (gen !== S.gen) return false;
        G = { B, days: b.days, T: b.days.map((x) => ms(x.d)), fill: Object.fromEntries(Object.entries(B.fill).map(([n, p]) => [n, new Path2D(p)])) };
        view.style.aspectRatio = `${B.w}/${B.h}`; me.cv.height = 2 * Math.round((128 + B.h * me.cv.width / B.w + 116) / 2);
        me.ok = true; wait.hidden = true; S.shown = null; if (S.goal != null) S.t = S.goal; kick(); return true;
      }).catch((e) => { console.warn("[mix]", e); if (gen === S.gen) { S.key = null; if (scene.fail) scene.fail(); } return false; });
      return me.ready;
    };
    me.to = (t) => {
      if (S.goal === t) { kick(); return; }
      S.goal = t; S.from = S.t; S.at = performance.now(); S.dur = 600;
      if (S.t == null || !me.ok || calm()) S.t = t;
      kick();
    };
    me.hide = (b) => { host.hidden = b; if (!b) kick(); };
    me.on = () => !host.hidden && me.ok; me.goal = () => S.goal; me.now = () => S.t;
    // a moment on demand, for the video and the joined picture
    me.at = async (t) => {
      await me.ready; if (!me.ok) return null;
      const cv = me.cv, W = cv.width, C = cv.getContext("2d"), z = W / G.B.w, top = 128, mh = Math.round(G.B.h * z);
      const text = (s, x, y, px, col, w, al) => { C.font = `${w} ${px}px ${FAM}`; C.fillStyle = col; C.textAlign = al; C.direction = "rtl"; C.fillText(s, x, y); };
      C.setTransform(1, 0, 0, 1, 0, 0); C.fillStyle = "#f6f4ef"; C.fillRect(0, 0, W, cv.height);
      if (logo) { C.save(); C.beginPath(); C.arc(W - 62, 62, 34, 0, 7); C.clip(); C.drawImage(logo, W - 96, 28, 68, 68); C.restore(); }
      text("فهد العيسي", W - 110, 54, 28, INK, 700, "right"); text(S.scene.model, W - 110, 94, 25, GR, 400, "right");
      text(S.scene.day(t), 30, 76, 34, INK, 700, "left");
      C.setTransform(z, 0, 0, z, 0, top); map(C, t); C.setTransform(1, 0, 0, 1, 0, 0);
      const y = top + mh + 36;
      SIGN.forEach((s, k) => { const x = W - [46, 205, 470, 715][k]; sign(C, k, x, y, 34, 1); text(s, x - 28, y + 9, 27, INK, 500, "right"); });
      const e = S.scene.env(t); if (e) { C.fillStyle = e.on ? RED : "#b9bfc3"; C.beginPath(); C.arc(W - 46, y + 48, 9, 0, 7); C.fill(); text(e.t, W - 74, y + 57, 25, GR, 500, "right"); }
      return cv;
    };
    // the region at a place and the ingredients over it on the shown day
    me.value = (la, lo) => {
      if (!me.ok || S.goal == null) return ""; const [W, N, kx, ky] = G.B.geo, C = document.createElement("canvas").getContext("2d");
      const n = Object.keys(G.fill).find((k) => C.isPointInPath(G.fill[k], (lo - W) * kx, (N - la) * ky, "evenodd")); if (!n) return "";
      const r = (G.days.find((x) => ms(x.d) === S.goal) || G.days[0]).r[n]; if (!r) return "";
      const a = SIGN.filter((_, k) => r[k]); return `${n}: ${a.length ? a.join("، ") : "لا عنصر حاضر"}`;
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
  window.SWRF_MIX = { make, ms, NAME };
})();
