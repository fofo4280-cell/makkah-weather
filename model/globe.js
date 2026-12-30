// The turning globe of the oscillation page (Fahad, 30 Dec 2026: «الأنهار الجوية اجعلها على صورة كرة أرضية مثل ما نسوي
// حنا في مقطع الفيديو … وحط مكانه حركة قلب الحدث الدافئ على هيئة الكرة الأرضية»): the globe of our clips, drawn on the page.
// The field comes as grey panels in one WebP (server globedata.py); a WebGL2 shader wraps it with the ground
// (globe-base.webp) on a sphere, fades from one panel to the next, and a 2D canvas adds the lines, names, the core, the
// day and the key in the clips' identity. One finger turns it; the page still scrolls up and down over it.
//   SWRF_GLOBE.ok                    this browser can draw it
//   SWRF_GLOBE.make(host, spec) -> { load(block, url, scene), to(ms, animate), at(ms) -> canvas, ready, on(), hide(b) }
(function () {
  "use strict";
  const W = 992, H = 1152, CX = W / 2, CY = 496, R = 432, D2R = Math.PI / 180, TILT = 12 * D2R;
  const K = { ink: "#f3e7cf", mut: "#a5b8bf", coral: "#fa765a", teal: "#5cd0bc", card: "#061925" };
  const AR = (s) => String(s).replace(/\d/g, (c) => "٠١٢٣٤٥٦٧٨٩"[c]);
  const ease = (x) => { x = Math.min(1, Math.max(0, x)); return x * x * (3 - 2 * x); };
  const FAM = '"IBM Plex Sans Arabic", sans-serif';

  // ---------- one WebGL canvas for every globe of the page ----------
  const VS = `#version 300 es
in vec2 p; out vec2 q; void main(){ q = p; gl_Position = vec4(p, 0., 1.); }`;
  const FS = `#version 300 es
precision highp float; in vec2 q; out vec4 o;
uniform sampler2D ground, a, b, lut; uniform float f, cam, tilt, px, tw;
const float PI = 3.14159265;
void main(){
  float r2 = dot(q, q), r = sqrt(r2); if (r > 1. + 1.5 / px) discard;
  vec2 s = r > 1. ? q / r : q; float z = sqrt(max(0., 1. - dot(s, s)));
  float lat = asin(clamp(s.y * cos(tilt) + z * sin(tilt), -1., 1.));
  float lon = atan(s.x, z * cos(tilt) - s.y * sin(tilt)) + cam;
  vec2 uv = vec2(lon / (2. * PI), .5 - lat / PI);
  float lod = max(0., log2(tw / (2. * PI) / px / max(z, .12)));
  vec3 g = textureLod(ground, uv, lod).rgb;
  vec2 n = vec2(textureSize(a, 0)), d = vec2(uv.x + .5 / n.x, (uv.y * (n.y - 1.) + .5) / n.y);
  float v = mix(texture(a, d).r, texture(b, d).r, f);
  vec4 c = texture(lut, vec2((v * 255. + .5) / 256., .5));
  g = mix(g, c.rgb, c.a) * (.80 + .20 * pow(z, .45));
  o = vec4(g, 1.) * clamp((1. - r) * px + .5, 0., 1.);
}`;
  let G = null;
  function gl() {
    if (G !== null) return G;
    G = false;
    try {
      const cv = document.createElement("canvas"), g = cv.getContext("webgl2", { premultipliedAlpha: true, antialias: false, preserveDrawingBuffer: true });
      if (!g) return G;
      const sh = (t, s) => { const x = g.createShader(t); g.shaderSource(x, s); g.compileShader(x); if (!g.getShaderParameter(x, g.COMPILE_STATUS)) throw new Error(g.getShaderInfoLog(x)); return x; };
      const pr = g.createProgram(); g.attachShader(pr, sh(g.VERTEX_SHADER, VS)); g.attachShader(pr, sh(g.FRAGMENT_SHADER, FS)); g.linkProgram(pr);
      if (!g.getProgramParameter(pr, g.LINK_STATUS)) throw new Error(g.getProgramInfoLog(pr));
      g.useProgram(pr);
      g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), g.STATIC_DRAW);
      const l = g.getAttribLocation(pr, "p"); g.enableVertexAttribArray(l); g.vertexAttribPointer(l, 2, g.FLOAT, false, 0, 0);
      const U = {}; for (const k of ["ground", "a", "b", "lut", "f", "cam", "tilt", "px", "tw"]) U[k] = g.getUniformLocation(pr, k);
      ["ground", "a", "b", "lut"].forEach((k, i) => g.uniform1i(U[k], i));
      g.pixelStorei(g.UNPACK_ALIGNMENT, 1);
      // a phone takes the context back now and then: the next drawing builds a new one
      cv.addEventListener("webglcontextlost", () => { G = null; });
      G = { cv, g, U, ground: null };
    } catch (e) { console.warn("[globe]", e); G = false; }
    return G;
  }
  function tex(g, wrap, min) {
    const t = g.createTexture(); g.bindTexture(g.TEXTURE_2D, t);
    g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_S, wrap); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE);
    g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, min || g.LINEAR); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MAG_FILTER, g.LINEAR);
    return t;
  }
  const picture = (u, cors) => new Promise((ok, no) => { const i = new Image(); if (cors) i.crossOrigin = "anonymous"; i.onload = () => ok(i); i.onerror = () => no(new Error("picture " + u)); i.src = u; });
  let groundP = null, logo = null;
  const ground = () => groundP || (groundP = Promise.all([picture("globe-base.webp?v=1"), picture("logo.png?v=1").then((i) => { logo = i; }).catch(() => {}),
    ...[400, 600, 700].map((w) => document.fonts.load(`${w} 30px "IBM Plex Sans Arabic"`, "عبر ١٦٠").catch(() => {}))]).then((r) => r[0]).catch((e) => { groundP = null; throw e; }));

  // colours: [[value, "#rrggbb", alpha], ...] -> 256 steps over lo .. hi
  function lutOf(stops, lo, hi) {
    const o = new Uint8Array(1024), P = stops.map(([v, c, a]) => [v, parseInt(c.slice(1, 3), 16), parseInt(c.slice(3, 5), 16), parseInt(c.slice(5, 7), 16), a * 255]);
    for (let i = 0; i < 256; i++) {
      const v = lo + (hi - lo) * i / 255; let k = 0;
      while (k < P.length - 2 && v > P[k + 1][0]) k++;
      const f = Math.min(1, Math.max(0, (v - P[k][0]) / (P[k + 1][0] - P[k][0])));
      for (let q = 0; q < 4; q++) o[i * 4 + q] = Math.round(P[k][q + 1] + (P[k + 1][q + 1] - P[k][q + 1]) * f);
    }
    return o;
  }

  function make(host, spec) {
    host.innerHTML = `<canvas class="gl-cv" width="${W}" height="${H}" role="img" aria-label="${spec.label}"></canvas><button type="button" class="gl-back" hidden>${spec.back}</button><p class="gl-wait">جارٍ تجهيز الكرة…</p>`;
    const cv = host.querySelector("canvas"), C = cv.getContext("2d"), back = host.querySelector(".gl-back"), waitEl = host.querySelector(".gl-wait");
    const S = { T: [], data: null, w: 0, h: 0, t: null, goal: null, from: 0, t0: 0, dur: 0, turn: 0, free: null, raf: 0, scene: null, gen: 0, key: "", spin: 0 };
    const me = { cv, ready: Promise.resolve(false), ok: false };

    // ---------- the field ----------
    async function read(b, url) {
      const im = await picture(url, true), c = document.createElement("canvas");
      c.width = im.naturalWidth; c.height = im.naturalHeight;
      const x = c.getContext("2d", { willReadFrequently: true }); x.drawImage(im, 0, 0);
      const out = [];
      for (let n = 0; n < b.t.length; n++) {
        const d = x.getImageData((n % b.cols) * b.w, Math.floor(n / b.cols) * b.h, b.w, b.h).data, o = new Uint8Array(b.w * b.h);
        for (let i = 0; i < o.length; i++) o[i] = d[i * 4];
        out.push(o);
      }
      c.width = c.height = 1;
      return out;
    }
    me.load = (b, url, scene) => {
      S.scene = scene;
      if (S.key === url) { kick(); return me.ready; }
      S.key = url; const gen = ++S.gen; me.ok = false; waitEl.hidden = false; waitEl.textContent = "جارٍ تجهيز الكرة…";
      me.ready = Promise.all([read(b, url), ground()]).then(([data, gr]) => {
        if (gen !== S.gen) return false;
        S.data = data; S.w = b.w; S.h = b.h; S.lo = b.lo; S.hi = b.hi; S.T = b.t.map((t) => Date.parse(t + ":00:00Z")); S.gr = gr; S.gpu = null;
        S.lut = lutOf(spec.stops, b.lo, b.hi);
        me.ok = true; waitEl.hidden = true;
        if (S.goal != null) S.t = S.goal;
        // it turns into place the first time it is seen
        if (!S.seen && !matchMedia("(prefers-reduced-motion: reduce)").matches) { S.seen = true; S.spin = performance.now(); }
        kick(); return true;
      }).catch((e) => { console.warn("[globe]", e); if (gen === S.gen) { S.key = ""; waitEl.textContent = "تعذّر تحميل الكرة، حدّث الصفحة."; } return false; });
      return me.ready;
    };

    // ---------- time and camera ----------
    const camAt = (t) => S.scene.cam(t);
    const lonNow = (t) => S.free != null ? S.free : camAt(t);
    me.to = (t, slow) => {
      S.goal = t;
      if (!me.ok || S.t == null) { S.t = t; kick(); return; }
      // the time buttons and ▶ step about once every 0.9 s: the globe moves all that time, so it never stops between days
      S.from = S.t; S.t0 = performance.now(); S.dur = slow ? Math.min(1, Math.abs(t - S.t) / 864e5) * 950 : 0;
      if (slow && Math.abs(t - S.t) > 4 * 864e5) S.dur = 700;
      if (!S.dur) S.t = t;
      kick();
    };
    me.hide = (b) => { host.hidden = b; if (!b) kick(); };
    me.on = () => !host.hidden && me.ok;
    const seen = () => { if (host.hidden || !host.offsetParent) return false; const r = cv.getBoundingClientRect(); return r.bottom > 0 && r.top < innerHeight; };
    function frame(now) {
      S.raf = 0;
      if (!me.ok || host.hidden) return;
      let more = false;
      if (S.dur) { const k = Math.min(1, (now - S.t0) / S.dur); S.t = S.from + (S.goal - S.from) * k; if (k < 1) more = true; else S.dur = 0; }
      let turn = 0;
      if (S.spin) { const k = (now - S.spin) / 2200; if (k >= 1) S.spin = 0; else { turn = -130 * Math.pow(1 - k, 3); more = true; } }
      if (S.home) { const k = Math.min(1, (now - S.home.t) / 700), c = camAt(S.t); S.free = S.home.a + near(c - S.home.a) * ease(k); if (k >= 1) { S.free = null; S.home = null; } else more = true; }
      if (seen()) draw(S.t, lonNow(S.t) + turn);
      if (more) kick();
    }
    const near = (d) => ((d + 540) % 360 + 360) % 360 - 180;
    function kick() { if (!S.raf) S.raf = requestAnimationFrame(frame); }
    addEventListener("scroll", () => { if (me.ok && !host.hidden) kick(); }, { passive: true, capture: true });
    addEventListener("resize", kick);

    // ---------- drawing ----------
    function sphere(t, lon) {
      const X = gl(); if (!X) return null;
      const { g, U } = X;
      if (S.gpu !== X) {
        S.gpu = X; S.tx = [tex(g, g.REPEAT), tex(g, g.REPEAT)]; S.on = [-1, -1];
        S.lt = tex(g, g.CLAMP_TO_EDGE); g.texImage2D(g.TEXTURE_2D, 0, g.RGBA8, 256, 1, 0, g.RGBA, g.UNSIGNED_BYTE, S.lut);
        if (!X.ground) {
          const max = g.getParameter(g.MAX_TEXTURE_SIZE); let im = S.gr;
          if (im.naturalWidth > max) { const c = document.createElement("canvas"); c.width = 2048; c.height = 1024; c.getContext("2d").drawImage(im, 0, 0, 2048, 1024); im = c; }
          X.tw = im.naturalWidth || im.width;
          X.ground = tex(g, g.REPEAT, g.LINEAR_MIPMAP_LINEAR); g.texImage2D(g.TEXTURE_2D, 0, g.RGBA8, g.RGBA, g.UNSIGNED_BYTE, im); g.generateMipmap(g.TEXTURE_2D);
        }
      }
      let k = 0; while (k < S.T.length - 2 && t > S.T[k + 1]) k++;
      const f = Math.min(1, Math.max(0, (t - S.T[k]) / (S.T[k + 1] - S.T[k])));
      // panel n lives in texture n % 2, so moving on one step sends one panel
      for (const n of [k, k + 1]) if (S.on[n % 2] !== n) {
        g.bindTexture(g.TEXTURE_2D, S.tx[n % 2]); g.texImage2D(g.TEXTURE_2D, 0, g.R8, S.w, S.h, 0, g.RED, g.UNSIGNED_BYTE, S.data[n]); S.on[n % 2] = n;
      }
      const px = 2 * R + 4;
      if (X.cv.width !== px) { X.cv.width = X.cv.height = px; }
      g.viewport(2, 2, 2 * R, 2 * R); g.clearColor(0, 0, 0, 0); g.clear(g.COLOR_BUFFER_BIT);
      [X.ground, S.tx[k % 2], S.tx[(k + 1) % 2], S.lt].forEach((x, i) => { g.activeTexture(g.TEXTURE0 + i); g.bindTexture(g.TEXTURE_2D, x); });
      g.activeTexture(g.TEXTURE0);
      g.uniform1f(U.f, f); g.uniform1f(U.cam, lon * D2R); g.uniform1f(U.tilt, TILT); g.uniform1f(U.px, R); g.uniform1f(U.tw, X.tw);
      g.drawArrays(g.TRIANGLES, 0, 3);
      return X.cv;
    }
    function text(s, x, y, z, col, w, al, a) {
      if (a <= 0) return; C.globalAlpha = a == null ? 1 : a; C.font = `${w} ${z}px ${FAM}`; C.textAlign = al; C.fillStyle = col; C.fillText(s, x, y); C.globalAlpha = 1;
    }
    function halo(s, x, y, z, col, w, al, a) {
      if (a <= 0) return; C.globalAlpha = a; C.font = `${w} ${z}px ${FAM}`; C.textAlign = al; C.lineJoin = "round"; C.strokeStyle = "rgba(5,19,29,.82)"; C.lineWidth = z * .24;
      C.strokeText(s, x, y); C.fillStyle = col; C.fillText(s, x, y); C.globalAlpha = 1;
    }
    let bg = null;
    function backdrop() {
      if (bg) return bg;
      bg = document.createElement("canvas"); bg.width = W; bg.height = H;
      const b = bg.getContext("2d"), g = b.createLinearGradient(0, 0, 0, H);
      [[0, "#05131d"], [.4, "#08222c"], [.75, "#0f323f"], [1, "#143b4a"]].forEach(([p, c]) => g.addColorStop(p, c)); b.fillStyle = g; b.fillRect(0, 0, W, H);
      let q = 7; const rnd = () => (q = (q * 16807) % 2147483647) / 2147483647;
      for (let i = 0; i < 90; i++) { b.globalAlpha = .15 + .45 * rnd(); b.fillStyle = K.ink; b.beginPath(); b.arc(rnd() * W, rnd() * H * .85, .8 + rnd() * 1.3, 0, 7); b.fill(); }
      b.globalAlpha = 1;
      const h = b.createRadialGradient(CX, CY, R - 8, CX, CY, R + 52); h.addColorStop(0, "rgba(125,190,200,.42)"); h.addColorStop(1, "rgba(125,190,200,0)"); b.fillStyle = h; b.fillRect(0, 0, W, H);
      return bg;
    }
    function draw(t, lon) {
      const ball = sphere(t, lon); if (!ball) return;
      C.direction = "rtl"; C.textBaseline = "alphabetic"; C.globalAlpha = 1;
      C.drawImage(backdrop(), 0, 0); C.drawImage(ball, CX - R - 2, CY - R - 2);
      const pj = (la, lo) => { const p = la * D2R, l = (lo - lon) * D2R, cp = Math.cos(p); return [CX + R * cp * Math.sin(l), CY - R * (Math.cos(TILT) * Math.sin(p) - Math.sin(TILT) * cp * Math.cos(l)), Math.sin(TILT) * Math.sin(p) + Math.cos(TILT) * cp * Math.cos(l)]; };
      const line = (f, n, col, lw, dash, a) => {
        C.beginPath(); let on = false;
        for (let k = 0; k <= n; k++) { const [x, y, z] = pj(...f(k / n)); if (z > .02) { on ? C.lineTo(x, y) : C.moveTo(x, y); on = true; } else on = false; }
        C.strokeStyle = col; C.lineWidth = lw; C.setLineDash(dash); C.globalAlpha = a; C.stroke(); C.setLineDash([]); C.globalAlpha = 1;
      };
      line((q) => [0, q * 360], 240, "#13293d", 1.6, [], .3);
      const lab = (s, la, lo, z, col, w, al = "center", dx = 0, dy = 0, from = .3) => { const o = pj(la, lo); halo(s, Math.max(120, Math.min(W - 120, o[0] + dx)), o[1] + dy, z, col, w, al, ease((o[2] - from) / .2)); };
      const dot = (la, lo, r, col) => { const o = pj(la, lo); if (o[2] < .1) return; C.globalAlpha = ease((o[2] - .1) / .15); C.fillStyle = col; C.beginPath(); C.arc(o[0], o[1], r, 0, 7); C.fill(); C.lineWidth = 2.5; C.strokeStyle = "#0b2029"; C.stroke(); C.globalAlpha = 1; };
      const info = S.scene.draw({ C, K, t, pj, line, lab, dot, halo, text, ease, AR }) || {};
      // the mark and the model over the globe's corners
      if (logo) { C.save(); C.beginPath(); C.arc(W - 62, 62, 34, 0, 7); C.clip(); C.drawImage(logo, W - 96, 28, 68, 68); C.restore(); }
      text("فهد العيسي", W - 108, 73, 31, K.ink, 600, "right");
      C.font = `600 27px ${FAM}`; const pw = C.measureText(S.scene.model).width + 40;
      C.beginPath(); C.roundRect(28, 36, pw, 50, 25); C.fillStyle = "rgba(5,19,29,.55)"; C.fill(); C.strokeStyle = K.teal; C.lineWidth = 2; C.stroke();
      text(S.scene.model, 28 + pw / 2, 70, 27, K.teal, 600, "center");
      // the day and the reading
      C.fillStyle = K.card; C.beginPath(); C.roundRect(28, 958, W - 56, 82, 18); C.fill();
      text(info.day || "", W - 56, 1012, 37, K.ink, 700, "right");
      if (info.val) { text(info.val, 56, 1012, 37, info.col || K.coral, 700, "left"); const w = C.measureText(info.val).width; text(info.name, 56 + w + 16, 1010, 29, K.mut, 400, "left"); }
      // the key, small to large from left to right as on the page's maps
      const x0 = 56, x1 = W - 56, k = spec.key, g = C.createLinearGradient(x0, 0, x1, 0), X = (v) => x0 + (v - k.lo) / (k.hi - k.lo) * (x1 - x0);
      spec.stops.forEach(([v, c]) => { if (v >= k.lo && v <= k.hi) g.addColorStop((v - k.lo) / (k.hi - k.lo), c); });
      C.fillStyle = g; C.beginPath(); C.roundRect(x0, 1062, x1 - x0, 18, 9); C.fill();
      k.marks.forEach(([v, s, al]) => text(s, X(v), 1118, 29, K.mut, 400, al || "center"));
    }
    // a moment on demand, for the video and the composite picture
    me.at = async (t) => { await me.ready; if (!me.ok) return null; draw(t, lonNow(t)); return cv; };
    me.back = () => { if (S.t != null) { S.goal = S.t; kick(); } };
    // the field's value at a place at the shown moment
    me.value = (la, lo) => {
      if (!me.ok) return null;
      let k = 0; while (k < S.T.length - 2 && S.t > S.T[k + 1]) k++;
      const f = Math.min(1, Math.max(0, (S.t - S.T[k]) / (S.T[k + 1] - S.T[k])));
      const j = Math.round((90 - la) / 180 * (S.h - 1)), i = Math.round((((lo % 360) + 360) % 360) / 360 * S.w) % S.w, n = j * S.w + i;
      return S.lo + (S.hi - S.lo) * (S.data[k][n] * (1 - f) + S.data[k + 1][n] * f) / 255;
    };
    me.goal = () => S.goal; me.now = () => S.t;

    // ---------- the finger ----------
    let d = null;
    cv.addEventListener("pointerdown", (e) => { if (!me.ok || (e.pointerType === "mouse" && e.button)) return; d = { x: e.clientX, y: e.clientY, l: lonNow(S.t), m: false, id: e.pointerId }; S.spin = 0; });
    cv.addEventListener("pointermove", (e) => {
      if (!d || e.pointerId !== d.id) return;
      const dx = e.clientX - d.x;
      if (!d.m && Math.abs(dx) < 6) return;
      if (!d.m) { d.m = true; S.home = null; try { cv.setPointerCapture(d.id); } catch (_) {} back.hidden = false; }
      S.free = d.l - dx / (cv.clientWidth * R / W) / D2R; kick();
    });
    const up = (e) => {
      const q = d; d = null;
      if (!q || q.m || e.type !== "pointerup" || Math.hypot(e.clientX - q.x, e.clientY - q.y) > 8 || !spec.tap) return;
      const r = cv.getBoundingClientRect(), x = ((e.clientX - r.left) / r.width * W - CX) / R, y = -((e.clientY - r.top) / r.height * H - CY) / R, z2 = 1 - x * x - y * y;
      if (z2 <= 0) return;
      const z = Math.sqrt(z2), la = Math.asin(y * Math.cos(TILT) + z * Math.sin(TILT)) / D2R, lo = lonNow(S.t) + Math.atan2(x, z * Math.cos(TILT) - y * Math.sin(TILT)) / D2R;
      spec.tap(la, near(lo));
    };
    cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", up);
    back.onclick = () => { back.hidden = true; if (S.free == null) return; S.home = { a: S.free, t: performance.now() }; kick(); };
    return me;
  }

  window.SWRF_GLOBE = { get ok() { return !!gl(); }, make, W, H, ease };
})();
