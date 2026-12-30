// The home page: the weather where the reader stands (Fahad, 30 Dec 2026: «تبويب خامس الصفحة الرئيسية يكون اول خيار… مرتبط
// بموقعي الحالي والطقس فيه… ساعه بساعه خلال اليوم من 12 الى 12»). ECMWF IFS 9 km through Open-Meteo (called from the
// browser, no key; the coordinates are rounded to about 1 km first). One model, never an average. The rain chance is the
// European ensemble's. The app's bar opens it first; in a browser it is the first entry of the menu.
(function () {
  "use strict";
  const $ = (i) => document.getElementById(i);
  const OM = "https://api.open-meteo.com/v1/forecast", H = 3600, FRESH = 20 * 60e3, FIX = 5 * 60e3;
  const IDS = ["ecmwf_ifs", "ecmwf_ifs025"];
  const VARS = ["temperature_2m", "apparent_temperature", "relative_humidity_2m", "dew_point_2m", "precipitation", "precipitation_probability",
    "weather_code", "cloud_cover", "wind_speed_10m", "wind_direction_10m", "wind_gusts_10m"];
  const AR = (t) => String(t).replace(/\d/g, (c) => "٠١٢٣٤٥٦٧٨٩"[c]).replace(".", "٫").replace("-", "−");
  const num = (v, d = 0) => (v == null || !isFinite(v) ? "—" : AR((Math.round(v * 10 ** d) / 10 ** d + 0).toFixed(d)));
  const deg = (v) => (v == null ? "—" : `<bdi>${num(v)}°</bdi>`);
  const get = (k) => { try { return JSON.parse(localStorage.getItem("swrf.home." + k)); } catch (e) { return null; } };
  const set = (k, v) => { try { localStorage.setItem("swrf.home." + k, JSON.stringify(v)); } catch (e) { /* no storage */ } };
  const DAYS = ["الأحد", "الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت"];
  const MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"];
  const DIRS = ["شمالية", "شمالية شرقية", "شرقية", "جنوبية شرقية", "جنوبية", "جنوبية غربية", "غربية", "شمالية غربية"];
  const dirName = (d) => (d == null ? "—" : DIRS[Math.round(d / 45) % 8]);

  const S = { at: null, wx: null, day: 0, msg: "", busy: false, places: null, seq: 0 };

  // ---------------------------------------------------------------- the sky in words and pictures
  function sky(c) {
    if (c == null) return ["", "cloud"];
    if (c === 0) return ["صحو", "clear"]; if (c === 1) return ["صحو غالبًا", "clear"];
    if (c === 2) return ["غيوم متفرقة", "part"]; if (c === 3) return ["غائم", "cloud"];
    if (c === 45 || c === 48) return ["ضباب", "fog"];
    if (c >= 51 && c <= 57) return ["رذاذ", "rain"];
    if (c === 61 || c === 66) return ["مطر خفيف", "rain"]; if (c === 63) return ["مطر متوسط", "rain"]; if (c === 65 || c === 67) return ["مطر غزير", "rain"];
    if ((c >= 71 && c <= 77) || c === 85 || c === 86) return ["ثلج", "snow"];
    if (c === 80) return ["زخات خفيفة", "rain"]; if (c === 81) return ["زخات متوسطة", "rain"]; if (c === 82) return ["زخات غزيرة", "rain"];
    if (c >= 95) return ["عواصف رعدية", "storm"];
    return ["", "cloud"];
  }
  const CL = "M7 17.5a3.8 3.8 0 0 1-.3-7.6 5.2 5.2 0 0 1 10-1 4.3 4.3 0 0 1 .5 8.6z", CLUP = "M7 14.5a3.6 3.6 0 0 1-.3-7.2 5 5 0 0 1 9.6-1 4.1 4.1 0 0 1 .5 8.2z";
  const cloud = (p) => `<path d="${p}" fill="#c9d6da"/>`;
  function icon(kind, night, s) {
    const sun = `<circle cx="12" cy="12" r="4.6" fill="#f6b26b"/><path d="M12 2.6v2.2M12 19.2v2.2M2.6 12h2.2M19.2 12h2.2M5.4 5.4l1.5 1.5M17.1 17.1l1.5 1.5M18.6 5.4l-1.5 1.5M6.9 17.1l-1.5 1.5" stroke="#f6b26b" stroke-width="1.7" stroke-linecap="round"/>`;
    const moon = `<path d="M19.5 14.6A8 8 0 0 1 9.4 4.5a8 8 0 1 0 10.1 10.1z" fill="#f3e7cf"/>`;
    const small = night ? `<g transform="translate(9.5 .5) scale(.58)">${moon}</g>` : `<circle cx="16.6" cy="7.6" r="3.7" fill="#f6b26b"/>`;
    const drops = `<path d="M8.6 17.2l-1 3M12.4 17.2l-1 3M16.2 17.2l-1 3" stroke="#5cb4d4" stroke-width="1.8" stroke-linecap="round"/>`;
    const b = kind === "clear" ? (night ? moon : sun) : kind === "part" ? small + cloud(CL) : kind === "cloud" ? cloud(CL)
      : kind === "fog" ? `<path d="M4 9h16M6 13h12M4 17h16" stroke="#c9d6da" stroke-width="2" stroke-linecap="round"/>`
      : kind === "rain" ? cloud(CLUP) + drops
      : kind === "snow" ? cloud(CLUP) + `<g fill="#fff"><circle cx="8.4" cy="18.6" r="1.2"/><circle cx="12.2" cy="20" r="1.2"/><circle cx="16" cy="18.6" r="1.2"/></g>`
      : cloud(CLUP) + `<path d="M12.6 14.5l-3 4h2.4l-1 3.6 3.8-4.8h-2.4l1.4-2.8z" fill="#fa765a"/>`;
    return `<svg viewBox="0 0 24 24" width="${s}" height="${s}" fill="none" aria-hidden="true">${b}</svg>`;
  }
  // the arrow flies with the wind: a northerly points down
  const arrow = (d, s) => (d == null ? "" : `<svg viewBox="0 0 24 24" width="${s}" height="${s}" style="transform:rotate(${Math.round(d + 180)}deg)" aria-hidden="true"><path d="M12 3l6 16-6-3.6L6 19z" fill="#5cd0bc"/></svg>`);

  // ---------------------------------------------------------------- the forecast of a point
  async function ask(lat, lon, id, vars) {
    vars = vars.slice();
    for (let guard = 0; guard < 6; guard++) {       // a variable the model lacks is dropped, as in the sounding
      const q = new URLSearchParams({ latitude: lat, longitude: lon, hourly: vars.join(","), daily: "sunrise,sunset", models: id,
        timezone: "auto", timeformat: "unixtime", wind_speed_unit: "kmh", forecast_days: "8" });
      const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), 20000);
      try {
        const r = await fetch(`${OM}?${q}`, { signal: ctl.signal });
        if (r.ok) { const j = await r.json(); if (!j.hourly || !j.hourly.time) throw new Error("empty"); return j; }
        let why = ""; try { why = (await r.json()).reason || ""; } catch (_) { /* */ }
        const bad = /invalid String value\s+([A-Za-z0-9_]+)/i.exec(why);
        if (r.status !== 400 || !bad || !vars.includes(bad[1])) throw new Error(String(r.status));
        vars = vars.filter((v) => v !== bad[1]);
      } finally { clearTimeout(t); }
    }
    throw new Error("unavailable");
  }
  const some = (a) => Array.isArray(a) && a.some((v) => v != null);
  async function load(at) {
    let j = null, err = null, used = "";
    for (const id of IDS) {
      try { const x = await ask(at.lat, at.lon, id, VARS); if (!some(x.hourly.temperature_2m)) throw new Error("empty"); j = x; used = id; break; } catch (e) { err = e; }
    }
    if (!j) throw err;
    const h = j.hourly;
    if (!some(h.precipitation_probability) && used !== IDS[1]) {
      try { const e = await ask(at.lat, at.lon, IDS[1], ["precipitation_probability"]);
        const m = new Map(e.hourly.time.map((t, i) => [t, (e.hourly.precipitation_probability || [])[i]])); h.precipitation_probability = h.time.map((t) => m.get(t) ?? null); } catch (e) { /* shown without a chance */ }
    }
    if (!some(h.apparent_temperature) && some(h.relative_humidity_2m)) {   // Steadman, in the shade
      h.apparent_temperature = h.time.map((_, i) => { const T = h.temperature_2m[i], R = h.relative_humidity_2m[i], w = h.wind_speed_10m && h.wind_speed_10m[i]; if (T == null || R == null || w == null) return null;
        return T + 0.33 * (R / 100 * 6.105 * Math.exp(17.27 * T / (237.7 + T))) - 0.7 * w / 3.6 - 4; });
    }
    return { h, daily: j.daily || {}, off: j.utc_offset_seconds || 0, at, got: Date.now(), id: used };
  }

  // ---------------------------------------------------------------- where the reader is
  const km = (a, b, c, d) => { const r = Math.PI / 180, x = (d - b) * r * Math.cos((a + c) / 2 * r), y = (c - a) * r; return 6371 * Math.hypot(x, y); };
  const near = (list, la, lo) => { let b = null, m = 1e9; for (const p of list) { const d = km(la, lo, p[1], p[2]); if (d < m) { m = d; b = p; } } return b ? { n: b[0], d: m } : { n: "", d: 1e9 }; };
  const cities = () => window.SWRF_CITIES || [];
  async function nameOf(la, lo) {
    const c = near(cities(), la, lo);
    if (!S.places) { try { S.places = (await (await fetch("places.json?v=1")).json()).p; } catch (e) { /* the town's name is enough */ } }
    const p = near(S.places || [], la, lo);
    if (c.d <= 15) return { t: c.n, s: p.d <= 4 && p.n !== c.n ? `قرب ${p.n}` : "" };
    if (p.d <= 8) return { t: p.n, s: c.d <= 150 ? `أقرب مدينة: ${c.n}` : "" };
    return { t: "موقعك الحالي", s: c.d <= 150 ? `أقرب مدينة: ${c.n}` : "" };
  }
  const locate = () => new Promise((ok, no) => {
    if (!navigator.geolocation) return no({ code: 2 });
    navigator.geolocation.getCurrentPosition((p) => ok(p.coords), no, { enableHighAccuracy: false, maximumAge: FIX, timeout: 15000 });
  });

  async function refresh(force) {
    const me = ++S.seq;
    S.busy = true; draw();
    let at = S.at;
    if (!at || at.auto) {
      if (force || !at || Date.now() - (at.ts || 0) > FIX) {
        try {
          const c = await locate(); if (me !== S.seq) return;
          const lat = +c.latitude.toFixed(2), lon = +c.longitude.toFixed(2), n = await nameOf(c.latitude, c.longitude); if (me !== S.seq) return;
          at = { lat, lon, t: n.t, s: n.s, auto: true, ts: Date.now() }; S.msg = "";
        } catch (e) {
          if (me !== S.seq) return;
          S.msg = e && e.code === 1 ? "لم يُسمح بقراءة موقعك. اسمح به من إعدادات الجوال، أو اختر مدينتك." : "تعذّر تحديد موقعك الآن. تأكد أن خدمة الموقع مفعّلة، أو اختر مدينتك.";
        }
      }
    }
    if (!at) { S.busy = false; draw(); return; }
    const same = S.wx && S.wx.at.lat === at.lat && S.wx.at.lon === at.lon;
    S.at = at; set("at", at);
    if (!same) { S.wx = null; S.day = 0; draw(); }
    if (force || !same || Date.now() - S.wx.got > FRESH) {
      try { const w = await load(at); if (me !== S.seq) return; S.wx = w; set("wx", w); if (/بيانات الطقس/.test(S.msg)) S.msg = ""; }
      catch (e) { if (me !== S.seq) return; S.msg = S.wx ? "تعذّر تحديث بيانات الطقس، وهذه آخر بيانات محفوظة." : "تعذّر جلب بيانات الطقس. تأكد من الاتصال ثم حدّث."; }
    }
    S.busy = false; draw();
  }

  // ---------------------------------------------------------------- the page
  const hourTxt = (h) => `${AR(h % 12 || 12)} ${h % 24 < 12 ? "ص" : "م"}`;
  const clock = (t, off) => { const d = new Date((t + off) * 1e3), h = d.getUTCHours(); return `${AR(h % 12 || 12)}:${AR(String(d.getUTCMinutes()).padStart(2, "0"))} ${h < 12 ? "ص" : "م"}`; };
  function days(w) {
    const now = Date.now() / 1e3, d0 = Math.floor((now + w.off) / 86400) * 86400 - w.off, ix = new Map(w.h.time.map((t, i) => [t, i])), out = [];
    for (let k = 0; k < 7; k++) {
      const t0 = d0 + k * 86400, col = [];
      for (let q = 0; q <= 24; q++) {               // 12 to 12
        const i = ix.get(t0 + q * H); if (i == null) continue;
        const v = (n, j = i) => (w.h[n] ? w.h[n][j] ?? null : null);
        // rain and its chance are stored for the hour that ENDS at the stamp: an hour's own rain is in the next one
        const mm = v("precipitation", i + 1), wet = mm >= 0.1, c0 = v("weather_code"), c1 = v("weather_code", i + 1);
        const ss = sunOf(w, t0), night = ss ? t0 + q * H < ss[0] || t0 + q * H >= ss[1] : q % 24 < 6 || q % 24 >= 18;
        col.push({ q, t: t0 + q * H, T: v("temperature_2m"), F: v("apparent_temperature"), R: v("relative_humidity_2m"), D: v("dew_point_2m"), mm, p: v("precipitation_probability", i + 1),
          c: wet && c0 < 51 && c1 >= 51 ? c1 : c0, cc: v("cloud_cover"), w: v("wind_speed_10m"), d: v("wind_direction_10m"), g: v("wind_gusts_10m"), night });
      }
      const in24 = col.filter((x) => x.q < 24 && x.T != null); if (in24.length < 20) continue;
      const mx = (n) => { const a = in24.map((x) => x[n]).filter((x) => x != null); return a.length ? Math.max(...a) : null; }, mn = (n) => { const a = in24.map((x) => x[n]).filter((x) => x != null); return a.length ? Math.min(...a) : null; };
      const dt = new Date((t0 + w.off) * 1e3);
      out.push({ k, t0, col: col.filter((x) => x.T != null), in24, hi: mx("T"), lo: mn("T"), fhi: mx("F"), flo: mn("F"), rain: in24.reduce((s, x) => s + (x.mm || 0), 0), p: mx("p"), rhi: mx("R"), rlo: mn("R"), whi: mx("w"), ghi: mx("g"),
        name: k === 0 ? "اليوم" : k === 1 ? "غدًا" : DAYS[dt.getUTCDay()], date: `${DAYS[dt.getUTCDay()]} ${AR(dt.getUTCDate())} ${MONTHS[dt.getUTCMonth()]}`, sun: sunOf(w, t0) });
    }
    return out;
  }
  function sunOf(w, t0) {
    const r = (w.daily.sunrise || []).find((t) => t >= t0 && t < t0 + 86400), s = (w.daily.sunset || []).find((t) => t >= t0 && t < t0 + 86400);
    return r && s ? [r, s] : null;
  }
  function nowOf(D) {
    const t = Date.now() / 1e3, c = D[0].col, i = Math.max(0, c.findIndex((x) => x.t > t) - 1), a = c[i], b = c[i + 1] || a, f = b === a ? 0 : Math.min(1, Math.max(0, (t - a.t) / (b.t - a.t)));
    const m = (n) => (a[n] == null || b[n] == null ? a[n] : a[n] + (b[n] - a[n]) * f), n = f < 0.5 ? a : b;
    return { ...a, T: m("T"), F: m("F"), R: m("R"), D: m("D"), w: m("w"), g: a.g, d: n.d, cc: m("cc"), night: D[0].sun ? t < D[0].sun[0] || t >= D[0].sun[1] : a.night };
  }
  // the day's main sky: the strongest rain sky when it rains, otherwise the middle one of the daylight hours
  function daySky(d) {
    const wet = d.in24.filter((x) => x.mm >= 0.1 && x.c >= 51).map((x) => x.c); if (wet.length) return Math.max(...wet);
    const c = d.in24.filter((x) => !x.night && x.c != null).map((x) => x.c).sort((a, b) => a - b); return c.length ? c[c.length >> 1] : d.in24[12].c;
  }
  function spans(l) {                                // hours in a row, said as from-to
    const o = []; for (const x of l) { const z = o[o.length - 1]; if (z && x.q === z[1]) z[1] = x.q + 1; else o.push([x.q, x.q + 1]); }
    return o.slice(0, 3).map(([a, b]) => `من ${hourTxt(a)} إلى ${hourTxt(b)}`).join("، و");
  }
  function rainSay(d) {
    const wet = d.in24.filter((x) => x.mm >= 0.1);
    if (wet.length) return `الأمطار المتوقعة ${spans(wet)}.`;
    return d.p >= 20 ? "لا مطر في التشغيل الرئيس، لكن بعض تشغيلات النموذج تعطي مطرًا." : "لا يُتوقع مطر.";
  }

  function strip(d, now) {
    const W = 54, n = d.col.length, L = 86, hgt = 92, lo = Math.min(d.lo, ...d.col.map((x) => x.T)), hi = Math.max(d.hi, ...d.col.map((x) => x.T)), sp = Math.max(4, hi - lo);
    const X = (i) => (n - i - .5) * W, Y = (v) => 36 + (hi - v) / sp * 44, pts = d.col.map((x, i) => [X(i), Y(x.T)]);
    const line = pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1)).join("");
    const cur = d.k === 0 ? d.col.findIndex((x) => now >= x.t && now < x.t + H) : -1, mm = Math.max(1, ...d.col.map((x) => x.mm || 0));
    const row = (lab, f, cls = "") => `<div class="hw-row ${cls}"><span class="hw-lab">${lab}</span>${d.col.map((x, i) => `<span class="hw-c${i === cur ? " cur" : ""}">${f(x, i)}</span>`).join("")}</div>`;
    return `<div class="hw-scroll" id="hwScroll" tabindex="0" aria-label="الطقس ساعة بساعة"><div class="hw-grid" style="width:${L + n * W}px">
      ${row("الساعة", (x, i) => (i === cur ? "<b>الآن</b>" : hourTxt(x.q)), "hr")}
      ${row("الطقس", (x) => `<span title="${sky(x.c)[0]}">${icon(sky(x.c)[1], x.night, 26)}</span>`)}
      <div class="hw-row hw-curve" style="height:${hgt}px"><span class="hw-lab">الحرارة</span><svg width="${n * W}" height="${hgt}" style="left:0" aria-hidden="true">
        <defs><linearGradient id="hwG" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fa765a" stop-opacity=".34"/><stop offset="1" stop-color="#fa765a" stop-opacity="0"/></linearGradient></defs>
        <path d="${line}L${pts[n - 1][0]} ${hgt}L${pts[0][0]} ${hgt}Z" fill="url(#hwG)"/><path d="${line}" fill="none" stroke="#fa765a" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>
        ${pts.map((p, i) => `<circle cx="${p[0]}" cy="${p[1]}" r="${i === cur ? 5 : 2.6}" fill="${i === cur ? "#f3e7cf" : "#fa765a"}"/>`).join("")}</svg>
        ${d.col.map((x, i) => `<b class="hw-t" style="left:${X(i) - W / 2}px;width:${W}px;top:${Y(x.T) - 29}px">${deg(x.T)}</b>`).join("")}</div>
      ${row("المحسوسة", (x) => deg(x.F))}
      ${row("احتمال المطر", (x) => (x.p == null ? "—" : `<bdi class="${x.p >= 20 ? "wet" : "dim"}">${num(x.p)}٪</bdi>`))}
      ${row("المطر ملم", (x) => `<i class="hw-bar" style="height:${x.mm >= 0.1 ? 3 + x.mm / mm * 17 : 0}px"></i><bdi class="${x.mm >= 0.1 ? "wet" : "dim"}">${x.mm >= 0.1 ? num(x.mm, 1) : num(0)}</bdi>`, "rn")}
      ${row("الرطوبة", (x) => (x.R == null ? "—" : `<bdi>${num(x.R)}٪</bdi>`))}
      ${row("الرياح كم/س", (x) => `<span title="${dirName(x.d)}">${arrow(x.d, 17)}</span><bdi>${num(x.w)}</bdi>`, "wd")}
    </div></div>`;
  }

  function draw() {
    const box = $("homeBox"); if (!box) return;
    const at = S.at, w = S.wx, D = w ? days(w) : [];
    const keepX = $("hwScroll") && S.drawn === `${S.day}|${w && w.got}` ? $("hwScroll").scrollLeft : null;
    const pin = `<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="#fa765a" stroke-width="2" aria-hidden="true"><path d="M12 21s-6.5-6-6.5-11a6.5 6.5 0 0 1 13 0c0 5-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/></svg>`;
    const pick = `<select id="hwCity" class="hw-pick" aria-label="المكان"><option value="auto">موقعي الحالي</option>${cities().map((c, i) => `<option value="${i}"${at && !at.auto && at.t === c[0] ? " selected" : ""}>${c[0]}</option>`).join("")}</select>`;
    const again = `<button type="button" class="hw-re${S.busy ? " spin" : ""}" id="hwRe" aria-label="تحديث"><svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M20 12a8 8 0 1 1-2.4-5.7M20 3.5V8h-4.5"/></svg></button>`;
    const bar = `<div class="hw-top"><label class="hw-place">${pin}<span><b>${at ? at.t : "موقعك الحالي"}</b>${at && at.s ? `<small>${at.s}</small>` : ""}</span><i>▾</i>${pick}</label>${again}</div>`;
    const msg = S.msg ? `<p class="hw-msg">${S.msg}</p>` : "";
    const ridge = `<svg class="hw-hill" viewBox="0 0 400 70" preserveAspectRatio="none" aria-hidden="true"><path d="M0 44L48 26 80 34 132 10 168 28 208 18 252 40 296 20 340 36 400 14V70H0Z" fill="#0b2029"/><path d="M0 44L48 26 80 34 132 10 168 28 208 18 252 40 296 20 340 36 400 14" fill="none" stroke="#fa765a" stroke-width="1.6" stroke-opacity=".75" vector-effect="non-scaling-stroke"/></svg>`;
    if (!D.length) {
      box.innerHTML = `<div class="hw-hero night">${bar}${msg}<p class="hw-wait">${S.busy ? (at ? "جارٍ جلب الطقس…" : "جارٍ تحديد موقعك…") : at ? "لا توجد بيانات محفوظة." : "اسمح بقراءة موقعك ليظهر طقسه هنا."}</p>${ridge}</div>`;
      wire(); return;
    }
    if (S.day >= D.length) S.day = 0;
    const d = D[S.day], today = S.day === 0, n = today ? nowOf(D) : null, c = today ? n.c : daySky(d), [txt, ic] = sky(c), night = today && n.night;
    const peak = d.in24.reduce((a, x) => ((x.w || 0) > (a.w || 0) ? x : a), d.in24[0]);
    const tile = (h, big, sub) => `<div class="hw-tile"><h4>${h}</h4><b>${big}</b><span>${sub}</span></div>`;
    box.innerHTML = `<div class="hw-hero${night ? " night" : ""}">${bar}${msg}
        <div class="hw-now"><div class="hw-big">${today ? deg(n.T) : deg(d.hi)}</div><div class="hw-sky">${icon(ic, night, 64)}<b>${txt}</b></div></div>
        <p class="hw-feel">${today ? `الآن ${clock(Date.now() / 1e3, w.off)}، والمحسوسة ${deg(n.F)}` : `${d.date}، والمحسوسة نهارًا حتى ${deg(d.fhi)}`}</p>
        <p class="hw-hl"><span>العظمى <b>${deg(d.hi)}</b></span><span>الصغرى <b>${deg(d.lo)}</b></span></p>${ridge}</div>
      <div class="hw-days" role="tablist" aria-label="الأيام">${D.map((x, i) => `<button type="button" role="tab" aria-selected="${i === S.day}" class="${i === S.day ? "on" : ""}" data-k="${i}"><span>${x.name}</span>${icon(sky(daySky(x))[1], false, 28)}<b>${deg(x.hi)}</b><small>${deg(x.lo)}</small></button>`).join("")}</div>
      <div class="card hw-hours"><h3>ساعة بساعة، ${d.name}</h3>${strip(d, Date.now() / 1e3)}</div>
      <div class="hw-tiles">
        ${tile("المطر", d.rain >= 0.1 ? `<bdi>${num(d.rain, 1)}</bdi> ملم` : "لا مطر", `${d.p == null ? "" : `أعلى احتمال في ساعة <bdi>${num(d.p)}٪</bdi>. `}${rainSay(d)}`)}
        ${tile("الرطوبة", today ? `<bdi>${num(n.R)}٪</bdi>` : `<bdi>${num(d.rlo)}٪</bdi> إلى <bdi>${num(d.rhi)}٪</bdi>`, today ? `خلال اليوم من <bdi>${num(d.rlo)}٪</bdi> إلى <bdi>${num(d.rhi)}٪</bdi>، ونقطة الندى ${deg(n.D)}.` : "أدنى رطوبة وأعلاها خلال اليوم.")}
        ${tile("الرياح", today ? `${arrow(n.d, 20)} <bdi>${num(n.w)}</bdi> كم/س` : `${arrow(peak.d, 20)} <bdi>${num(peak.w)}</bdi> كم/س`, `${today ? dirName(n.d) : `${dirName(peak.d)} عند أقواها`}${today ? `. أقواها ${dirName(peak.d)} <bdi>${num(peak.w)}</bdi> كم/س` : ""} الساعة ${hourTxt(peak.q)}${d.ghi == null ? "" : `، وأعلى الهبات <bdi>${num(d.ghi)}</bdi> كم/س`}.`)}
        ${d.sun ? tile("الشمس", `${clock(d.sun[0], w.off)}`, `الشروق، والغروب ${clock(d.sun[1], w.off)}.`) : ""}
      </div>
      <p class="hint hw-src">توقع النموذج الأوروبي لأقرب نقطة من المكان${w.id === "ecmwf_ifs" ? " بدقة ٩ كم" : ""}، وليس قياس محطة. احتمال المطر من تشغيلاته المتعددة. جُلب ${clock(w.got / 1e3, w.off)}.</p>`;
    wire();
    const sc = $("hwScroll"), cur = sc && sc.querySelector(".hr .cur");
    if (keepX != null) sc.scrollLeft = keepX;
    else if (cur) { const a = cur.getBoundingClientRect(), b = sc.getBoundingClientRect(); sc.scrollLeft += a.right - (b.right - 86 - 54); }   // one past hour stays in view
    S.drawn = `${S.day}|${w.got}`;
  }
  function wire() {
    $("hwRe").onclick = () => refresh(true);
    $("hwCity").onchange = (e) => {
      const v = e.target.value; S.msg = ""; S.day = 0;
      if (v === "auto") { S.at = null; S.wx = null; refresh(true); return; }
      const c = cities()[+v]; S.at = { lat: c[1], lon: c[2], t: c[0], s: "", auto: false, ts: Date.now() }; refresh(false);
    };
    $("homeBox").querySelectorAll(".hw-days button").forEach((b) => b.onclick = () => { S.day = +b.dataset.k; const x = b.parentNode.scrollLeft; draw(); const p = $("homeBox").querySelector(".hw-days"); if (p) p.scrollLeft = x; });
  }

  const shown = () => $("p-home") && !$("p-home").hidden;
  window.homeOpen = () => {
    if (!S.at) { S.at = get("at"); const w = get("wx"); if (S.at && w && w.h && w.at && w.at.lat === S.at.lat && w.at.lon === S.at.lon && Date.now() - w.got < 24 * H * 1e3) S.wx = w; }
    refresh(false);
  };
  document.addEventListener("visibilitychange", () => { if (!document.hidden && shown()) refresh(false); });
  setInterval(() => { if (shown() && !document.hidden && !S.busy) { if (S.wx && Date.now() - S.wx.got > FRESH) refresh(false); else if (document.activeElement !== $("hwCity")) draw(); } }, 60e3);
})();
