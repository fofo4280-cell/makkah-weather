// «الصورة الجامعة» on the daily report tab (Fahad, 17 Dec 2026: «ابي خدمة اضفها في صفحة التقرير بحيث اني اختار اي خريطة
// من خرائط الموقع وتجمعها لي في صورة جامعة وتتحرك معا 15 يوم وشعاري واسمي يكون اعلاها مع توضيح البيانات الأساسية»).
// The person ticks any maps of the page (every card with a time slider, each layer button its own map); the page then
// reads, for each chosen map, the address of its picture at every step of its slider (the card's own code builds the
// address as on screen; nothing is fetched while reading), lines the maps up on one clock (one frame a day at 3 PM
// Makkah, or every 3 hours) for 15 days, and draws them on one canvas in our identity: navy strip on top with the logo
// and the name, a day bar, then the maps in a grid, each under a caption (number, English title, layer, model, hour).
// The picture plays on the page, and can be saved as a picture or as an MP4 (the encoder of mapvideo.js).
(function () {
  "use strict";
  const P = document.getElementById("p-mjo");
  if (!P) return;
  const AR = (n) => String(n).replace(/\d/g, (d) => "٠١٢٣٤٥٦٧٨٩"[d]);
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const KEY = "cmpPick";
  const DAYS = 15;
  // our identity (mapid.py): navy strip, cream paper, coral and teal
  const C = { navy: "#14273d", paper: "#f4f1ea", card: "#fbfaf6", ink: "#14273d", muted: "#6b7684", coral: "#e4664f",
    teal: "#2b8c86", tealL: "#bfe0dc", line: "#e2ddd2" };

  const css = document.createElement("style");
  css.textContent = `
#cmpCard .cmp-pick { display: flex; flex-wrap: wrap; gap: 6px; margin: 8px 0 10px; }
#cmpCard .cmp-grp { flex: 1 1 100%; color: var(--muted); font-size: .78rem; margin-top: 4px; }
#cmpCard .cmp-chip { border: 1px solid var(--line); background: transparent; color: var(--ink); border-radius: 999px; font: inherit; font-size: .8rem; padding: 5px 11px; }
#cmpCard .cmp-chip.on { background: #e4664f; border-color: transparent; color: #fff; }
#cmpCard .cmp-row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin: 8px 0; }
#cmpCard .cmp-go, #cmpCard .cmp-act { border: 0; border-radius: 10px; background: #2b8c86; color: #fff; font: inherit; font-size: .88rem; padding: 8px 16px; text-decoration: none; display: inline-block; }
#cmpCard .cmp-act.alt { background: transparent; border: 1px solid var(--line); color: var(--ink); }
#cmpCard .cmp-go:disabled, #cmpCard .cmp-act:disabled { opacity: .5; }
#cmpCard .cmp-msg { color: var(--muted); font-size: .82rem; margin: 6px 0 0; }
#cmpCard canvas.cmp-cv { width: 100%; height: auto; display: block; border-radius: 12px; background: #f4f1ea; }
#cmpCard .cmp-time { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-top: 8px; direction: ltr; }
#cmpCard .cmp-time input { flex: 1; accent-color: #e4664f; }
#cmpCard .cmp-time .icon-btn { flex: none; }
#cmpCard .cmp-time input { min-width: 0; }
#cmpCard .cmp-lab { direction: rtl; font-size: .85rem; color: var(--ink); flex: 1 1 100%; order: -1; text-align: right; }
#cmpCard .cmp-vid video { width: 100%; border-radius: 10px; margin-top: 8px; background: #000; display: block; }
#cmpCard .cmp-shot img { width: 100%; border-radius: 10px; margin-top: 8px; display: block; }`;
  document.head.appendChild(css);

  // ---------- the maps on offer ----------
  const figRoot = (card) => card.querySelector(".ksa-map, .figwrap, #beltPanels");
  const range = (card) => [...card.querySelectorAll("input[type=range]")].find((r) => r._tOf);
  const SEC = { src: "المصدر المداري", river: "الأنهار الجوية والرطوبة", resp: "استجابة الغلاف الجوي", report: "تفاصيل المملكة" };
  const SKIP_L = new Set(["line", "sea"]);   // the collision timeline and the old Red Sea view are not maps of the day
  function sources() {
    const out = [];
    P.querySelectorAll(".card[data-sec]").forEach((card) => {
      const sec = card.dataset.sec;
      if (!SEC[sec] || card.hidden || !card.id || card.id === "cmpCard") return;
      const root = figRoot(card), r = range(card), h3 = card.querySelector("h3");
      if (!root || !r || !h3 || !root.querySelector("img")) return;
      const segBtns = [...card.querySelectorAll(".seg button[data-l]")].filter((b) => !b.hidden && !SKIP_L.has(b.dataset.l));
      const title = h3.textContent.trim();
      if (segBtns.length) segBtns.forEach((b) => out.push({ id: `${card.id}:${b.dataset.l}`, card, btn: b, sec, title, layer: b.textContent.trim() }));
      else out.push({ id: card.id, card, btn: null, sec, title, layer: "" });
    });
    return out;
  }

  // ---------- reading the picture addresses of one map ----------
  // the slider is stepped with the picture setter switched off: the card's own code sets the addresses (recorded here),
  // nothing is fetched, then everything is put back as it was
  const MODEL = { ocCard: "GFS", poolCard: "GFS", twCard: "GFS", tcCard: "GFS" };   // cards whose explanation names no model
  const slotOf = (el) => el.closest(".tw-stage, .wv-stage") || el;
  async function readFrames(s) {
    const { card } = s;
    const segOn = s.btn ? s.btn.parentElement.querySelector("button.on") : null;
    if (s.btn && !s.btn.classList.contains("on")) { s.btn.click(); await wait(80); }
    const r = range(card), root = figRoot(card);
    const v0 = +r.value, frames = [];
    const T = window.SWRF_TBUS || {};
    const D = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, "src");
    let rec = null;
    const slots = [];
    T.busy = true;
    try {
      Object.defineProperty(HTMLImageElement.prototype, "src", { configurable: true, enumerable: D.enumerable, get: D.get,
        set(v) { if (rec && root.contains(this)) { const k = slotOf(this); let j = slots.indexOf(k); if (j < 0) { j = slots.length; slots.push(k); } rec[j] = String(v); } } });
      // what is on screen now is the starting point of every slot (a slot the card leaves alone keeps its picture)
      const base = [];
      root.querySelectorAll("img").forEach((im) => {
        if (!(im.currentSrc || D.get.call(im))) return;
        if (getComputedStyle(im).display === "none") return;
        const k = slotOf(im); if (k !== im && !im.classList.contains("on")) return;
        let j = slots.indexOf(k); if (j < 0) { j = slots.length; slots.push(k); }
        base[j] = im.currentSrc || D.get.call(im);
      });
      let last = base.slice();
      for (let i = +r.min; i <= +r.max; i++) {
        rec = [];
        r.value = i; r.dispatchEvent(new Event("input"));
        const t = r._tOf(i);
        const now = last.slice(); rec.forEach((u, j) => { if (u) now[j] = u; });
        rec = null; last = now;
        if (t) frames.push({ t, u: now.filter(Boolean) });
      }
    } finally {
      rec = null;
      Object.defineProperty(HTMLImageElement.prototype, "src", D);
      r.value = v0; r.dispatchEvent(new Event("input"));
      T.busy = false;
    }
    // the model, from the card's own explanation as it stands for this layer
    const hint = [...card.querySelectorAll(".hint")].map((h) => h.textContent).join(" ");
    const ec = /الأوروبي/.test(hint), gfs = /الأمريكي|جي إف إس/.test(hint);
    if (segOn && segOn !== s.btn) { segOn.click(); await wait(30); }
    s.model = ec && gfs ? "GFS + ECMWF" : ec ? "ECMWF" : gfs ? "GFS" : MODEL[card.id] || "";
    s.frames = frames;
    return frames;
  }

  // ---------- one clock for all ----------
  const pad = (n) => String(n).padStart(2, "0");
  function makkahNow() { const d = new Date(Date.now() + 3 * 3600e3); return d.toISOString().slice(0, 10); }
  const tms = (t) => Date.parse(t + ":00:00Z");
  function timeline(srcs, step) {
    const d0 = makkahNow(), t0 = tms(d0 + "T00");
    const all = srcs.flatMap((s) => s.frames.map((f) => f.t)).filter((t) => t >= d0 + "T00");
    if (!all.length) return [];
    const end = Math.min(t0 + DAYS * 86400e3 - 3600e3, Math.max(...all.map(tms)));
    const out = [];
    if (step === "d") for (let k = 0; k < DAYS; k++) { const t = t0 + k * 86400e3 + 15 * 3600e3; if (t - 15 * 3600e3 <= end) out.push(t); }
    else for (let t = t0; t <= end; t += 3 * 3600e3) out.push(t);
    return out.map((t) => new Date(t).toISOString().slice(0, 13));
  }
  // the frame of a map for a moment: the same day first and the nearest hour in it
  function pick(s, t) {
    const day = t.slice(0, 10), tm = tms(t);
    let best = null, bd = Infinity;
    for (const f of s.frames) { if (f.t.slice(0, 10) !== day) continue; const d = Math.abs(tms(f.t) - tm); if (d < bd) { bd = d; best = f; } }
    return best;
  }

  // ---------- English words for the picture (the site's pictures carry data in English) ----------
  const EN = {
    "الصورة الجامعة للتذبذب": "Combined oscillation picture",
    "الحوض الدافئ والتذبذب: الحدث الدافئ والبارد حول الكرة": "Warm pool and oscillation: warm/cold event",
    "الحدث": "Event", "القلب": "Core", "تغير ٢٤ ساعة": "24 h change", "تغير الأسبوع": "7-day change", "طاقة الحمل": "Convective energy",
    "موجات كلفن وعائلة روسبي عند ٢٠٠ هكتوباسكال": "Kelvin and Rossby waves 200 hPa",
    "النهر الجوي من بحر العرب": "Atmospheric river",
    "العواصف الرعدية على مسار النهر": "Thunderstorms on the river path",
    "تدفق البحر الأحمر نحو السواحل": "Red Sea flow to the coasts",
    "توغّل طاقة الحمل من البحر الأحمر": "Red Sea convective energy inland",
    "خرائط الرطوبة فوق المملكة": "Humidity", "رطوبة ٧٠٠": "RH 700 hPa", "رطوبة ٥٠٠": "RH 500 hPa",
    "موجات روسبي في الطبقة الوسطى": "Mid-level Rossby waves 500 hPa",
    "التيار النفاث ومناطق الرفع": "Jet stream and upper lift",
    "الحرارة فوق المملكة": "Temperature", "الحرارة السطحية": "2 m temperature", "حرارة ٥٠٠": "500 hPa temperature",
    "الرياح": "Winds", "٧٠٠ هكتوباسكال": "700 hPa", "٥٠٠ هكتوباسكال": "500 hPa",
    "تصادم الرياح السطحية": "Surface wind collision", "تصادم الرياح": "",
    "رطوبة الجزيرة العربية": "Precipitable water over Arabia",
    "الحدث الدافئ والبارد قرب الأرض": "Low-level warm/cold event",
    "طاقة الحمل في الحدث": "Convective energy in the event",
    "مكوّن التذبذب المعزول": "Filtered oscillation component",
    "الحمل الحراري المداري ومركز التذبذب": "Tropical convection",
  };
  const vEN = (window.SWRF_VIDEO && window.SWRF_VIDEO.en) || (() => "");
  const en = (t) => { t = (t || "").trim(); if (!t) return ""; if (t in EN) return EN[t]; const v = vEN(t); return v || (/[\u0600-\u06ff]/.test(t) ? "" : t); };
  const capOf = (s) => { const a = en(s.title), b = en(s.layer); return [a || "Map", b].filter(Boolean).join(" · "); };
  const WD = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"], MO = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const hr = (h) => (h === 0 ? "12 AM" : h < 12 ? `${h} AM` : h === 12 ? "12 PM" : `${h - 12} PM`);
  const dEN = (t) => { const d = new Date(tms(t)); return `${WD[d.getUTCDay()]} ${d.getUTCDate()} ${MO[d.getUTCMonth()]} ${d.getUTCFullYear()}`; };

  // ---------- pictures ----------
  const bm = new Map();
  function bitmap(u) {
    if (!bm.has(u)) bm.set(u, fetch(u, { mode: "cors" }).then((r) => { if (!r.ok) throw new Error(r.status); return r.blob(); })
      .then((b) => createImageBitmap(b)).catch(() => null));
    return bm.get(u);
  }
  let logo = null;
  fetch("logo.png").then((r) => r.blob()).then((b) => createImageBitmap(b)).then((b) => { logo = b; }).catch(() => {});

  // ---------- drawing ----------
  const W = 1600;
  function layout(job) {
    const n = job.srcs.length, cols = n === 1 ? 1 : n <= 4 ? 2 : 3, rows = Math.ceil(n / cols);
    const gap = 22, capH = 46, headH = 132, barH = 58, footH = 64;
    const cw = (W - gap * (cols + 1)) / cols;
    // each row as tall as its tallest map, so a wide map beside a tall one leaves no big empty band elsewhere
    const rowH = [], rowY = [];
    let y = headH + barH + gap;
    for (let r = 0; r < rows; r++) {
      const asp = Math.max(...job.srcs.slice(r * cols, r * cols + cols).map((s) => s.asp || 0.75));
      rowY.push(y); rowH.push(capH + cw * asp + 8); y += rowH[r] + gap;
    }
    const H = Math.round(y + footH);
    return { n, cols, rows, gap, capH, headH, barH, footH, cw, rowH, rowY, H };
  }
  const fam = () => getComputedStyle(document.body).fontFamily || "sans-serif";
  function rr(ctx, x, y, w, h, r) { ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r); ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath(); }
  function fitText(ctx, txt, max, px, weight) { let s = px; ctx.font = `${weight} ${s}px ${fam()}`; while (s > 10 && ctx.measureText(txt).width > max) { s--; ctx.font = `${weight} ${s}px ${fam()}`; } }

  async function draw(job, i, cv) {
    const L = job.L, t = job.times[i];
    cv.width = W; cv.height = L.H;
    const ctx = cv.getContext("2d");
    ctx.direction = "ltr"; ctx.textBaseline = "middle"; ctx.textAlign = "left";
    ctx.fillStyle = C.paper; ctx.fillRect(0, 0, W, L.H);
    // the strip: title and moment on the left, logo and name on the right
    ctx.fillStyle = C.navy; ctx.fillRect(0, 0, W, L.headH);
    const lg = 76, xr = W - 40, cy = L.headH / 2;
    if (logo) { ctx.save(); ctx.beginPath(); ctx.arc(xr - lg / 2, cy, lg / 2, 0, Math.PI * 2); ctx.clip(); ctx.drawImage(logo, xr - lg, cy - lg / 2, lg, lg); ctx.restore(); }
    ctx.font = `600 30px ${fam()}`; ctx.fillStyle = "#ffffff";
    const name = "Fahad AlEissa", nw = ctx.measureText(name).width;
    const nx = xr - (logo ? lg + 18 : 0) - nw;
    ctx.fillText(name, nx, cy - 12);
    ctx.font = `400 17px ${fam()}`; ctx.fillStyle = "rgba(255,255,255,.62)";
    const sub2 = "Composite forecast maps", sw = ctx.measureText(sub2).width;
    ctx.fillText(sub2, nx + nw - sw, cy + 22);
    const room = nx - 44 - 40;
    fitText(ctx, "COMPOSITE MAPS  ·  " + L.n + (L.n === 1 ? " MAP" : " MAPS"), room, 34, 700); ctx.fillStyle = "#ffffff"; ctx.fillText("COMPOSITE MAPS  ·  " + L.n + (L.n === 1 ? " MAP" : " MAPS"), 44, cy - 18);
    const when = `${dEN(t)}  ·  ${job.step === "d" ? "3 PM" : hr(+t.slice(11, 13))} Makkah time  ·  Day ${job.dayIdx[i] + 1} of ${job.nDays}`;
    fitText(ctx, when, room, 22, 500); ctx.fillStyle = "#ffb4a6"; ctx.fillText(when, 44, cy + 24);
    // the day bar
    const by = L.headH + 14, bh = L.barH - 26, nd = job.nDays, bw = (W - 88 - (nd - 1) * 6) / nd;
    for (let k = 0; k < nd; k++) {
      const x = 44 + k * (bw + 6), cur = k === job.dayIdx[i];
      ctx.fillStyle = cur ? C.coral : k < job.dayIdx[i] ? C.tealL : "#e6e0d4";
      rr(ctx, x, by, bw, bh, 7); ctx.fill();
      const d = new Date(tms(job.days[k] + "T12"));
      ctx.font = `${cur ? 700 : 500} 15px ${fam()}`; ctx.fillStyle = cur ? "#fff" : C.muted; ctx.textAlign = "center";
      ctx.fillText(k === 0 ? `${d.getUTCDate()} ${MO[d.getUTCMonth()]}` : String(d.getUTCDate()), x + bw / 2, by + bh / 2 + 1);
      ctx.textAlign = "left";
    }
    // the maps
    for (let j = 0; j < L.n; j++) {
      const s = job.srcs[j], c = j % L.cols, r = Math.floor(j / L.cols);
      // the last row centred
      const inRow = r === L.rows - 1 ? L.n - r * L.cols : L.cols;
      const off = (L.cols - inRow) * (L.cw + L.gap) / 2;
      const x = L.gap + off + c * (L.cw + L.gap), y = L.rowY[r], chh = L.rowH[r];
      ctx.fillStyle = C.card; rr(ctx, x, y, L.cw, chh, 14); ctx.fill();
      ctx.strokeStyle = C.line; ctx.lineWidth = 1.5; ctx.stroke();
      // caption: number, title, then model and hour on the right
      ctx.fillStyle = C.coral; ctx.beginPath(); ctx.arc(x + 26, y + L.capH / 2, 14, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#fff"; ctx.font = `700 16px ${fam()}`; ctx.textAlign = "center"; ctx.fillText(String(j + 1), x + 26, y + L.capH / 2 + 1); ctx.textAlign = "left";
      const f = pick(s, t);
      const right = [s.model, f ? hr(+f.t.slice(11, 13)) : ""].filter(Boolean).join(" · ");
      ctx.font = `600 16px ${fam()}`; const rw = right ? ctx.measureText(right).width + 22 : 0;
      if (right) { ctx.fillStyle = "#e3f1ef"; rr(ctx, x + L.cw - 12 - rw, y + 10, rw, L.capH - 20, 9); ctx.fill(); ctx.fillStyle = C.teal; ctx.fillText(right, x + L.cw - 12 - rw + 11, y + L.capH / 2 + 1); }
      fitText(ctx, capOf(s), L.cw - 60 - rw - 20, 21, 700); ctx.fillStyle = C.ink; ctx.fillText(capOf(s), x + 50, y + L.capH / 2 + 1);
      // the picture(s), stacked when a map has two panels, fitted into the cell
      const ax = x + 8, ay = y + L.capH, aw = L.cw - 16, ah = chh - L.capH - 8;
      const pics = f ? (await Promise.all(f.u.map(bitmap))).filter(Boolean) : [];
      if (!pics.length) {
        ctx.fillStyle = "#efebe2"; rr(ctx, ax, ay, aw, ah, 10); ctx.fill();
        ctx.fillStyle = C.muted; ctx.font = `500 20px ${fam()}`; ctx.textAlign = "center";
        ctx.fillText(f ? "Picture not available" : "No forecast for this day", ax + aw / 2, ay + ah / 2); ctx.textAlign = "left";
        continue;
      }
      const tot = pics.reduce((a, p) => a + p.height / p.width, 0);
      const k = Math.min(aw, ah / tot);
      let yy = ay;   // top of the cell: a shorter map than its row neighbour leaves its space below
      ctx.save(); rr(ctx, ax, ay, aw, ah, 10); ctx.clip();
      for (const p of pics) { const w = k, h = p.height / p.width * k; ctx.drawImage(p, ax + (aw - w) / 2, yy, w, h); yy += h; }
      ctx.restore();
    }
    // the foot: what each number is
    const fy = L.H - L.footH;
    ctx.fillStyle = "#ebe6db"; ctx.fillRect(0, fy, W, L.footH);
    const key = job.srcs.map((s, j) => `${j + 1} ${capOf(s)}${s.model ? " (" + s.model + ")" : ""}`).join("   ·   ");
    fitText(ctx, key, W - 88, 17, 500); ctx.fillStyle = C.ink; ctx.fillText(key, 44, fy + 22);
    ctx.font = `400 14px ${fam()}`; ctx.fillStyle = C.muted;
    ctx.fillText("Each map keeps its own colour key  ·  times are Makkah time  ·  Fahad AlEissa", 44, fy + 46);
    return cv;
  }

  // ---------- the card ----------
  const card = document.createElement("div");
  card.className = "card"; card.id = "cmpCard"; card.dataset.sec = "daily";
  card.innerHTML = `<h3>الصورة الجامعة</h3>
    <p class="hint">اختر ما تريد من خرائط الموقع ثم اضغط «اجمع الخرائط»، فتتحرك معًا خمسة عشر يومًا في صورة واحدة.</p>
    <div class="cmp-pick" id="cmpPick"></div>
    <div class="cmp-row"><div class="seg" id="cmpStep"><button type="button" data-s="d" class="on">يومًا بيوم (٣ عصرًا)</button><button type="button" data-s="h">كل ٣ ساعات</button></div></div>
    <div class="cmp-row"><button type="button" class="cmp-go" id="cmpGo" disabled>اجمع الخرائط</button><span class="cmp-msg" id="cmpMsg">اختر خريطة واحدة على الأقل.</span></div>
    <div id="cmpOut" hidden>
      <canvas class="cmp-cv" id="cmpCv"></canvas>
      <div class="cmp-time"><div class="pl-btns"><button type="button" class="icon-btn" id="cmpPrev" aria-label="السابق">‹</button><button type="button" class="icon-btn play" id="cmpPlay" aria-label="تشغيل">▶</button><button type="button" class="icon-btn" id="cmpNext" aria-label="التالي">›</button></div><input type="range" id="cmpDay" min="0" max="0" value="0" aria-label="اليوم"><span class="cmp-lab" id="cmpLab"></span></div>
      <div class="cmp-row"><button type="button" class="cmp-act" id="cmpPic">حفظ الصورة</button><button type="button" class="cmp-act alt" id="cmpVid">صنع فيديو</button></div>
      <p class="cmp-msg" id="cmpMsg2"></p>
      <div class="cmp-shot" id="cmpShot"></div>
      <div class="cmp-vid" id="cmpVidOut"></div>
    </div>`;
  const $ = (id) => card.querySelector("#" + id);
  function place() {
    const rep = document.getElementById("mjoReport");
    if (rep) rep.after(card); else P.appendChild(card);
    const on = document.querySelector("#mjoTabs button.on");
    card.classList.toggle("sec-off", !!on && on.dataset.s !== "daily");
  }

  const SHORT = { poolCard: "الحدث الدافئ والبارد حول الكرة", ksaCard: "الرطوبة", twCard: "كلفن وروسبي عند ٢٠٠", tcCard: "تصادم الرياح السطحية" };
  let chosen = new Set((() => { try { return JSON.parse(localStorage.getItem(KEY) || "[]"); } catch (e) { return []; } })());
  let list = [], sig = "";
  function renderPick() {
    const now = sources(), s2 = now.map((s) => s.id).join("|");
    list = now;
    if (s2 === sig) return;
    sig = s2;
    const box = $("cmpPick"); box.innerHTML = "";
    let g = "";
    for (const s of now) {
      if (s.sec !== g) { g = s.sec; const h = document.createElement("div"); h.className = "cmp-grp"; h.textContent = SEC[g]; box.appendChild(h); }
      const b = document.createElement("button");
      b.type = "button"; b.className = "cmp-chip" + (chosen.has(s.id) ? " on" : ""); b.dataset.id = s.id;
      const tt = SHORT[s.card.id] || s.title;
      b.textContent = s.card.id === "tcCard" ? tt : s.layer ? `${tt}: ${s.layer}` : tt;
      b.onclick = () => { if (chosen.has(s.id)) chosen.delete(s.id); else { if (chosen.size >= 9) { msg("تسع خرائط على الأكثر في الصورة الواحدة."); return; } chosen.add(s.id); } b.classList.toggle("on", chosen.has(s.id)); save(); count(); };
      box.appendChild(b);
    }
    count();
  }
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify([...chosen])); } catch (e) {} };
  const msg = (t) => { $("cmpMsg").textContent = t; };
  function count() {
    const n = list.filter((s) => chosen.has(s.id)).length;
    $("cmpGo").disabled = !n || busy;
    msg(n ? `اخترت ${AR(n)} ${n === 1 ? "خريطة" : n === 2 ? "خريطتين" : n <= 10 ? "خرائط" : "خريطة"}.` : "اختر خريطة واحدة على الأقل.");
  }
  $("cmpStep").onclick = (e) => { const b = e.target.closest("button[data-s]"); if (!b) return; $("cmpStep").querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b)); };

  let busy = false, job = null, timer = 0;
  async function build() {
    if (busy) return;
    const srcs = list.filter((s) => chosen.has(s.id));
    if (!srcs.length) return;
    busy = true; $("cmpGo").disabled = true; stop();
    try {
      msg("جارٍ قراءة الخرائط…");
      for (const s of srcs) await readFrames(s);
      const ok = srcs.filter((s) => s.frames.length);
      const step = $("cmpStep").querySelector("button.on").dataset.s;
      const times = timeline(ok, step);
      if (!ok.length || !times.length) { msg("لا توجد أيام قادمة في الخرائط المختارة."); return; }
      const days = [...new Set(times.map((t) => t.slice(0, 10)))];
      // each map's shape from its first picture
      msg("جارٍ تحميل الصور…");
      await Promise.all(ok.map(async (s) => {
        const f = pick(s, times[0]) || s.frames.find((x) => x.t >= times[0]) || s.frames[0];
        const ps = (await Promise.all(f.u.map(bitmap))).filter(Boolean);
        s.asp = ps.length ? ps.reduce((a, p) => a + p.height / p.width, 0) : 0.75;
      }));
      job = { srcs: ok, times, step, days, nDays: days.length, dayIdx: times.map((t) => days.indexOf(t.slice(0, 10))) };
      job.L = layout(job);
      $("cmpOut").hidden = false; $("cmpShot").innerHTML = ""; $("cmpVidOut").innerHTML = ""; $("cmpMsg2").textContent = "";
      const r = $("cmpDay"); r.max = times.length - 1; r.value = 0;
      await show(0);
      const skipped = srcs.length - ok.length;
      msg(`جاهزة: ${AR(ok.length)} من الخرائط على ${AR(days.length)} يومًا.${skipped ? ` تعذّرت قراءة ${AR(skipped)}.` : ""}`);
      preload();
      play();
    } catch (e) {
      console.error("[compmaps]", e); msg("تعذّر جمع الخرائط، حاول مرة أخرى.");
    } finally { busy = false; count(); }
  }
  function preload() {
    // the frames in order, a few at a time
    const us = [...new Set(job.times.flatMap((t) => job.srcs.flatMap((s) => { const f = pick(s, t); return f ? f.u : []; })))];
    let i = 0; const run = () => { if (i >= us.length) return; bitmap(us[i++]).then(run); };
    for (let k = 0; k < 4; k++) run();
  }
  let drawing = 0;
  async function show(i) {
    if (!job) return;
    const g = ++drawing;
    const cv = document.createElement("canvas");
    await draw(job, i, cv);
    if (g !== drawing) return;
    const out = $("cmpCv"); out.width = cv.width; out.height = cv.height; out.getContext("2d").drawImage(cv, 0, 0);
    const t = job.times[i], d = new Date(tms(t));
    $("cmpLab").textContent = `${new Intl.DateTimeFormat("ar-SA-u-nu-arab-ca-gregory", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" }).format(d)}${job.step === "h" ? "، " + AR(hr(+t.slice(11, 13)).replace("AM", "ص").replace("PM", "م")) : ""}`;
  }
  $("cmpDay").oninput = () => show(+$("cmpDay").value);
  const stepBy = (k) => { if (!job) return; const n = job.times.length; $("cmpDay").value = (+$("cmpDay").value + k + n) % n; show(+$("cmpDay").value); };
  $("cmpPrev").onclick = () => { stop(); stepBy(-1); };
  $("cmpNext").onclick = () => { stop(); stepBy(1); };
  function stop() { clearTimeout(timer); timer = 0; $("cmpPlay").textContent = "▶"; $("cmpPlay").setAttribute("aria-label", "تشغيل"); }
  function play() {
    stop(); $("cmpPlay").textContent = "❚❚"; $("cmpPlay").setAttribute("aria-label", "إيقاف");
    const tick = async () => { stepBy(1); await wait(0); timer = setTimeout(tick, job && job.step === "h" ? 450 : 1000); };
    timer = setTimeout(tick, job && job.step === "h" ? 450 : 1000);
  }
  $("cmpPlay").onclick = () => { if (timer) stop(); else play(); };
  $("cmpGo").onclick = build;

  const fname = (ext) => `الصورة الجامعة ${job.days[0]} - ${job.days[job.days.length - 1]}.${ext}`;
  $("cmpPic").onclick = () => {
    if (!job) return;
    $("cmpCv").toBlob((b) => {
      if (!b) return;
      const url = URL.createObjectURL(b), name = fname("jpg");
      const file = (() => { try { return new File([b], name, { type: "image/jpeg" }); } catch (e) { return null; } })();
      const canShare = file && navigator.canShare && navigator.canShare({ files: [file] });
      $("cmpShot").innerHTML = `<img src="${url}" alt="الصورة الجامعة"><div class="cmp-row">${canShare ? '<button type="button" class="cmp-act cmp-share">مشاركة أو حفظ</button>' : ""}<a class="cmp-act ${canShare ? "alt" : ""}" href="${url}" download="${name}">تنزيل الصورة</a></div>`;
      if (canShare) $("cmpShot").querySelector(".cmp-share").onclick = () => navigator.share({ files: [file] }).catch(() => {});
    }, "image/jpeg", 0.92);
  };
  $("cmpVid").onclick = async () => {
    const V = window.SWRF_VIDEO;
    if (!job || busy || !V) return;
    busy = true; stop(); $("cmpVid").disabled = true; $("cmpGo").disabled = true;
    const m2 = (t) => { $("cmpMsg2").textContent = t; };
    try {
      // within WhatsApp's HD size (long side 1280), sides multiples of 16
      const k = Math.min(1, 1280 / W, 1280 / job.L.H), r16 = (v) => Math.max(16, Math.floor(v / 16) * 16);
      const size = { W: r16(W * k), H: r16(job.L.H * k), per: job.step === "h" ? 4 : 10 };
      const big = document.createElement("canvas"), out = document.createElement("canvas");
      out.width = size.W; out.height = size.H; size.cv = out;
      const n = job.times.length;
      const blob = await V.encode(size, n, async (i) => {
        m2(`جارٍ تجهيز الإطار ${AR(i + 1)} من ${AR(n)}…`);
        await draw(job, i, big);
        const c = out.getContext("2d"); c.imageSmoothingQuality = "high"; c.drawImage(big, 0, 0, size.W, size.H);
        return out;
      }, m2);
      if (!blob) { m2("متصفحك لا يدعم صنع الفيديو، حدّث المتصفح ثم حاول مرة أخرى."); return; }
      const url = URL.createObjectURL(blob), name = fname("mp4");
      const file = (() => { try { return new File([blob], name, { type: "video/mp4" }); } catch (e) { return null; } })();
      const canShare = file && navigator.canShare && navigator.canShare({ files: [file] });
      $("cmpVidOut").innerHTML = `<video controls playsinline muted loop src="${url}"></video><div class="cmp-row">${canShare ? '<button type="button" class="cmp-act cmp-share">مشاركة أو حفظ</button>' : ""}<a class="cmp-act ${canShare ? "alt" : ""}" href="${url}" download="${name}">تنزيل الفيديو</a></div>`;
      if (canShare) $("cmpVidOut").querySelector(".cmp-share").onclick = () => navigator.share({ files: [file] }).catch(() => {});
      const mb = blob.size / 1048576;
      m2(`جاهز، الحجم ${AR(mb < 10 ? mb.toFixed(1).replace(".", "٫") : Math.round(mb))} ميغابايت.`);
    } catch (e) {
      console.error("[compmaps]", e); m2("تعذّر صنع الفيديو، حاول مرة أخرى.");
    } finally { busy = false; $("cmpVid").disabled = false; count(); }
  };

  function setup() {
    place();
    renderPick();
    // the maps appear as the data arrive: the list follows while the tab is open
    new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) renderPick(); }).observe(card);
    const tabs = document.getElementById("mjoTabs");
    if (tabs) tabs.addEventListener("click", () => setTimeout(renderPick, 50));
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", setup); else setup();
  setTimeout(renderPick, 2500); setTimeout(renderPick, 8000);
})();
