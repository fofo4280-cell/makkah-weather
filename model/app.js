/* Viewer for Fahad's private WRF runs over Saudi Arabia.
   Data layout (written by server/post/postprocess.py):
     data/runs.json                       list of runs, newest first
     data/runs/<run>/manifest.json        domains, frames, bounds, legends
     data/runs/<run>/meteo.json           city time series
     data/runs/<run>/<dom>/<prod>/<hhh>.png   (daily products: <YYYYMMDD>.png)
     data/status.json                     install / cycle progress                          */
(function () {
  "use strict";

  const DATA0 = window.SWRF_DATA || "data/";
  // the Kingdom-wide 9 km run is made on its own server in parallel and kept on its own branch
  const DATA_SA = window.SWRF_DATA_SA || DATA0.replace("/model-data/", "/model-data-sa/");
  // the 1 km nest over Jeddah, Makkah and Taif runs on a third server and is kept on its own branch
  const DATA_1K = window.SWRF_DATA_1K || DATA0.replace("/model-data/", "/model-data-1km/");
  // two drivers of the same 3 km model (15 Nov 2026): GFS (model-data, model-data-<id>) and ECMWF open data
  // (model-data-ec, model-data-ec-<id>); the two tabs under the product list switch every map between them
  const MODELS = { gfs: "", ec: "ec-" };   // (the morning GFS 00Z run was removed 19 Nov 2026, Fahad)
  let MODEL = MODELS[localStorage_get("model")] !== undefined ? localStorage_get("model") : "gfs";
  let DATA, REGIONS;
  function useModel(m) {
    MODEL = m;
    DATA = m === "gfs" ? DATA0 : DATA0.replace("/model-data/", `/model-data-${MODELS[m].slice(0, -1)}/`);
    // the five regional 3 km grids that, with the western highlands, cover the Kingdom; each on its own branch
    REGIONS = ["nw", "n", "c", "e", "se"].map((id) => [id, DATA0.replace("/model-data/", `/model-data-${MODELS[m]}${id}/`)]);
  }
  function localStorage_get(k) { try { return localStorage.getItem("swrf." + k); } catch (e) { return null; } }
  useModel(MODEL);
  const base = (d) => (d && d.base) || DATA;
  const TZ = "Asia/Riyadh";
  const LOC = "ar-SA-u-nu-arab-ca-gregory";
  const nf = (d) => new Intl.NumberFormat(LOC, { maximumFractionDigits: d, minimumFractionDigits: 0 });
  const num = (v, d = 0) => (v == null || !isFinite(v) ? "—" : nf(d).format(v));
  const fmtWhen = new Intl.DateTimeFormat(LOC, { timeZone: TZ, weekday: "long", hour: "numeric" });
  const fmtDay = new Intl.DateTimeFormat(LOC, { timeZone: TZ, weekday: "long", day: "numeric", month: "long" });
  const fmtDayShort = new Intl.DateTimeFormat(LOC, { timeZone: TZ, weekday: "short" });
  const fmtStamp = new Intl.DateTimeFormat(LOC, { timeZone: TZ, day: "numeric", month: "long", hour: "numeric", minute: "2-digit" });
  const arDigits = (t) => String(t ?? "").replace(/[0-9]/g, (d) => "٠١٢٣٤٥٦٧٨٩"[d]).replace(/\b(\d{10})\b/g, "$1");
  const LIVE = (p) => p === "lightning" || p === "radar" || p === "sat";   // + live satellite clouds (Fahad 29 Nov 2026)   // live observations: the rain radar and lightning, separate entries (Fahad 18 Nov 2026)
  const HOURLY = ["refl", "rain1h"];   // 700 hPa humidity and instability layers removed from the menu 17 Nov 2026 (Fahad); the runs still write them
  // products drawn with wind arrows on top: folder of the arrow files and the speed of a full-length arrow
  const VEC = { ivt: { dir: "ivt_vec", ref: 700 } };   // (the 925 hPa convergence map was removed on 14 Nov 2026: the report names the meeting zones)
  const DAILY = [];   // the daily max reflectivity map was removed from the list (Fahad, 16 Nov 2026)
  // current names, also for runs made before an option was renamed
  const LABELS = { refl_day: "أقصى انعكاسية لكل يوم", rain24: "المطر التراكمي من ١٢ إلى ١٢", ivt: "تدفق الأنهار الجوية" };
  // the morning run's 24-hour map holds its hours 9-18: noon to 9 PM Makkah
  const lab = (k) => LABELS[k];
  const SINGLE = ["rain24", "tsprob"];   // one map for the whole run
  // chance of a severe storm, the next 8 Makkah days (Fahad, 22 Nov 2026): GFS 0.25 ingredients joined by a fit tested
  // against satellite rain (saudi-wrf server/climate/svrprob.py), made by the nightly climate run on climate-data
  // (svr.json + fig/svr_KK.png, pictures already in Web Mercator rows over EXTENT). Each model tab its own (Fahad,
  // 29 Nov 2026: «الأمريكي في الأمريكي والاوروبي في الاوروبي»): the ECMWF tab reads svr_ec.json + fig/svre_KK.png
  // (svrec.py, the IFS ingredients and the fit of the river storm outlook)
  const SVRS = { gfs: { j: null, p: null, at: 0, file: "svr.json", name: "النموذج الأمريكي" },
                 ec: { j: null, p: null, at: 0, file: "svr_ec.json", name: "النموذج الأوروبي" } };
  const SVR = () => SVRS[MODEL === "ec" ? "ec" : "gfs"];
  const SVR_LABEL = "احتمال العاصفة الشديدة";
  function svrLoad() {
    const sv = SVR();
    if (sv.j && Date.now() - sv.at < 30 * 60e3) return Promise.resolve(sv.j);
    if (sv.failed && Date.now() - sv.failed < 5 * 60e3) return Promise.resolve(sv.j);
    if (!sv.p) sv.p = getJSON(CL + sv.file).then((j) => {
      j.days.forEach((x) => { const b = atob(x.vals || ""); x.v = Uint8Array.from(b, (ch) => ch.charCodeAt(0)); });
      sv.j = j; sv.at = Date.now(); sv.failed = 0; return j;
    }).catch(() => { sv.failed = Date.now(); return sv.j; }).finally(() => { sv.p = null; });
    return sv.p;
  }
  function svrAt(lat, lon) {   // the chance (%) at a point on the shown day, from the 0.25 degree values
    const f = S.frames[S.idx], j = SVR().j;
    if (!j || !f || f.svr == null) return null;
    const g = j.grid, x = j.days[f.svr];
    const r = Math.round((g.lat0 - lat) / g.d), c = Math.round((lon - g.lon0) / g.d);
    if (!x || !x.v || r < 0 || c < 0 || r >= g.ny || c >= g.nx) return null;
    return x.v[r * g.nx + c];
  }
  const NO_H0 = new Set(["rain1h", "wind", "wup"]);

  const $ = (id) => document.getElementById(id);
  const store = {
    get(k) { try { return localStorage.getItem("swrf." + k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem("swrf." + k, v); } catch (e) { /* private mode */ } },
  };

  const S = { runs: [], run: null, man: null, meteo: null, dom: "k3",  // always the whole Kingdom; the regions list was removed (Fahad, 16 Nov 2026)
    prod: store.get("prod") || "refl",
              frames: [], idx: 0, playing: null, overlay: null, rects: [], cityLayer: null };

  async function getJSON(url) {
    const r = await fetch(url + (url.includes("?") ? "&" : "?") + "t=" + Date.now(), { cache: "no-store" });
    if (!r.ok) throw new Error(url + " " + r.status);
    return r.json();
  }

  // ------------------------------------------------------------------ map
  const map = L.map("map", { zoomControl: false, attributionControl: true, minZoom: 4, maxZoom: 16, zoomSnap: 0.25 }).setView([23.5, 44], 5);
  // basemaps: toned-down satellite relief by default, place names drawn above the model colours
  map.createPane("labels"); map.getPane("labels").style.zIndex = 650; map.getPane("labels").style.pointerEvents = "none";
  // Esri's grey canvas tiles need no key (CARTO started requiring one and stamps its tiles otherwise)
  const esri = (svc) => `https://server.arcgisonline.com/ArcGIS/rest/services/${svc}/MapServer/tile/{z}/{y}/{x}`;
  const esriAttr = "© Esri, HERE, Garmin, © OpenStreetMap";
  const dark = L.tileLayer(esri("Canvas/World_Dark_Gray_Base"), { maxZoom: 19, maxNativeZoom: 16, attribution: esriAttr });
  // light: Esri World Topographic (soft relief, Fahad's pick on 15 Nov 2026)
  const light = L.tileLayer(esri("World_Topo_Map"), { maxZoom: 19, maxNativeZoom: 17, attribution: "© Esri, HERE, Garmin, USGS, © OpenStreetMap" });
  // modern relief (Fahad, 15 Nov 2026, replacing OpenTopoMap): Esri satellite imagery toned down to a dark
  // navy sea and muted brown land (CSS filter on .sat-dark), thin dark country borders and Arabic names
  const sat = L.tileLayer(esri("World_Imagery"), { maxZoom: 19, maxNativeZoom: 17, className: "sat-dark", attribution: "صور: Esri, Maxar, Earthstar Geographics" });
  // detailed: CyclOSM (OpenStreetMap with hill shading) carries the local (Arabic) names of villages, wadis,
  // mountains and landmarks when zoomed in (Fahad's pick on 15 Nov 2026, replacing the standard OSM style)
  const osm = L.tileLayer("https://{s}.tile-cyclosm.openstreetmap.fr/cyclosm/{z}/{x}/{y}.png", { subdomains: "abc", maxZoom: 18, maxNativeZoom: 18, attribution: "© OpenStreetMap · CyclOSM" });
  const shade = L.tileLayer(esri("Elevation/World_Hillshade_Dark"), { maxZoom: 16, maxNativeZoom: 13, opacity: 0.45, attribution: "Esri" });
  // Arabic names above the model colours: countries and seas from zoom 4, the main cities from zoom 6
  const NAMES = [
    ["c", "السعودية", 24.3, 44.6], ["c", "العراق", 32.8, 43.6], ["c", "الأردن", 30.9, 36.9], ["c", "سوريا", 35.0, 38.6],
    ["c", "الكويت", 29.35, 47.6], ["c", "الإمارات", 23.6, 54.3], ["c small", "قطر", 25.3, 51.2], ["c small", "البحرين", 26.05, 50.55],
    ["c", "عُمان", 21.0, 57.0], ["c", "اليمن", 15.6, 47.5], ["c", "مصر", 26.5, 30.0], ["c", "السودان", 16.0, 30.5],
    ["c", "إريتريا", 15.4, 38.6], ["c", "إثيوبيا", 9.0, 39.5], ["c", "الصومال", 8.0, 47.5], ["c small", "جيبوتي", 11.7, 42.6],
    ["c", "إيران", 32.5, 54.0], ["c", "تركيا", 39.0, 35.0], ["c small", "لبنان", 33.9, 35.85], ["c small", "فلسطين", 31.4, 35.05],
    ["c", "ليبيا", 27.0, 18.0], ["c", "باكستان", 28.5, 66.5], ["c", "أفغانستان", 33.5, 65.5],
    ["s", "البحر الأحمر", 20.2, 38.6], ["s", "الخليج العربي", 27.5, 50.6], ["s", "بحر العرب", 15.0, 62.0],
    ["s", "خليج عدن", 12.4, 47.8], ["s", "البحر المتوسط", 33.8, 26.0], ["s", "خليج عُمان", 24.6, 58.6],
    ["p", "الرياض", 24.71, 46.68], ["p", "جدة", 21.54, 39.17], ["p b", "مكة المكرمة", 21.42, 39.83], ["p", "المدينة المنورة", 24.47, 39.61],
    ["p r", "الطائف", 21.27, 40.42], ["p", "أبها", 18.22, 42.51], ["p", "جازان", 16.89, 42.55], ["p", "نجران", 17.49, 44.13],
    ["p", "الباحة", 20.01, 41.47], ["p", "تبوك", 28.38, 36.57], ["p", "حائل", 27.52, 41.69], ["p", "بريدة", 26.33, 43.97],
    ["p", "الدمام", 26.42, 50.09], ["p", "سكاكا", 29.97, 40.21], ["p", "عرعر", 30.98, 41.04], ["p", "ينبع", 24.09, 38.06],
    ["p", "الأحساء", 25.38, 49.59], ["p", "وادي الدواسر", 20.47, 44.78], ["p", "شرورة", 17.47, 47.11], ["p", "العلا", 26.61, 37.92],
    // governorates (Fahad, 16 Nov 2026): the larger ones from zoom 6.5, the rest from 7.5; places from the OSM gazetteer
    ["p g g2", "الدرعية", 24.75, 46.57], ["p g", "الخرج", 24.15, 47.31], ["p g", "الدوادمي", 24.49, 44.38], ["p g", "المجمعة", 25.9, 45.35],
    ["p g", "القويعية", 24.07, 45.28], ["p g g2", "الزلفي", 26.3, 44.82], ["p g", "شقراء", 25.25, 45.25], ["p g", "حوطة بني تميم", 23.49, 46.88],
    ["p g", "عفيف", 23.9, 42.92], ["p g g2", "السليل", 20.46, 45.57], ["p g g2", "ضرما", 24.6, 46.13], ["p g g2", "المزاحمية", 24.47, 46.27],
    ["p g g2", "رماح", 25.57, 47.16], ["p g g2", "ثادق", 25.28, 45.86], ["p g g2", "حريملاء", 25.13, 46.12], ["p g g2", "الحريق", 23.63, 46.51],
    ["p g g2", "الغاط", 26.03, 44.95], ["p g g2", "مرات", 25.07, 45.46], ["p g g2", "الدلم", 24.0, 47.16], ["p g g2", "الرين", 23.54, 45.51],
    ["p g", "القنفذة", 19.13, 41.08], ["p g", "الليث", 20.15, 40.27], ["p g", "رابغ", 22.8, 39.03], ["p g g2", "خليص", 22.16, 39.32],
    ["p g g2", "الخرمة", 21.91, 42.03], ["p g g2", "رنية", 21.26, 42.85], ["p g g2", "تربة", 21.22, 41.63], ["p g g2", "الجموم", 21.62, 39.7],
    ["p g g2", "الكامل", 22.26, 39.8], ["p g g2", "المويه", 22.44, 41.76], ["p g g2", "ميسان", 20.74, 40.84], ["p g g2", "أضم", 20.45, 40.88],
    ["p g g2", "بحرة", 21.4, 39.45], ["p g g2", "الحناكية", 24.88, 40.52], ["p g g2", "بدر", 23.78, 38.79], ["p g g2", "خيبر", 25.7, 39.29],
    ["p g g2", "العيص", 25.06, 38.11], ["p g", "عنيزة", 26.09, 43.99], ["p g", "الرس", 25.87, 43.5], ["p g", "المذنب", 25.86, 44.22],
    ["p g g2", "البكيرية", 26.15, 43.67], ["p g g2", "البدائع", 25.99, 43.73], ["p g g2", "الأسياح", 26.8, 44.2],
    ["p g g2", "النبهانية", 25.86, 43.07], ["p g g2", "الشماسية", 26.32, 44.26], ["p g g2", "عيون الجواء", 26.49, 43.64],
    ["p g g2", "رياض الخبراء", 26.05, 43.56], ["p g g2", "عقلة الصقور", 25.83, 42.2], ["p g", "حفر الباطن", 28.43, 45.96],
    ["p g", "الجبيل", 27.0, 49.65], ["p g g2", "القطيف", 26.56, 50.01], ["p g", "الخبر", 26.3, 50.2], ["p g", "الخفجي", 28.42, 48.49],
    ["p g g2", "رأس تنورة", 26.71, 50.07], ["p g g2", "بقيق", 25.94, 49.67], ["p g g2", "النعيرية", 27.47, 48.48],
    ["p g g2", "قرية العليا", 27.56, 47.7], ["p g", "خميس مشيط", 18.3, 42.73], ["p g", "بيشة", 20.0, 42.6], ["p g", "النماص", 19.12, 42.13],
    ["p g g2", "سراة عبيدة", 18.09, 43.13], ["p g g2", "تثليث", 19.53, 43.5], ["p g g2", "رجال ألمع", 18.21, 42.27],
    ["p g g2", "أحد رفيدة", 18.18, 42.84], ["p g g2", "ظهران الجنوب", 17.66, 43.52], ["p g g2", "المجاردة", 19.13, 41.92],
    ["p g g2", "تنومة", 18.95, 42.17], ["p g g2", "البرك", 18.22, 41.54], ["p g g2", "بارق", 18.94, 41.95], ["p g g2", "الحرجة", 17.92, 43.37],
    ["p g", "الوجه", 26.24, 36.45], ["p g g2", "تيماء", 27.62, 38.54], ["p g g2", "أملج", 25.03, 37.26], ["p g g2", "حقل", 29.29, 34.95],
    ["p g g2", "البدع", 28.48, 35.01], ["p g g2", "بقعاء", 27.91, 42.39], ["p g g2", "الغزالة", 26.79, 41.32], ["p g g2", "الشنان", 27.18, 42.44],
    ["p g g2", "السليمي", 26.29, 41.36], ["p g g2", "الشملي", 26.86, 40.32], ["p g g2", "موقق", 27.39, 41.18], ["p g g2", "سميراء", 26.49, 42.12],
    ["p g", "رفحاء", 29.63, 43.52], ["p g", "طريف", 31.67, 38.66], ["p g g2", "العويقيلة", 30.36, 42.24], ["p g g2", "صبيا", 17.15, 42.62],
    ["p g", "أبو عريش", 16.97, 42.84], ["p g g2", "صامطة", 16.6, 42.94], ["p g", "بيش", 17.38, 42.54], ["p g g2", "الدرب", 17.73, 42.25],
    ["p g g2", "ضمد", 17.11, 42.78], ["p g g2", "الريث", 17.6, 42.86], ["p g g2", "فرسان", 16.7, 42.12], ["p g g2", "العارضة", 17.04, 43.08],
    ["p g g2", "أحد المسارحة", 16.71, 42.95], ["p g g2", "العيدابي", 17.24, 42.94], ["p g g2", "الطوال", 16.53, 42.97],
    ["p g g2", "حبونا", 17.85, 44.02], ["p g g2", "بدر الجنوب", 17.88, 43.72], ["p g g2", "يدمة", 18.53, 44.2], ["p g g2", "ثار", 17.97, 44.11],
    ["p g g2", "خباش", 17.55, 44.74], ["p g g2", "بلجرشي", 19.86, 41.56], ["p g g2", "المندق", 20.11, 41.28], ["p g g2", "المخواة", 19.78, 41.44],
    ["p g g2", "العقيق", 20.28, 41.66], ["p g g2", "الحجرة", 20.2, 41.07], ["p g g2", "بني حسن", 20.05, 41.37], ["p g", "القريات", 31.33, 37.34],
    ["p g", "دومة الجندل", 29.81, 39.87], ["p g", "طبرجل", 30.5, 38.22], ["p g", "الأفلاج", 22.29, 46.72], ["p g g2", "المهد", 23.5, 40.88],
    ["p g g2", "ضرية", 24.72, 42.93], ["p g", "محايل", 18.55, 42.05], ["p g", "ضباء", 27.35, 35.69], ["p g g2", "الدائر", 17.34, 43.13],
    ["p g g2", "فيفاء", 17.26, 43.11], ["p g g2", "قلوة", 19.94, 41.25], ["p g g2", "هروب", 17.44, 42.89],
  ];
  window.SWRF_CITIES = NAMES.filter(([k]) => k[0] === "p").map(([, t, la, lo]) => [t, la, lo]);   // for the home page
  const names = L.layerGroup(NAMES.map(([k, t, la, lo]) => L.marker([la, lo], { pane: "labels", interactive: false, keyboard: false,
    icon: L.divIcon({ className: "map-name map-name-" + k.split(" ")[0] + " " + k.split(" ").slice(1).join(" "), html: `<span>${t}</span>`, iconSize: [0, 0] }) })));
  // the light map of the teaching video (Fahad, 30 Dec 2026): cream land, pale sea and a thin grey coast, drawn by the
  // page from Natural Earth (land.json: 1:10m around Arabia, 1:50m elsewhere), so it needs no tile service. The same place names as the dark map, in dark ink (Fahad, same day)
  const PAPER = { land: "#f1ebdf", sea: "#d3e1e6", line: "#77807f", rings: null, p: null };
  const paperRings = () => PAPER.p || (PAPER.p = fetch("land.json?v=1").then((r) => { if (!r.ok) throw new Error("land " + r.status); return r.json(); }).then((j) => {
    const [w, s, e, n] = j.box, R = Math.PI / 180, out = [];
    for (const [near, g] of [[false, j.far], [true, j.near]]) for (const q of g.r) {
      const m = q.length / 2, X = new Float64Array(m), Y = new Float64Array(m), cut = new Uint8Array(m);
      const bb = [9, 9, -9, -9]; let x = 0, y = 0;
      for (let i = 0; i < m; i++) {
        x += q[2 * i]; y += q[2 * i + 1];
        const lo = x / g.k, la = Math.max(-85.05, Math.min(85.05, y / g.k));
        // points on the frame between the two sources and on the date line: filled, never outlined
        cut[i] = (Math.abs(lo - w) < .03 ? 1 : 0) | (Math.abs(lo - e) < .03 ? 2 : 0) | (Math.abs(la - s) < .03 ? 4 : 0) | (Math.abs(la - n) < .03 ? 8 : 0) | (Math.abs(lo) > 179.9 ? 16 : 0) | (la < -85 ? 32 : 0);
        X[i] = lo / 360 + .5; Y[i] = .5 - Math.log(Math.tan(Math.PI / 4 + la * R / 2)) / (2 * Math.PI);
        bb[0] = Math.min(bb[0], X[i]); bb[1] = Math.min(bb[1], Y[i]); bb[2] = Math.max(bb[2], X[i]); bb[3] = Math.max(bb[3], Y[i]);
      }
      out.push({ near, X, Y, cut, bb });
    }
    PAPER.rings = out;
  }).catch((e) => { PAPER.p = null; throw e; }));
  const PaperTiles = L.GridLayer.extend({
    createTile(c, done) {
      const sz = this.getTileSize().x, d = Math.min(3, window.devicePixelRatio || 1), cv = document.createElement("canvas");
      cv.width = cv.height = Math.round(sz * d);
      const cx = cv.getContext("2d");
      cx.fillStyle = PAPER.sea; cx.fillRect(0, 0, cv.width, cv.height);
      paperRings().then(() => {
        const n = 2 ** c.z, k = cv.width * n, ox = (((c.x % n) + n) % n) * cv.width, oy = c.y * cv.width, pad = 3 / k;
        const x0 = ox / k - pad, y0 = oy / k - pad, x1 = (ox + cv.width) / k + pad, y1 = (oy + cv.width) / k + pad;
        for (const near of [false, true]) {   // one path per source, even-odd, so the lakes stay water
          const fill = new Path2D(), line = new Path2D();
          for (const r of PAPER.rings) {
            if (r.near !== near || r.bb[0] > x1 || r.bb[2] < x0 || r.bb[1] > y1 || r.bb[3] < y0) continue;
            const m = r.X.length;
            for (let i = 0; i < m; i++) { const X = r.X[i] * k - ox, Y = r.Y[i] * k - oy; if (i) fill.lineTo(X, Y); else fill.moveTo(X, Y); }
            fill.closePath();
            for (let i = 0; i < m; i++) {
              const j = (i + 1) % m;
              if ((r.cut[i] & r.cut[j]) || Math.max(r.X[i], r.X[j]) < x0 || Math.min(r.X[i], r.X[j]) > x1 || Math.max(r.Y[i], r.Y[j]) < y0 || Math.min(r.Y[i], r.Y[j]) > y1) continue;
              line.moveTo(r.X[i] * k - ox, r.Y[i] * k - oy); line.lineTo(r.X[j] * k - ox, r.Y[j] * k - oy);
            }
          }
          cx.fillStyle = PAPER.land; cx.fill(fill, "evenodd");
          cx.strokeStyle = PAPER.line; cx.lineWidth = 0.9 * d; cx.lineCap = "round"; cx.stroke(line);
        }
        done(null, cv);
      }).catch((e) => done(e, cv));
      return cv;
    },
  });
  const paper = new PaperTiles({ maxZoom: 19, className: "paper-base", attribution: "Natural Earth" });
  const bases = { "تضاريس (صور فضائية)": sat, "داكنة": dark, "فاتحة": paper };   // the old tile «فاتحة» and «تفصيلية» left the menu 11 Dec 2026 (Fahad); light, osm kept
  const DARK_BASES = new Set(["داكنة"]);
  const baseKey = bases[store.get("base3")] ? store.get("base3") : "تضاريس (صور فضائية)";
  bases[baseKey].addTo(map);
  if (store.get("shade") === "1") shade.addTo(map);
  if (store.get("labels") !== "0") names.addTo(map);
  // boundaries of the Kingdom's 13 regions (Natural Earth), above the model colours and below the lightning
  map.createPane("regions"); map.getPane("regions").style.zIndex = 630; map.getPane("regions").style.pointerEvents = "none";
  const regionStyle = (f) => {
    const darkMap = !document.body.classList.contains("light-map");
    if (document.body.classList.contains("paper-map")) return f && (f.properties.k === "border" || f.properties.k === "country")
      ? { color: "#59635f", weight: 1.1, opacity: 1, fill: false, interactive: false }
      : { color: "#68726f", weight: 0.9, opacity: 0.9, dashArray: "4 4", fill: false, interactive: false };
    const col = darkMap ? "rgba(235,238,242,0.62)" : "rgba(14,16,20,0.78)";
    return f && (f.properties.k === "border" || f.properties.k === "country") ? { color: col, weight: 1.2, opacity: 1, fill: false, interactive: false }
      : { color: col, weight: 0.8, opacity: 0.8, dashArray: "4 4", fill: false, interactive: false };
  };
  const regions = L.geoJSON(null, { pane: "regions", style: regionStyle, interactive: false });
  if (store.get("regions") !== "0") regions.addTo(map);
  fetch("sa_regions.json?v=1").then((r) => r.json()).then((g) => regions.addData(g)).catch(() => {});
  // the other countries' borders (Natural Earth 1:50m, the Saudi point of view)
  fetch("borders.json?v=1").then((r) => r.json()).then((g) => regions.addData(g)).catch(() => {});
  // the basemap / overlay choices live inside the map options panel (Fahad 18 Nov 2026), not on the map's left
  const layersCtl = L.control.layers(bases, { "الحدود": regions, "ظلال التضاريس": shade, "الأسماء": names }, { position: "topleft", collapsed: false }).addTo(map);
  $("mmBase").appendChild(layersCtl.getContainer());
  const setMapKind = (name) => {
    document.body.classList.toggle("light-map", !DARK_BASES.has(name));
    document.body.classList.toggle("sat-map", name === "تضاريس (صور فضائية)");
    document.body.classList.toggle("paper-map", name === "فاتحة");
  };
  map.on("baselayerchange", (e) => { store.set("base3", e.name); setMapKind(e.name); regions.setStyle(regionStyle); });
  setMapKind(baseKey);
  const nameZoom = () => { const z = map.getZoom(), c = map.getContainer().classList; c.toggle("z-lt6", z < 6); c.toggle("z-lt65", z < 6.5); c.toggle("z-lt75", z < 7.5); c.toggle("z-ge8", z >= 8); };
  // a governorate name that would sit on another name is left out at that zoom: main cities first, then the larger governorates
  const nameRank = (k) => (k.includes("g2") ? 2 : k.includes(" g") ? 1 : 0);
  const nameOrder = names.getLayers().map((m, i) => [m, NAMES[i][0]]).filter(([, k]) => k.startsWith("p")).sort((a, b) => nameRank(a[1]) - nameRank(b[1]));
  function declutter() {
    const placed = [];
    for (const [m, k] of nameOrder) {
      const el = m.getElement(); if (!el) continue;
      el.classList.remove("hid");
      const sp = el.firstChild; if (!sp || !sp.offsetParent) continue;
      const r = sp.getBoundingClientRect();
      const hit = placed.some((q) => r.left < q.right + 3 && r.right > q.left - 3 && r.top < q.bottom + 1 && r.bottom > q.top - 1);
      if (hit && nameRank(k)) el.classList.add("hid"); else placed.push(r);
    }
  }
  // Towns, villages and hamlets (OpenStreetMap, Arabic names, about 10 000), drawn on one canvas under the main names and
  // revealed with zoom: towns from 7, villages from 8.25, hamlets from 9.5, districts from 10.5; a name that would touch
  // another is left out (Fahad 18 Nov 2026)
  const PLACE_ZOOM = [7, 8.25, 9.5, 10.5];
  const PlaceNames = L.Layer.extend({
    onAdd(m) {
      this._c = L.DomUtil.create("canvas", "leaflet-zoom-hide place-canvas");
      m.getPane("labels").appendChild(this._c);
      m.on("moveend zoomend resize", this.redraw, this);
      this.redraw();
    },
    onRemove(m) { m.off("moveend zoomend resize", this.redraw, this); L.DomUtil.remove(this._c); },
    getAttribution() { return "© OSM"; },
    redraw() {
      const m = this._map; if (!m) return;
      const z = m.getZoom(), size = m.getSize(), dpr = window.devicePixelRatio || 1, c = this._c;
      c.width = size.x * dpr; c.height = size.y * dpr; c.style.width = size.x + "px"; c.style.height = size.y + "px";
      L.DomUtil.setPosition(c, m.containerPointToLayerPoint([0, 0]));
      const cx = c.getContext("2d"); cx.setTransform(dpr, 0, 0, dpr, 0, 0); cx.clearRect(0, 0, size.x, size.y);
      if (z < PLACE_ZOOM[0] || (document.body.classList.contains("light-map") && !document.body.classList.contains("sat-map") && !document.body.classList.contains("paper-map"))) return;
      if (!this._p) {
        if (!this._loading) this._loading = fetch("places.json?v=1").then((r) => r.json()).then((j) => { this._p = j.p; this.redraw(); }).catch(() => {});
        return;
      }
      // the main names already on the map keep their place
      const box = m.getContainer().getBoundingClientRect(), placed = [];
      m.getContainer().querySelectorAll(".map-name:not(.hid) span").forEach((sp) => {
        if (!sp.offsetParent) return;
        const r = sp.getBoundingClientRect();
        placed.push([r.left - box.left, r.top - box.top, r.right - box.left, r.bottom - box.top]);
      });
      const fam = getComputedStyle(document.body).fontFamily;
      const b = m.getBounds().pad(0.05);
      cx.textAlign = "right"; cx.textBaseline = "middle"; cx.direction = "rtl"; cx.lineJoin = "round";
      let shown = 0;
      for (const [n, la, lo, t] of this._p) {
        if (z < PLACE_ZOOM[t] || !b.contains([la, lo])) continue;
        const pt = m.latLngToContainerPoint([la, lo]), fs = t === 0 ? 11 : 10.5;
        cx.font = `400 ${fs}px ${fam}`;   // soft like the main names (Taif): regular weight, blurred halo, no outline
        const w = cx.measureText(n).width, r = [pt.x - w - 8, pt.y - fs * 0.7, pt.x + 3, pt.y + fs * 0.7];
        if (placed.some((q) => r[0] < q[2] + 3 && r[2] > q[0] - 3 && r[1] < q[3] + 1 && r[3] > q[1] - 1)) continue;
        placed.push(r);
        const ink = document.body.classList.contains("paper-map");   // dark ink and a cream halo on the light map
        cx.shadowColor = ink ? "rgba(250,246,237,.95)" : "rgba(0,0,0,.85)"; cx.shadowBlur = 3;
        cx.fillStyle = ink ? "#1d2c33" : "#fff"; cx.beginPath(); cx.arc(pt.x, pt.y, t === 0 ? 2 : 1.5, 0, 2 * Math.PI); cx.fill();
        cx.fillStyle = ink ? (t < 2 ? "rgba(29,44,51,.95)" : "rgba(29,44,51,.8)") : t === 0 ? "rgba(255,255,255,.92)" : t === 1 ? "rgba(255,255,255,.85)" : "rgba(236,240,245,.75)";
        cx.fillText(n, pt.x - 5, pt.y);
        cx.shadowBlur = 0;
        if (++shown > 600) break;
      }
    },
  });
  const places = new PlaceNames();
  names.addLayer(places);   // shown and hidden with the «الأسماء» choice
  map.on("baselayerchange", () => places.redraw());
  map.on("zoomend", nameZoom); nameZoom();
  map.on("zoomend overlayadd", () => requestAnimationFrame(() => { declutter(); places.redraw(); }));
  if (document.fonts) document.fonts.ready.then(() => requestAnimationFrame(declutter)); else setTimeout(declutter, 1000);
  map.on("overlayadd overlayremove", (e) => {
    const on = e.type === "overlayadd" ? "1" : "0";
    if (e.layer === shade) store.set("shade", on);
    if (e.layer === names) store.set("labels", on);
    if (e.layer === regions) store.set("regions", on);
  });
  // the folded colour key: a very small strip under the layers box; a tap opens the full key at the bottom
  const MiniLg = L.Control.extend({
    onAdd() {
      const d = L.DomUtil.create("div", "leaflet-control lg-mini-ctl");
      d.innerHTML = `<button type="button" id="lgMini" class="lg-mini" aria-label="مفتاح الألوان"></button>`;
      L.DomEvent.disableClickPropagation(d);
      return d;
    },
  });
  const miniCtl = new MiniLg({ position: "topleft" }).addTo(map);
  // the folded colour key sits at the bottom, just above the time bar (Fahad 18 Nov 2026)
  $("legend").parentNode.insertBefore(miniCtl.getContainer(), $("legend"));
  L.control.zoom({ position: "topleft" }).addTo(map);
  // "my location": a small button under the zoom buttons; a blue dot (with its accuracy ring) that follows the phone (Fahad 18 Nov 2026)
  map.createPane("me"); map.getPane("me").style.zIndex = 660; map.getPane("me").style.pointerEvents = "none";
  const ME = { dot: null, ring: null, watch: null, first: true };
  function meShow(pos) {
    const ll = [pos.coords.latitude, pos.coords.longitude], acc = Math.min(pos.coords.accuracy || 0, 5000);
    if (!ME.dot) {
      ME.ring = L.circle(ll, { radius: acc, pane: "me", color: "#4a86f5", weight: 1, opacity: 0.5, fillColor: "#4a86f5", fillOpacity: 0.12, interactive: false }).addTo(map);
      ME.dot = L.circleMarker(ll, { radius: 7, pane: "me", color: "#fff", weight: 2.5, fillColor: "#2f6ff0", fillOpacity: 1, interactive: false }).addTo(map);
    } else { ME.dot.setLatLng(ll); ME.ring.setLatLng(ll).setRadius(acc); }
    if (ME.first) { ME.first = false; map.flyTo(ll, Math.max(map.getZoom(), 9), { duration: 0.8 }); }
  }
  const Locate = L.Control.extend({
    onAdd() {
      const d = L.DomUtil.create("div", "leaflet-bar leaflet-control me-ctl");
      d.innerHTML = `<a href="#" role="button" id="meBtn" aria-label="موقعي" title="موقعي"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/><circle cx="12" cy="12" r="8"/></svg></a>`;
      L.DomEvent.disableClickPropagation(d);
      d.firstChild.addEventListener("click", (e) => {
        e.preventDefault();
        if (!navigator.geolocation) return;
        const btn = $("meBtn");
        if (ME.dot) { map.flyTo(ME.dot.getLatLng(), Math.max(map.getZoom(), 9), { duration: 0.8 }); return; }
        btn.classList.add("busy");
        ME.watch = navigator.geolocation.watchPosition((pos) => { btn.classList.remove("busy"); btn.classList.add("on"); meShow(pos); },
          () => { btn.classList.remove("busy"); if (ME.watch != null) { navigator.geolocation.clearWatch(ME.watch); ME.watch = null; } ME.first = true; },
          { enableHighAccuracy: true, maximumAge: 30000, timeout: 20000 });
      });
      return d;
    },
  });
  new Locate({ position: "topleft" }).addTo(map);
  map.attributionControl.setPrefix(false);
  map.on("zoomend", () => map.getContainer().classList.toggle("hide-labels", map.getZoom() < 7));

  function urlFor(dom, f) {
    const d = S.man.domains[dom];
    if (!d || !f) return null;
    if (d.products && !d.products.includes(S.prod)) return null;
    if (f.single) { if (!d[S.prod]) return null; }
    else if (f.date) { if (!(d.days || []).some((x) => x.date === f.date)) return null; }
    else if (!(d.hours || []).includes(f.h)) return null;
    const name = f.single ? "main" : f.date ? f.date : String(f.h).padStart(3, "0");
    return `${base(d)}runs/${S.run}/${dom}/${S.prod}/${name}.png`;
  }
  // the members of the Kingdom view that hold the WHOLE window of this frame (29 Nov 2026, Fahad: «التراكمي الأوروبي…
  // مقصوص غير مندمج»): while the regional grids are still running, their 12-to-12 total covers fewer hours than the
  // finished western grid, and blending a 24 h total beside a 12 h one cut the rain field along the grid edges.
  // A grid joins the picture only when its window is as long as the longest one; the label says the rest is coming.
  function memberItems(f) {
    const d = S.man && S.man.domains[S.dom];
    if (!d || !d.members || !f) return { items: [], late: 0 };
    const ms = d.members.map((m) => S.man.domains[m]);
    const span = (x) => (f.single ? (x[S.prod] ? x[S.prod].to - x[S.prod].from : -1)
      : f.date ? (((x.days || []).find((y) => y.date === f.date) || {}).hours ?? -1) : 0);
    const full = Math.max(...ms.map(span));
    const items = [];
    let late = 0;
    d.members.forEach((m, k) => {
      const url = urlFor(m, f);
      if (!url) { if (!ms[k].products || ms[k].products.includes(S.prod)) late++; return; }
      if (span(ms[k]) < full) { late++; return; }
      items.push({ id: m, url, bounds: ms[k].bounds });
    });
    const bg = d.bg;
    if (bg && items.length) {   // the 9 km Kingdom run, only when its window is exactly the 3 km one (a finished 24 h total beside 3 km totals still running would mix windows)
      const okB = (!bg.products || bg.products.includes(S.prod)) && (f.single ? bg[S.prod] && span(bg) === full
        : f.date ? span(bg) === full : (bg.hours || []).includes(f.h));
      const name = f.single ? "main" : f.date ? f.date : String(f.h).padStart(3, "0");
      if (okB) items.push({ id: "bg", url: `${bg.base}runs/${S.run}/sa/${S.prod}/${name}.png`, bounds: bg.bounds, bg: true });
    }
    return { items, late };
  }
  function frameURL(i) {
    const f = S.frames[i], d = S.man && S.man.domains[S.dom];
    if (!f || !d) return null;
    if (d.members) return null;
    const name = f.single ? "main" : DAILY.includes(S.prod) ? f.date : String(f.h).padStart(3, "0");
    return `${base(d)}runs/${S.run}/${S.dom}/${S.prod}/${name}.png`;
  }

  const cache = new Map();
  function preload(i) {
    if (S.prod === "svr") { const j = SVR().j, x = j && S.frames[i] && j.days[S.frames[i].svr]; if (x) loadImg(svrURL(x)); return; }
    const d = S.man && S.man.domains[S.dom];
    const mi = d && d.members ? memberItems(S.frames[i]).items : null;
    const us = mi ? mi.map((x) => x.url) : [frameURL(i)];
    for (const u of us) if (u) loadImg(u);
    if (cache.size > 240) cache.delete(cache.keys().next().value);
    if (mi && mi.length) mosaicURL(mi).catch(() => null);
  }

  // two image layers that cross-fade, so playback looks continuous
  const fade = { layers: [], front: 0, token: 0 };
  function overlayTo(url, bounds) {
    const b = L.latLngBounds(bounds);
    if (!fade.layers.length) {
      for (let k = 0; k < 2; k++) {
        const lay = L.imageOverlay(url, b, { interactive: false, zIndex: 300, opacity: k === 0 ? 1 : 0, className: "wx-layer" }).addTo(map);
        fade.layers.push(lay);
      }
      return;
    }
    const tok = ++fade.token;
    const back = fade.layers[1 - fade.front], front = fade.layers[fade.front];
    back.setBounds(b);
    const img = new Image();
    // the new picture fades in ON TOP of the old one, and the old one leaves only once the new one covers it: the two
    // never sit at half strength together, so playback no longer dims and flickers between frames (Fahad 29 Nov 2026:
    // «لا توجد نعومة وسلاسة بالحركة»)
    img.onload = img.onerror = () => {
      if (tok !== fade.token) return;
      back.setUrl(url);
      back.setZIndex(301); front.setZIndex(300);
      back.setOpacity(1);
      fade.front = 1 - fade.front;
      setTimeout(() => { if (fade.layers.includes(front) && fade.layers[fade.front] !== front) front.setOpacity(0); }, 280);
    };
    img.src = url;
  }
  function clearOverlay() { fade.layers.forEach((l) => map.removeLayer(l)); fade.layers = []; fade.front = 0; clearMulti(); }
  // the combined 3 km view: one image per regional grid, each swapped when its new image has loaded
  const multi = new Map();
  function clearMulti() { multi.forEach((l) => map.removeLayer(l)); multi.clear(); }
  function overlayMany(items) {
    fade.layers.forEach((l) => map.removeLayer(l)); fade.layers = []; fade.front = 0;
    const keep = new Set(items.map((x) => x.id));
    multi.forEach((l, id) => { if (!keep.has(id)) { map.removeLayer(l); multi.delete(id); } });
    items.forEach(({ id, url, bounds }, k) => {
      let lay = multi.get(id);
      if (!url) { if (lay) lay.setOpacity(0); return; }
      if (!lay) {
        lay = L.imageOverlay(url, L.latLngBounds(bounds), { interactive: false, zIndex: 300 + k, opacity: 1, className: "wx-layer" }).addTo(map);
        multi.set(id, lay); return;
      }
      const img = new Image();
      img.onload = img.onerror = () => { lay.setUrl(url); lay.setBounds(L.latLngBounds(bounds)); lay.setOpacity(1); };
      img.src = url;
    });
  }

  // The Kingdom at 3 km as one seamless picture (16 Nov 2026, after Fahad found the humidity and instability maps
  // boxy): every grid's map is blended into one canvas, each pixel weighted by how far it lies inside its own grid
  // (the grid's boundary zone is left out, then the weight rises over ~40 km). Where grids overlap their colours are
  // averaged, so no seam; where only one grid reaches, its edge fades out instead of ending in a hard box.
  const MOS = { geos: new Map(), urls: new Map(), token: 0 };
  const MOS_SKIP = 5, MOS_RAMP = 14, MOS_STEP = 0.018;   // grid cells left out and of the fade; mosaic pixel (deg)
  const mercY = (lat) => Math.log(Math.tan(Math.PI / 4 + lat * Math.PI / 360));
  const invMercY = (y) => (2 * Math.atan(Math.exp(y)) - Math.PI / 2) * 180 / Math.PI;
  const domOf = (id) => (id === "bg" ? S.man.domains.k3 && S.man.domains.k3.bg : S.man.domains[id]);
  function mosaicGeo(allIds) {
    const key = S.run + MODEL + allIds.join();
    if (MOS.geos.has(key)) return MOS.geos.get(key);
    const ids = allIds.filter((id) => id !== "bg");
    const ds = ids.map(domOf), bgd = allIds.includes("bg") ? domOf("bg") : null;
    const okd = (d) => d && d.bounds && d.points && d.points.x00 != null && (d.proj || S.man.proj);
    if (!ds.length || ds.some((d) => !okd(d)) || (bgd && !okd(bgd))) return null;
    const ext = bgd ? [...ds, bgd] : ds;
    const s = Math.min(...ext.map((d) => d.bounds[0][0])), w = Math.min(...ext.map((d) => d.bounds[0][1]));
    const n = Math.max(...ext.map((d) => d.bounds[1][0])), e = Math.max(...ext.map((d) => d.bounds[1][1]));
    const ys = mercY(s), yn = mercY(n);
    const W = Math.ceil((e - w) / MOS_STEP), H = Math.ceil((yn - ys) / (MOS_STEP * Math.PI / 180));
    const px = (lon) => (lon - w) / (e - w) * W, py = (lat) => (yn - mercY(lat)) / (yn - ys) * H;
    const doms = ds.map((d, k) => {
      const P = d.points, pr = d.proj || S.man.proj;
      const fx0 = px(d.bounds[0][1]), fx1 = px(d.bounds[1][1]), fy0 = py(d.bounds[1][0]), fy1 = py(d.bounds[0][0]);
      const x0 = Math.max(0, Math.floor(fx0)), x1 = Math.min(W, Math.ceil(fx1)), y0 = Math.max(0, Math.floor(fy0)), y1 = Math.min(H, Math.ceil(fy1));
      const rw = x1 - x0, rh = y1 - y0, wt = new Float32Array(rw * rh);
      for (let y = 0; y < rh; y++) {
        const lat = invMercY(yn - (y0 + y + 0.5) / H * (yn - ys));
        for (let x = 0; x < rw; x++) {
          const lon = w + (x0 + x + 0.5) / W * (e - w);
          const [X, Y] = lccForward(pr, lon, lat);
          const i = (X - P.x00) / P.dx, j = (Y - P.y00) / P.dx;
          const edge = Math.min(i, P.nx - 1 - i, j, P.ny - 1 - j);
          // blend weight: tiny at the grid's edge, full ~40 km inside; zero outside the grid
          wt[y * rw + x] = edge < 1 ? 0 : 0.03 + 0.97 * Math.max(0, Math.min(1, (edge - MOS_SKIP) / MOS_RAMP));
        }
      }
      return { id: ids[k], fx0, fy0, fw: fx1 - fx0, fh: fy1 - fy0, x0, y0, rw, rh, wt };
    });
    // fade only at the outer edge of all the grids together (not where two grids meet): distance to the nearest
    // uncovered pixel (two-pass chamfer), in grid cells of 3 km
    // narrow gaps where two grids do not quite meet are closed (dilate then erode by ~16 km) and later filled from
    // their neighbours, so they neither show as a line nor start a fade
    const cov = new Uint8Array(W * H);
    doms.forEach((g) => { for (let y = 0; y < g.rh; y++) for (let x = 0; x < g.rw; x++) if (g.wt[y * g.rw + x] > 0) cov[(g.y0 + y) * W + g.x0 + x] = 1; });
    const morph = (src, r, grow) => {   // square max (grow) or min filter, separable
      const a = new Uint8Array(W * H), b = new Uint8Array(W * H);
      for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
        let v = grow ? 0 : 1;
        for (let k = Math.max(0, x - r); k <= Math.min(W - 1, x + r); k++) { const q = src[y * W + k]; if (grow ? q : !q) { v = grow ? 1 : 0; break; } }
        a[y * W + x] = v;
      }
      for (let x = 0; x < W; x++) for (let y = 0; y < H; y++) {
        let v = grow ? 0 : 1;
        for (let k = Math.max(0, y - r); k <= Math.min(H - 1, y + r); k++) { const q = a[k * W + x]; if (grow ? q : !q) { v = grow ? 1 : 0; break; } }
        b[y * W + x] = v;
      }
      return b;
    };
    const R8 = 8, closed = morph(morph(cov, R8, true), R8, false);
    const gaps = [];
    for (let p = 0; p < W * H; p++) { if (cov[p]) closed[p] = 1; else if (closed[p]) gaps.push(p); }
    const dist = new Float32Array(W * H);
    for (let p = 0; p < W * H; p++) if (closed[p]) dist[p] = 1e9;
    const D1 = 1, D2 = Math.SQRT2;
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const p = y * W + x; if (!dist[p]) continue;
      let v = dist[p];
      v = Math.min(v, x > 0 ? dist[p - 1] + D1 : 0, y > 0 ? dist[p - W] + D1 : 0, x > 0 && y > 0 ? dist[p - W - 1] + D2 : 0, x < W - 1 && y > 0 ? dist[p - W + 1] + D2 : 0);
      dist[p] = v;
    }
    for (let y = H - 1; y >= 0; y--) for (let x = W - 1; x >= 0; x--) {
      const p = y * W + x; if (!dist[p]) continue;
      let v = dist[p];
      v = Math.min(v, x < W - 1 ? dist[p + 1] + D1 : 0, y < H - 1 ? dist[p + W] + D1 : 0, x < W - 1 && y < H - 1 ? dist[p + W + 1] + D2 : 0, x > 0 && y < H - 1 ? dist[p + W - 1] + D2 : 0);
      dist[p] = v;
    }
    const cell = MOS_STEP * 111.32 * Math.cos(((s + n) / 2) * Math.PI / 180) / 3;   // mosaic pixel in 3 km cells
    const fade = new Float32Array(W * H);
    // the outer fade is long and soft (29 Nov 2026, Fahad: «لم تصلح القص»): a ramp of ~50 km still read as a cut line where a
    // grid ends (north of Kuwait, or beside a grid that has not finished yet); now it dissolves over ~130 km with a smoothstep
    const FADE_KM = 130;
    // 2 Dec 2026 (Fahad: «البحر الأحمر والخليج العربي مطموس»): the long ramp is only for MIXING into the 9 km run; the
    // see-through fade at the outer edge (used where no 9 km picture lies under) is short, so the seas near the grids'
    // edges keep their real colours instead of being washed out over 130 km
    const fadeA = new Float32Array(W * H), FADE_A_KM = 35;
    for (let p = 0; p < W * H; p++) {
      const km = dist[p] * cell * 3 - 6;
      let t = Math.max(0, Math.min(1, km / FADE_KM)); fade[p] = t * t * (3 - 2 * t);
      t = Math.max(0, Math.min(1, km / FADE_A_KM)); fadeA[p] = t * t * (3 - 2 * t);
    }
    // Seams (29 Nov 2026, Fahad: «مقصوص غير مندمج»): where one grid ends INSIDE another (not at the outer edge of all
    // of them). The grids overlap by only ~15 km, and next to its own boundary a grid has not spun its rain up yet, so two
    // grids can disagree completely across that line (west grid wet, centre grid dry): the 15 km blend still showed a
    // straight cut. Near a seam the picture is therefore eased towards a wide average, fully on the seam and fading out
    // ~55 km from it, so a disagreement becomes a soft ramp instead of a line.
    const seam = new Float32Array(W * H).fill(1e9);
    let nSeam = 0;
    doms.forEach((g) => {
      for (let y = 0; y < g.rh; y++) for (let x = 0; x < g.rw; x++) {
        const q = y * g.rw + x;
        if (!(g.wt[q] > 0)) continue;
        const out = (xx, yy) => xx < 0 || yy < 0 || xx >= g.rw || yy >= g.rh || !(g.wt[yy * g.rw + xx] > 0);
        if (!(out(x - 1, y) || out(x + 1, y) || out(x, y - 1) || out(x, y + 1))) continue;
        const p = (g.y0 + y) * W + g.x0 + x;
        if (dist[p] * cell > MOS_SKIP + MOS_RAMP) { seam[p] = 0; nSeam++; }   // inside the others' cover: a seam
      }
    });
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const p = y * W + x; let v = seam[p];
      if (x > 0) v = Math.min(v, seam[p - 1] + 1); if (y > 0) v = Math.min(v, seam[p - W] + 1);
      if (x > 0 && y > 0) v = Math.min(v, seam[p - W - 1] + D2); if (x < W - 1 && y > 0) v = Math.min(v, seam[p - W + 1] + D2);
      seam[p] = v;
    }
    for (let y = H - 1; y >= 0; y--) for (let x = W - 1; x >= 0; x--) {
      const p = y * W + x; let v = seam[p];
      if (x < W - 1) v = Math.min(v, seam[p + 1] + 1); if (y < H - 1) v = Math.min(v, seam[p + W] + 1);
      if (x < W - 1 && y < H - 1) v = Math.min(v, seam[p + W + 1] + D2); if (x > 0 && y < H - 1) v = Math.min(v, seam[p + W - 1] + D2);
      seam[p] = v;
    }
    const SEAM_KM = 55, pxKm = cell * 3;
    for (let p = 0; p < W * H; p++) { const t = Math.max(0, 1 - seam[p] * pxKm / SEAM_KM); seam[p] = t * t * (3 - 2 * t); }
    // the 9 km Kingdom run under the 3 km grids (2 Dec 2026, Fahad: «والي خارج حدود السعودية خلها تكتمل ايضا»): it fills
    // the seas, the neighbours and any 3 km grid not finished yet; the 3 km picture fades into it over the outer ramp
    let bg = null;
    if (bgd) {
      const P = bgd.points, pr = bgd.proj || S.man.proj;
      const fx0 = px(bgd.bounds[0][1]), fx1 = px(bgd.bounds[1][1]), fy0 = py(bgd.bounds[1][0]), fy1 = py(bgd.bounds[0][0]);
      const x0 = Math.max(0, Math.floor(fx0)), x1 = Math.min(W, Math.ceil(fx1)), y0 = Math.max(0, Math.floor(fy0)), y1 = Math.min(H, Math.ceil(fy1));
      const rw = x1 - x0, rh = y1 - y0, wt = new Float32Array(rw * rh);
      for (let y = 0; y < rh; y++) {
        const lat = invMercY(yn - (y0 + y + 0.5) / H * (yn - ys));
        for (let x = 0; x < rw; x++) {
          const lon = w + (x0 + x + 0.5) / W * (e - w);
          const [X, Y] = lccForward(pr, lon, lat);
          const i = (X - P.x00) / P.dx, j = (Y - P.y00) / P.dx;
          const edge = Math.min(i, P.nx - 1 - i, j, P.ny - 1 - j);   // in 9 km cells: fade over the outer ~10 cells
          const t = Math.max(0, Math.min(1, (edge - 1) / 10));
          wt[y * rw + x] = edge < 1 ? 0 : t * t * (3 - 2 * t);
        }
      }
      bg = { fx0, fy0, fw: fx1 - fx0, fh: fy1 - fy0, x0, y0, rw, rh, wt };
    }
    const geo = { key, W, H, bounds: [[s, w], [n, e]], doms, fade, fadeA, gaps: Int32Array.from(gaps), seam: nSeam ? seam : null,
      seamR: Math.max(2, Math.round(14 / pxKm)), bg };
    if (MOS.geos.size >= 4) MOS.geos.delete(MOS.geos.keys().next().value);
    MOS.geos.set(key, geo);
    return geo;
  }
  // Smooth palettes of the 700 hPa humidity and instability maps (the same stops as server/post/products.py since
  // the 16 Nov 12Z run). Runs drawn before that carry 10 % / banded colours: the page decodes each band back to a
  // value, blends and smooths the values, and paints them with these palettes, so every run looks the same.
  const NEWPAL = {
    rh700: { tf: "lin", stops: [[40, "#a6e39a", 0], [50, "#7fd36f", 120], [60, "#4fc052", 170], [70, "#25a843", 205], [80, "#138c39", 225], [90, "#086e2e", 238], [100, "#044a1f", 245]] },
    cape: { tf: "sqrt", stops: [[100, "#ffe680", 0], [250, "#ffd75a", 110], [500, "#ffbb38", 160], [1000, "#ff8a1c", 195], [1500, "#f2551c", 215], [2000, "#d62b3e", 228], [2500, "#b3187a", 236], [3000, "#7f22aa", 242], [4000, "#4c1a86", 248]] },
  };
  // the rain maps in the colours of the teaching video (Fahad, 30 Dec 2026): light greens, blue, sand, coral, then
  // wine for the extreme amounts. The steps in mm are unchanged (server/post/products.py RAIN and RAINACC); runs drawn
  // in the older colours are read back with their own scale (srcLegend) and painted with this one.
  const RAINPAL = [["#bfe3dc", 160], ["#9ddccf", 205], ["#6cc8ba", 225], ["#38a9a3", 235], ["#1f7a91", 242],
    ["#eca67c", 248], ["#fa765a", 252], ["#d8433f", 255], ["#9c2748", 255], ["#5d1a3f", 255]];
  const tfv = (v, tf) => (tf === "sqrt" ? Math.sqrt(Math.max(v, 0)) : v);
  function newLegend(k) {
    const P = NEWPAL[k], t0 = tfv(P.stops[0][0], P.tf), t1 = tfv(P.stops[P.stops.length - 1][0], P.tf);
    return { tf: P.tf, vmin: P.stops[0][0], vmax: P.stops[P.stops.length - 1][0],
      stops: P.stops.map(([v, c, a]) => ({ p: +((tfv(v, P.tf) - t0) / (t1 - t0)).toFixed(4), v, c, a })) };
  }
  function palLUT(k) {   // 256 colours along the new palette, for painting values
    const P = NEWPAL[k], st = P.stops, t0 = tfv(st[0][0], P.tf), t1 = tfv(st[st.length - 1][0], P.tf);
    const hex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
    const lut = new Uint8ClampedArray(256 * 4);
    for (let i = 0; i < 256; i++) {
      const t = t0 + (t1 - t0) * i / 255;
      let k2 = 0; while (k2 < st.length - 2 && tfv(st[k2 + 1][0], P.tf) < t) k2++;
      const ta = tfv(st[k2][0], P.tf), tb = tfv(st[k2 + 1][0], P.tf), f = Math.max(0, Math.min(1, (t - ta) / (tb - ta)));
      const ca = hex(st[k2][1]), cb = hex(st[k2 + 1][1]);
      for (let c = 0; c < 3; c++) lut[i * 4 + c] = ca[c] + f * (cb[c] - ca[c]);
      lut[i * 4 + 3] = st[k2][2] + f * (st[k2 + 1][2] - st[k2][2]);
    }
    return { lut, t0, t1, tf: P.tf, vmin: st[0][0] };
  }
  function loadImg(u) {
    // read with CORS under its own address, so a copy cached earlier without CORS can never taint the canvas
    let im = cache.get(u);
    if (!im) { im = new Image(); im.crossOrigin = "anonymous"; im.src = u + (u.includes("?") ? "&" : "?") + "c=1"; cache.set(u, im); }
    if (im.complete && im.naturalWidth) return Promise.resolve(im);
    return new Promise((ok) => { im.addEventListener("load", () => ok(im)); im.addEventListener("error", () => ok(null)); if (im.complete) ok(im.naturalWidth ? im : null); });
  }
  function paintValues(geo, imgs, lg, prod, tmp, tc) {
    const { W, H } = geo, N = W * H, st = lg.stops;
    const cols = st.map((x) => [1, 3, 5].map((i) => parseInt(x.c.slice(i, i + 2), 16)));
    const mid = st.map((x, i) => (i < st.length - 1 ? (x.v + st[i + 1].v) / 2 : x.v));
    const below = st[0].v - (st[1].v - st[0].v) / 2;   // value given to clear pixels (below the scale)
    const V = new Float32Array(N), WS = new Float32Array(N);
    let any = false;
    geo.doms.forEach((g, k) => {
      const im = imgs[k];
      if (!im || !g.rw || !g.rh) return;
      any = true;
      tmp.width = g.rw; tmp.height = g.rh; tc.imageSmoothingEnabled = false; tc.clearRect(0, 0, g.rw, g.rh);
      tc.drawImage(im, g.fx0 - g.x0, g.fy0 - g.y0, g.fw, g.fh);
      const px = tc.getImageData(0, 0, g.rw, g.rh).data;
      for (let y = 0; y < g.rh; y++) {
        let p = (g.y0 + y) * W + g.x0, q = y * g.rw;
        for (let x = 0; x < g.rw; x++, p++, q++) {
          const wt = g.wt[q];
          if (wt <= 0) continue;
          let v = below;
          if (px[q * 4 + 3] > 8) {
            let best = 0, bd = 1e9;
            for (let b = 0; b < cols.length; b++) {
              const d = (px[q * 4] - cols[b][0]) ** 2 + (px[q * 4 + 1] - cols[b][1]) ** 2 + (px[q * 4 + 2] - cols[b][2]) ** 2;
              if (d < bd) { bd = d; best = b; }
            }
            v = mid[best];
          }
          V[p] += wt * v; WS[p] += wt;
        }
      }
    });
    if (!any) return null;
    for (let p = 0; p < N; p++) V[p] = WS[p] > 0 ? V[p] / WS[p] : NaN;
    for (const p of geo.gaps) V[p] = NaN;
    // fill the closed gaps, then smooth the bands away (two box passes of ~4 km), skipping the empty area
    for (let pass = 0; pass < 20; pass++) {
      let left = 0;
      for (const p of geo.gaps) {
        if (!isNaN(V[p])) continue;
        let s2 = 0, c = 0;
        for (const q of [p - 1, p + 1, p - W, p + W]) if (q >= 0 && q < N && !isNaN(V[q])) { s2 += V[q]; c++; }
        if (c) V[p] = s2 / c; else left++;
      }
      if (!left) break;
    }
    const blur = (src, r) => {
      const a = new Float32Array(N), out = new Float32Array(N);
      for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
        const p = y * W + x; if (isNaN(src[p])) { a[p] = NaN; continue; }
        let s2 = 0, c = 0; for (let k = Math.max(0, x - r); k <= Math.min(W - 1, x + r); k++) { const v = src[y * W + k]; if (!isNaN(v)) { s2 += v; c++; } }
        a[p] = s2 / c;
      }
      for (let x = 0; x < W; x++) for (let y = 0; y < H; y++) {
        const p = y * W + x; if (isNaN(a[p])) { out[p] = NaN; continue; }
        let s2 = 0, c = 0; for (let k = Math.max(0, y - r); k <= Math.min(H - 1, y + r); k++) { const v = a[k * W + x]; if (!isNaN(v)) { s2 += v; c++; } }
        out[p] = s2 / c;
      }
      return out;
    };
    const Vs = blur(blur(easeSeams(geo, V), 2), 2);
    const L2 = palLUT(prod);
    const out = document.createElement("canvas"); out.width = W; out.height = H;
    const oc = out.getContext("2d"), od = oc.createImageData(W, H), o = od.data;
    for (let p = 0; p < N; p++) {
      const v = Vs[p];
      if (isNaN(v) || v < L2.vmin) continue;
      const i = Math.max(0, Math.min(255, Math.round((tfv(v, L2.tf) - L2.t0) / (L2.t1 - L2.t0) * 255)));
      o[p * 4] = L2.lut[i * 4]; o[p * 4 + 1] = L2.lut[i * 4 + 1]; o[p * 4 + 2] = L2.lut[i * 4 + 2];
      o[p * 4 + 3] = L2.lut[i * 4 + 3] * geo.fadeA[p];
    }
    oc.putImageData(od, 0, 0);
    return new Promise((ok) => out.toBlob((b) => ok(b ? { url: URL.createObjectURL(b), bounds: geo.bounds } : null), "image/png"));
  }
  // Blend the grids by VALUE, not by colour (29 Nov 2026, Fahad: «الألوان ليست متناسقة»). Averaging the colours of two
  // grids that disagree gave colours off the scale (green over red came out brown, rain beside a dry grid came out
  // washed out). Each pixel is read back to its place on the product's scale, the places are averaged with the
  // distance weights, and the result is painted with the scale's own colours, so every colour on the map is on the legend.
  function legendLUT(lg) {
    const st = lg.stops, hex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
    const lut = new Uint8ClampedArray(256 * 4);
    for (let i = 0; i < 256; i++) {
      const p = i / 255;
      let k = 0; while (k < st.length - 2 && st[k + 1].p <= p) k++;
      const a = st[k], b = st[k + 1];
      const f = lg.bands ? (p >= b.p ? 1 : 0) : Math.max(0, Math.min(1, (p - a.p) / Math.max(1e-6, b.p - a.p)));
      const ca = hex(a.c), cb = hex(b.c);
      for (let c = 0; c < 3; c++) lut[i * 4 + c] = Math.round(ca[c] + f * (cb[c] - ca[c]));
      lut[i * 4 + 3] = (a.a ?? 235) + f * ((b.a ?? 235) - (a.a ?? 235));
    }
    // one entry per distinct colour, placed at the middle of its run (a banded scale repeats each colour)
    const uniq = new Map();
    for (let i = 0; i < 256; i++) {
      const key = (lut[i * 4] << 16) | (lut[i * 4 + 1] << 8) | lut[i * 4 + 2];
      const u = uniq.get(key); if (u) { u.s += i; u.n++; } else uniq.set(key, { r: lut[i * 4], g: lut[i * 4 + 1], b: lut[i * 4 + 2], s: i, n: 1 });
    }
    return { lut, cols: [...uniq.values()].map((u) => [u.r, u.g, u.b, u.s / u.n]) };
  }
  function boxNaN(src, W, H, r) {   // separable running-sum box mean that skips NaN (empty) pixels
    const N = W * H, a = new Float32Array(N), out = new Float32Array(N);
    for (let y = 0; y < H; y++) {
      let s2 = 0, c = 0; const row = y * W;
      for (let x = -r; x < W; x++) {
        const xi = x + r; if (xi < W) { const v = src[row + xi]; if (v === v) { s2 += v; c++; } }
        const xo = x - r - 1; if (xo >= 0) { const v = src[row + xo]; if (v === v) { s2 -= v; c--; } }
        if (x >= 0) a[row + x] = c ? s2 / c : NaN;
      }
    }
    for (let x = 0; x < W; x++) {
      let s2 = 0, c = 0;
      for (let y = -r; y < H; y++) {
        const yi = y + r; if (yi < H) { const v = a[yi * W + x]; if (v === v) { s2 += v; c++; } }
        const yo = y - r - 1; if (yo >= 0) { const v = a[yo * W + x]; if (v === v) { s2 -= v; c--; } }
        if (y >= 0) out[y * W + x] = c ? s2 / c : NaN;
      }
    }
    return out;
  }
  function easeSeams(geo, V) {
    if (!geo.seam) return V;
    const { W, H } = geo, wide = boxNaN(boxNaN(V, W, H, geo.seamR), W, H, geo.seamR);
    for (let p = 0; p < W * H; p++) {
      const t = geo.seam[p];
      if (t > 0 && V[p] === V[p] && wide[p] === wide[p]) V[p] += t * (wide[p] - V[p]);
    }
    return V;
  }
  function blendValues(geo, imgs, lg, tmp, tc, src) {   // src: the scale the pictures were drawn with, when it is not the one shown
    const { W, H } = geo, N = W * H, L2 = legendLUT(lg), SC = src ? legendLUT(src).cols : L2.cols, memo = new Map();
    const BELOW = -40;   // a clear pixel (below the scale): pulls a neighbour's value down where the grids disagree, so a dry grid beside a wet one does not spread light rain
    const place = (r, g, b) => {
      const key = (r << 16) | (g << 8) | b;
      let v = memo.get(key);
      if (v === undefined) {
        let bd = 1e9; v = 0;
        for (const c of SC) { const d = (r - c[0]) ** 2 + (g - c[1]) ** 2 + (b - c[2]) ** 2; if (d < bd) { bd = d; v = c[3]; } }
        memo.set(key, v);
      }
      return v;
    };
    const V = new Float32Array(N), WS = new Float32Array(N);
    let any = false;
    const readInto = (g, im, cb) => {
      tmp.width = g.rw; tmp.height = g.rh; tc.imageSmoothingEnabled = false; tc.clearRect(0, 0, g.rw, g.rh);
      tc.drawImage(im, g.fx0 - g.x0, g.fy0 - g.y0, g.fw, g.fh);
      const px = tc.getImageData(0, 0, g.rw, g.rh).data;   // throws if the image is not readable: caller falls back
      for (let y = 0; y < g.rh; y++) {
        let p = (g.y0 + y) * W + g.x0, q = y * g.rw;
        for (let x = 0; x < g.rw; x++, p++, q++) {
          const wt = g.wt[q];
          if (wt <= 0) continue;
          cb(p, wt, px[q * 4 + 3] > 24 ? place(px[q * 4], px[q * 4 + 1], px[q * 4 + 2]) : BELOW);
        }
      }
    };
    geo.doms.forEach((g, k) => {
      const im = imgs[k];
      if (!im || !g.rw || !g.rh) return;
      any = true;
      readInto(g, im, (p, wt, v) => { V[p] += wt * v; WS[p] += wt; });
    });
    let VB = null, AB = null;
    const imB = geo.bg ? imgs[geo.doms.length] : null;
    if (imB && geo.bg.rw && geo.bg.rh) {
      VB = new Float32Array(N).fill(NaN); AB = new Float32Array(N);
      readInto(geo.bg, imB, (p, wt, v) => { VB[p] = v; AB[p] = wt; });
      const r9 = Math.max(1, Math.round(5 / (MOS_STEP * 111.32 * Math.cos(25 * Math.PI / 180))));   // ~5 km: the 9 km cells' steps smoothed away
      const sm = boxNaN(boxNaN(VB, W, H, r9), W, H, r9);
      for (let p = 0; p < N; p++) if (VB[p] === VB[p]) VB[p] = sm[p];
      any = true;
    }
    if (!any) return null;
    for (let p = 0; p < N; p++) V[p] = WS[p] > 0 ? V[p] / WS[p] : NaN;
    for (const p of geo.gaps) V[p] = NaN;
    for (let pass = 0; pass < 20; pass++) {   // the closed gaps between grids: filled from their neighbours
      let left = 0;
      const put = [];
      for (const p of geo.gaps) {
        if (!isNaN(V[p])) continue;
        let s2 = 0, c = 0;
        for (const q of [p - 1, p + 1, p - W, p + W]) if (q >= 0 && q < N && !isNaN(V[q])) { s2 += V[q]; c++; }
        if (c) put.push([p, s2 / c]); else left++;
      }
      for (const [p, v] of put) V[p] = v;
      if (!left) break;
    }
    easeSeams(geo, V);
    const out = document.createElement("canvas"); out.width = W; out.height = H;
    const oc = out.getContext("2d"), od = oc.createImageData(W, H), o = od.data;
    for (let p = 0; p < N; p++) {
      let v = V[p], a = geo.fadeA[p];
      if (VB && VB[p] === VB[p]) {   // 3 km where it is well inside its grids, the 9 km run elsewhere, a smooth mix between
        v = v === v ? VB[p] + geo.fade[p] * (v - VB[p]) : VB[p];
        a = Math.max(a, AB[p]);
      }
      if (isNaN(v) || v < 0) continue;
      const i = Math.min(255, Math.round(v));
      o[p * 4] = L2.lut[i * 4]; o[p * 4 + 1] = L2.lut[i * 4 + 1]; o[p * 4 + 2] = L2.lut[i * 4 + 2];
      o[p * 4 + 3] = L2.lut[i * 4 + 3] * a;
    }
    oc.putImageData(od, 0, 0);
    return new Promise((ok) => out.toBlob((b) => ok(b ? { url: URL.createObjectURL(b), bounds: geo.bounds } : null), "image/png"));
  }
  function mosaicURL(items) {
    items = items.filter((x) => x.url);   // a grid with no picture for this frame neither blends nor holds the fade back
    const prod0 = ((items[0] || {}).url || "").split("/").slice(-2)[0], pr0 = S.man && S.man.products[prod0];
    const valueBlend = pr0 && !(NEWPAL[prod0] && pr0.oldLegend && pr0.oldLegend.bands) && pr0.legend && pr0.legend.stops && pr0.legend.vmax != null;
    if (!valueBlend) items = items.filter((x) => x.id !== "bg");
    items = [...items.filter((x) => x.id !== "bg"), ...items.filter((x) => x.id === "bg")];
    if (!items.some((x) => x.id !== "bg")) return Promise.resolve(null);
    const ids = items.map((x) => x.id), key = items.map((x) => x.url).join("|");
    if (MOS.urls.has(key)) return MOS.urls.get(key);
    const geo = mosaicGeo(ids);
    if (!geo) return Promise.resolve(null);
    const job = Promise.all(items.map((x) => (x.url ? loadImg(x.url) : null))).then((imgs) => {
      // a picture that failed to load: build the mosaic from the others, so its grid edge fades instead of cutting
      if (imgs.some((im) => !im)) return items.some((x, k) => imgs[k] && x.id !== "bg") ? mosaicURL(items.filter((_, k) => imgs[k])) : null;
      const { W, H } = geo, N = W * H;
      const R = new Float32Array(N), G = new Float32Array(N), B = new Float32Array(N), A = new Float32Array(N), WS = new Float32Array(N);
      const tmp = document.createElement("canvas"), tc = tmp.getContext("2d", { willReadFrequently: true });
      let any = false;
      const prod = ((items.find((x) => x.url) || {}).url || "").split("/").slice(-2)[0];
      const lg = S.man && S.man.products[prod] && S.man.products[prod].oldLegend;
      if (NEWPAL[prod] && lg && lg.bands) return paintValues(geo, imgs, lg, prod, tmp, tc);
      const cur = S.man && S.man.products[prod] && S.man.products[prod].legend;
      if (cur && cur.stops && cur.stops.length > 1 && cur.vmax != null) return blendValues(geo, imgs, cur, tmp, tc, S.man.products[prod].srcLegend);
      geo.doms.forEach((g, k) => {
        const im = imgs[k];
        if (!im || !g.rw || !g.rh) return;
        any = true;
        tmp.width = g.rw; tmp.height = g.rh; tc.clearRect(0, 0, g.rw, g.rh);
        tc.drawImage(im, g.fx0 - g.x0, g.fy0 - g.y0, g.fw, g.fh);
        const px = tc.getImageData(0, 0, g.rw, g.rh).data;   // throws if the image is not readable: caller falls back
        for (let y = 0; y < g.rh; y++) {
          let p = (g.y0 + y) * W + g.x0, q = y * g.rw;
          for (let x = 0; x < g.rw; x++, p++, q++) {
            const wt = g.wt[q];
            if (wt <= 0) continue;
            const a = px[q * 4 + 3] / 255, wa = wt * a;
            R[p] += wa * px[q * 4]; G[p] += wa * px[q * 4 + 1]; B[p] += wa * px[q * 4 + 2]; A[p] += wa; WS[p] += wt;
          }
        }
      });
      if (!any) return null;
      // per pixel: weighted mean of the grids (colour premultiplied by alpha); then fill the closed gaps
      for (let p = 0; p < N; p++) if (WS[p] > 0) { R[p] /= WS[p]; G[p] /= WS[p]; B[p] /= WS[p]; A[p] /= WS[p]; WS[p] = 1; }
      let left = geo.gaps;
      for (let pass = 0; pass < 20 && left.length; pass++) {
        const next = [], put = [];
        for (const p of left) {
          let r = 0, g2 = 0, b = 0, a = 0, c = 0;
          for (const q of [p - 1, p + 1, p - W, p + W]) if (q >= 0 && q < N && WS[q] === 1) { r += R[q]; g2 += G[q]; b += B[q]; a += A[q]; c++; }
          if (c) put.push([p, r / c, g2 / c, b / c, a / c]); else next.push(p);
        }
        for (const [p, r, g2, b, a] of put) { R[p] = r; G[p] = g2; B[p] = b; A[p] = a; WS[p] = 1; }
        left = next;
      }
      const out = document.createElement("canvas"); out.width = W; out.height = H;
      const oc = out.getContext("2d"), od = oc.createImageData(W, H), o = od.data;
      for (let p = 0; p < N; p++) {
        const a = A[p];
        if (!(a > 0)) continue;
        o[p * 4] = R[p] / a; o[p * 4 + 1] = G[p] / a; o[p * 4 + 2] = B[p] / a;
        o[p * 4 + 3] = 255 * a * geo.fadeA[p];
      }
      oc.putImageData(od, 0, 0);
      return new Promise((ok) => out.toBlob((b) => ok(b ? { url: URL.createObjectURL(b), bounds: geo.bounds } : null), "image/png"));
    });
    MOS.urls.set(key, job);
    job.catch(() => MOS.urls.delete(key));
    if (MOS.urls.size > 60) {
      const [k0, j0] = MOS.urls.entries().next().value;
      MOS.urls.delete(k0); j0.then((r) => r && setTimeout(() => URL.revokeObjectURL(r.url), 5000)).catch(() => null);
    }
    return job;
  }
  function showMosaic(items) {
    const tok = ++MOS.token;
    mosaicURL(items).then((r) => {
      if (tok !== MOS.token) return;
      if (r) { clearMulti(); overlayTo(r.url, r.bounds); } else overlayMany(items);
    }).catch(() => { if (tok === MOS.token) overlayMany(items); });
  }

  // arrows of water vapour transport, drawn over the colours
  const VecLayer = L.Layer.extend({
    initialize(opts) { this._ref = (opts && opts.ref) || 700; this._labels = !!(opts && opts.labels); },
    onAdd(m) {
      this._c = L.DomUtil.create("canvas", "leaflet-zoom-hide");
      m.getPane("lightning").appendChild(this._c);
      m.on("moveend zoomend resize", this.redraw, this);
      this.redraw();
    },
    onRemove(m) { m.off("moveend zoomend resize", this.redraw, this); L.DomUtil.remove(this._c); },
    setData(v) { this._v = v; this.redraw(); },
    redraw() {
      const m = this._map; if (!m) return;
      const size = m.getSize(), dpr = window.devicePixelRatio || 1, c = this._c;
      c.width = size.x * dpr; c.height = size.y * dpr; c.style.width = size.x + "px"; c.style.height = size.y + "px";
      L.DomUtil.setPosition(c, m.containerPointToLayerPoint([0, 0]));
      const ctx = c.getContext("2d");
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, size.x, size.y);
      if (!this._v) return;
      if (this._labels) {        // wind labels on the convergence areas, small and soft, never on top of each other
        ctx.font = "600 11px system-ui, -apple-system, 'Segoe UI', sans-serif";
        ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.lineJoin = "round";
        const boxes = [];
        this._v.forEach(([lat, lon, t]) => {
          const p = m.latLngToContainerPoint([lat, lon]);
          if (p.x < -40 || p.y < -10 || p.x > size.x + 40 || p.y > size.y + 10) return;
          const w = ctx.measureText(t).width + 8, h = 16;
          const b = [p.x - w / 2, p.y - h / 2, p.x + w / 2, p.y + h / 2];
          if (boxes.some((q) => b[0] < q[2] && b[2] > q[0] && b[1] < q[3] && b[3] > q[1])) return;
          boxes.push(b);
          ctx.strokeStyle = "rgba(10,14,20,.78)"; ctx.lineWidth = 3; ctx.strokeText(t, p.x, p.y);
          ctx.fillStyle = "#ffffff"; ctx.fillText(t, p.x, p.y);
        });
        return;
      }
      const z = m.getZoom(), every = z <= 4 ? 2 : 1, used = new Set(), cell = z <= 5 ? 26 : 34;
      ctx.lineCap = "round"; ctx.lineJoin = "round";
      this._v.forEach(([lat, lon, u, v], i) => {
        if (i % every) return;
        const p = m.latLngToContainerPoint([lat, lon]);
        if (p.x < -10 || p.y < -10 || p.x > size.x + 10 || p.y > size.y + 10) return;
        const key = Math.floor(p.x / cell) * 10000 + Math.floor(p.y / cell);
        if (used.has(key)) return; used.add(key);
        const mag = Math.hypot(u, v), len = Math.min(26, 8 + 18 * mag / this._ref), a = Math.atan2(-v, u);
        const x2 = p.x + Math.cos(a) * len / 2, y2 = p.y + Math.sin(a) * len / 2, x1 = p.x - Math.cos(a) * len / 2, y1 = p.y - Math.sin(a) * len / 2;
        for (const [col, w] of [["rgba(255,255,255,.75)", 3.2], ["#141a22", 1.5]]) {
          ctx.strokeStyle = col; ctx.lineWidth = w; ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2);
          ctx.moveTo(x2 - 6 * Math.cos(a - 0.45), y2 - 6 * Math.sin(a - 0.45)); ctx.lineTo(x2, y2);
          ctx.lineTo(x2 - 6 * Math.cos(a + 0.45), y2 - 6 * Math.sin(a + 0.45)); ctx.stroke();
        }
      });
    },
  });
  const vec = { layer: null, url: null };
  async function showVectors() {
    const f = S.frames[S.idx], d = S.man && S.man.domains[S.dom];
    const vc = VEC[S.prod];
    if (!vc || !f || f.h == null || !d) { if (vec.layer) { map.removeLayer(vec.layer); vec.layer = null; } vec.url = null; return; }
    const doms = (d.members || [S.dom]).filter((m) => (S.man.domains[m].hours || []).includes(f.h));
    const urls = doms.map((m) => `${base(S.man.domains[m])}runs/${S.run}/${m}/${vc.dir}/${String(f.h).padStart(3, "0")}.json`);
    const url = urls.join("|");
    if (vec.layer && vec.dir !== vc.dir) { map.removeLayer(vec.layer); vec.layer = null; }
    if (!vec.layer) { vec.layer = new VecLayer(vc); vec.dir = vc.dir; vec.layer.addTo(map); }
    if (vec.url === url) return;
    vec.url = url;
    const all = await Promise.all(urls.map((u) => getJSON(u).then((j) => (vc.labels ? j.l : j.v) || []).catch(() => [])));
    if (vec.url === url && vec.layer) { vec.layer.setData(all.flat()); vec.done = url; }
  }

  const svrURL = (x) => `${CL}fig/${x.file}?c=${SVR().j.cycle}`;
  function svrShow() {
    const f = S.frames[S.idx], x = f && SVR().j && SVR().j.days[f.svr];
    if (!x) {
      clearOverlay(); $("timeLabel").textContent = SVR().failed ? "لم تصدر الخريطة بعد" : "جارٍ التحميل…";
      if (!SVR().j) svrLoad().then((j) => { if (j && S.prod === "svr") { buildFrames(false); drawLegend(); showFrame(); } });
      return;
    }
    const e = SVR().j.extent;
    MOS.token++; clearMulti(); overlayTo(svrURL(x), [[e[2], e[0]], [e[3], e[1]]]);
    $("timeRange").max = S.frames.length - 1;
    $("timeRange").value = S.idx;
    const t = new Date(x.d + "T09:00:00Z");
    // a quiet day leaves the map almost empty: say so, so the layer never looks broken (Fahad, 23 Nov 2026)
    $("timeLabel").textContent = `${fmtDay.format(t)} · ` + (x.max >= 5 ? `أعلى احتمال ${num(x.max)}٪`
      : "لا عاصفة شديدة متوقعة");
    for (let k = 1; k <= 2; k++) preload(S.idx + k);
    rvSync();
    if (S.pointPopup && S.pointPopup.isOpen()) S.pointPopup.setContent(pointHTML(S.pointPopup._pt));
  }

  function showFrame() {
    if (LX.on) return liShow();
    showVectors();
    if (S.prod === "svr") return svrShow();
    const d = S.man && S.man.domains[S.dom];
    if (!d || !S.frames.length) { clearOverlay(); $("timeLabel").textContent = "—"; return; }
    S.idx = Math.max(0, Math.min(S.idx, S.frames.length - 1));
    let late = 0;
    if (d.members) {
      const mi = memberItems(S.frames[S.idx]);
      late = mi.late;
      if (mi.items.length) showMosaic(mi.items); else { MOS.token++; clearOverlay(); }
    }
    else if (NEWPAL[S.prod] && d.points) showMosaic([{ id: S.dom, url: frameURL(S.idx), bounds: d.bounds }]);   // one grid, same smooth painting
    else { MOS.token++; clearMulti(); overlayTo(frameURL(S.idx), d.bounds); }
    $("timeRange").max = S.frames.length - 1;
    $("timeRange").value = S.idx;
    $("timeLabel").textContent = frameLabel(S.frames[S.idx]) + (late ? " · بقية المناطق تظهر عند اكتمال تشغيلها" : "");
    for (let k = 1; k <= 4; k++) preload(S.idx + k);
    rvSync();
    if (S.pointPopup && S.pointPopup.isOpen()) S.pointPopup.setContent(pointHTML(S.pointPopup._pt));
  }

  function frameLabel(f) {
    if (f.single) {
      const a = new Date(Date.parse(S.man.init) + f.from * 3600e3), b = new Date(Date.parse(S.man.init) + f.to * 3600e3);
      return `من ${fmtWhen.format(a)} إلى ${fmtWhen.format(b)}` + (f.to - f.from < 24 ? " (حتى الآن)" : "");
    }
    if (f.date) {
      const t = new Date(Date.UTC(+f.date.slice(0, 4), +f.date.slice(4, 6) - 1, +f.date.slice(6, 8), 9));
      return fmtDay.format(t) + (f.hours < 24 ? ` · ${num(f.hours)} ساعة فقط` : "");
    }
    const t = new Date(Date.parse(S.man.init) + f.h * 3600e3);
    return `${fmtWhen.format(t)} · ساعة ${num(f.h)}`;
  }

  function buildFrames(keepTime) {
    if (LX.on) return;
    const d = S.man && S.man.domains[S.dom];
    const prevKey = keepTime && S.frames[S.idx] ? S.frames[S.idx] : null;
    if (S.prod === "svr") {   // one map per Makkah day, opening on today
      const j = SVR().j;
      S.frames = j ? j.days.map((x, i) => ({ svr: i, d: x.d })) : [];
      const today = new Intl.DateTimeFormat("en-CA", { timeZone: TZ }).format(new Date());
      if (!prevKey || prevKey.svr == null) S.idx = Math.max(0, S.frames.findIndex((f) => f.d >= today));
      return;
    }
    if (!d) { S.frames = []; return; }
    // a domain may not have every product (the 1 km nest has hourly maps only)
    if (!LIVE(S.prod) && d.products && !d.products.includes(S.prod)) { S.prod = "refl"; $("prodSelect").value = "refl"; drawLegend(); }
    if (SINGLE.includes(S.prod)) { const r = d[S.prod]; S.frames = r ? [{ single: true, from: r.from, to: r.to }] : []; S.idx = 0; return; }
    if (DAILY.includes(S.prod)) S.frames = (d.days || []).map((x) => ({ date: x.date, hours: x.hours }));
    else S.frames = d.hours.filter((h) => !(NO_H0.has(S.prod) && h === 0)).map((h) => ({ h }));
    if (prevKey) {
      let k = -1;
      if (prevKey.h != null && !DAILY.includes(S.prod)) k = S.frames.findIndex((f) => f.h === prevKey.h);
      S.idx = k >= 0 ? k : Math.min(S.idx, S.frames.length - 1);
    }
  }

  const rgba = (hex, a) => `rgba(${parseInt(hex.slice(1, 3), 16)},${parseInt(hex.slice(3, 5), 16)},${parseInt(hex.slice(5, 7), 16)},${(Math.max(a, 90) / 255).toFixed(2)})`;
  function drawLegend() {
    if (LX.on) return liLegend();
    const p = S.prod === "svr" ? SVR().j && { label: SVR_LABEL + " · " + SVR().name, unit: "٪", legend: SVR().j.legend } : S.man && S.man.products[S.prod];
    if (!p) { $("legend").innerHTML = ""; return; }
    const lg = p.legend;
    const grad = lg.bands
      ? lg.stops.slice(0, -1).map((x, i) => `${rgba(x.c, x.a)} ${(x.p * 100).toFixed(1)}% ${(lg.stops[i + 1].p * 100).toFixed(1)}%`).join(", ")
      : lg.stops.map((x) => `${rgba(x.c, x.a)} ${(x.p * 100).toFixed(1)}%`).join(", ");
    const step = lg.stops.length > 7 ? 2 : 1;
    const ticks = lg.stops.map((x, i) => (i % step === 0 || i === lg.stops.length - 1)
      ? `<span style="left:${(x.p * 100).toFixed(1)}%">${num(x.v, x.v < 1 ? 1 : 0)}</span>` : "").join("");
    setMini(`linear-gradient(to right, ${grad})`);
    $("legend").innerHTML = `<div class="legend-title"><span>${lab(S.prod) || p.label}</span><span>${p.unit}</span></div>
      <div class="legend-bar" style="background:linear-gradient(to right, ${grad})"></div><div class="legend-ticks">${ticks}</div>`;
  }

  // colour of a value on a product's scale (for the small charts)
  function colorAt(prod, v) {
    const p = S.man && S.man.products[prod];
    if (!p || v == null || v < p.legend.vmin) return null;
    const st = p.legend.stops;
    for (let k = st.length - 1; k >= 0; k--) if (v >= st[k].v) return st[k].c;
    return null;
  }

  // the domains as one drop-down list, next to the options list
  function drawChips() {
    const box = $("domChips");
    const ids = ["k3", "sa", "d02", "nw", "n", "c", "e", "se", "d03"].filter((id) => S.man && S.man.domains[id]);  // the Kingdom-wide run replaces the western 9 km parent
    if (!ids.length) { box.innerHTML = ""; return; }
    let sel = $("domSelect");
    if (!sel) {
      box.innerHTML = `<label class="mpill mpill-dom"><span class="mpill-txt" id="domTxt"></span><span class="mpill-caret">▾</span><select id="domSelect" class="prod-select dom-select" aria-label="المجال"></select></label>`;
      sel = $("domSelect");
      sel.onchange = () => setDomain(sel.value, true);
    }
    sel.innerHTML = ids.map((id) => { const d = S.man.domains[id]; return `<option value="${id}">${d.name} ${d.res}</option>`; }).join("")
      // the 1 km nest runs only in its window of hours: say so while it has not reached it yet
      + (S.k1wait && !ids.includes("d03") ? `<option value="" disabled>جدة ومكة والطائف ١ كم · يُحسب، تظهر خرائطه حين تبلغ ساعاته</option>` : "");
    sel.value = ids.includes(S.dom) ? S.dom : ids[0];
    syncPills();
  }

  // the two lists at the top are small pills that show only the chosen item; the list itself opens on a tap
  function syncPills() {
    for (const [s, t] of [["domSelect", "domTxt"], ["prodSelect", "prodTxt"]]) {
      const sel = $(s), txt = $(t);
      if (!sel || !txt) continue;
      const o = sel.selectedOptions && sel.selectedOptions[0];
      const v = o ? o.text : "";
      if (txt.textContent !== v) txt.textContent = v;
    }
  }
  setInterval(syncPills, 400);
  document.addEventListener("change", (e) => { if (e.target && (e.target.id === "domSelect" || e.target.id === "prodSelect")) syncPills(); });

  // the colour key: folded by default (only the small strip under the layers box); a tap on the strip opens the
  // full key at the bottom, a tap on either closes it again
  const LG = $("legend");
  try { if (localStorage.getItem("lgOpen") === "1") LG.classList.remove("mini"); } catch (e) { /* no storage */ }
  function lgToggle() {
    LG.classList.toggle("mini");
    try { localStorage.setItem("lgOpen", LG.classList.contains("mini") ? "0" : "1"); } catch (e) { /* no storage */ }
  }
  function setMini(bg) { const m = $("lgMini"); if (m) m.style.background = bg; }
  $("lgMini").addEventListener("click", lgToggle);
  LG.addEventListener("click", lgToggle);
  LG.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); lgToggle(); } });

  function drawProducts() {
    const sel = $("prodSelect");
    const P = (S.man && S.man.products) || {};
    const opt = (k) => (P[k] ? `<option value="${k}">${lab(k) || P[k].label}</option>` : "");
    // one flat list, live lightning first
    sel.innerHTML = `<option value="radar">الرادار</option><option value="sat">السحب من القمر الصناعي</option><option value="lightning">البرق</option>` + [...HOURLY, ...SINGLE, ...DAILY].map(opt).join("")
      + `<option value="svr">${SVR_LABEL}</option>`;
    const listed = [...HOURLY, ...SINGLE, ...DAILY].includes(S.prod);
    if ((!P[S.prod] || !listed) && !LIVE(S.prod) && S.prod !== "svr") S.prod = "refl";
    sel.value = S.prod;
  }

  function drawRects() {
    S.rects.forEach((r) => map.removeLayer(r));
    S.rects = [];
    return;  // the domain buttons are enough; the dashed outlines were clutter
    // eslint-disable-next-line no-unreachable
    if (!S.man) return;
    for (const [id, d] of Object.entries(S.man.domains)) {
      if (id === S.dom || !d.bounds) continue;
      const r = L.rectangle(d.bounds, { color: "#f2b552", weight: 1.5, dashArray: "5 5", fill: false, interactive: true })
        .bindTooltip(`${d.name} · ${d.res}`, { sticky: true, direction: "top" })
        .on("click", () => setDomain(id, true));
      r.addTo(map); S.rects.push(r);
    }
  }

  function setDomain(id, fit) {
    if (id === "d01") id = S.man && S.man.domains.sa ? "sa" : "d02";
    if (LX.on) { if (S.man && S.man.domains[id]) S.dom = id; return; }
    if (!S.man || !S.man.domains[id]) id = ["k3", "d02", "sa", "d03"].find((k) => S.man && S.man.domains[k]) || Object.keys((S.man && S.man.domains) || {})[0] || "d01";
    S.dom = id; store.set("dom", id);
    buildFrames(true);
    drawChips(); drawRects(); showFrame();
    const d = S.man && S.man.domains[id];
    if (fit && d && d.bounds) map.fitBounds(d.bounds, innerWidth >= 1000 ? { paddingTopLeft: [10, 10], paddingBottomRight: [10, 90] } : { padding: [10, 10] });
  }

  // the current domain if it has the product, otherwise the first that does
  function domFor(p) {
    const has = (k) => { const d = S.man && S.man.domains[k]; return d && (!d.products || d.products.includes(p)); };
    if (LIVE(p)) return S.dom;
    return ["k3", "sa", "d02", "d03", "d01"].find(has) || S.dom;
  }

  function setProduct(p) {
    S.prod = p; store.set("prod", p);
    if (LIVE(p)) { if (!LX.on) liEnter(); else { if (p !== "sat") satOff(); else satLoad(); S.frames = []; liFrames(); } return; }
    if (LX.on) liExit();
    // a product made only on some domains (water vapour transport: the Kingdom run) moves there
    const k = domFor(p);
    if (k !== S.dom) { drawLegend(); setDomain(k, true); return; }
    setDomain(S.dom, false);
    drawLegend();
  }


  // ------------------------------------------------------------------ observed lightning
  // Flashes seen by the lightning imager on the European geostationary satellite (third generation,
  // over 0°): every 5 minutes EUMETSAT publishes the area covered by flashes. Each lit pixel of that
  // image becomes a bolt; bolts are coloured by age over the last hour.
  const LI_WMS = "https://view.eumetsat.int/geoserver/wms";
  const LI_BOX = { s: 12, n: 34, w: 32, e: 60, res: 0.04 };
  const LI_STEP = 5 * 60e3, LI_WIN = 60 * 60e3, LI_BACK = 100 * 60e3;
  const LI_AGES = [[10, "#fff45c"], [20, "#ffd23a"], [40, "#f6a21e"], [60, "#c8641a"]];
  const fmtClock = new Intl.DateTimeFormat(LOC, { timeZone: TZ, hour: "numeric", minute: "2-digit" });
  const LX = { on: false, got: new Map(), timer: null, layer: null, busy: false, failed: false, shown: 0 };
  map.createPane("lightning"); map.getPane("lightning").style.zIndex = 640; map.getPane("lightning").style.pointerEvents = "none";

  function boltPath(ctx, x, y, h) {
    const P = [[-0.02, -0.5], [0.3, -0.5], [0.1, -0.1], [0.3, -0.1], [-0.22, 0.5], [-0.04, 0.04], [-0.24, 0.04]];
    ctx.beginPath();
    P.forEach(([a, b], i) => (i ? ctx.lineTo : ctx.moveTo).call(ctx, x + a * h, y + b * h));
    ctx.closePath();
  }
  function ageColor(min) { for (const [m, c] of LI_AGES) if (min <= m) return c; return LI_AGES[LI_AGES.length - 1][1]; }

  const BoltLayer = L.Layer.extend({
    onAdd(m) {
      this._c = L.DomUtil.create("canvas", "leaflet-zoom-hide");
      m.getPane("lightning").appendChild(this._c);
      m.on("moveend zoomend resize", this.redraw, this);
      this.redraw();
    },
    onRemove(m) { m.off("moveend zoomend resize", this.redraw, this); L.DomUtil.remove(this._c); },
    redraw() {
      const m = this._map; if (!m) return;
      const size = m.getSize(), dpr = window.devicePixelRatio || 1, c = this._c;
      c.width = size.x * dpr; c.height = size.y * dpr; c.style.width = size.x + "px"; c.style.height = size.y + "px";
      L.DomUtil.setPosition(c, m.containerPointToLayerPoint([0, 0]));
      const ctx = c.getContext("2d");
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, size.x, size.y);
      const f = LX.on && S.prod !== "radar" && S.frames[S.idx];   // the radar entry shows the radar alone
      LX.shown = 0;
      if (!f) return;
      const end = f.t, start = end - LI_WIN, cell = 16, grid = new Map();
      for (const [t, arr] of LX.got) {
        if (t > end || t <= start) continue;
        for (let i = 0; i < arr.length; i += 2) {
          const p = m.latLngToContainerPoint([arr[i], arr[i + 1]]);
          if (p.x < -20 || p.y < -20 || p.x > size.x + 20 || p.y > size.y + 20) continue;
          const k = Math.floor(p.x / cell) * 100000 + Math.floor(p.y / cell);
          const g = grid.get(k);
          if (!g || g.t < t) grid.set(k, { x: p.x, y: p.y, t });
        }
      }
      const items = [...grid.values()].sort((a, b) => a.t - b.t);  // newest drawn on top
      const h = m.getZoom() >= 9 ? 28 : m.getZoom() >= 7 ? 24 : 20;
      ctx.lineJoin = "round"; ctx.lineWidth = 1.3; ctx.strokeStyle = "rgba(25,16,0,.9)";
      ctx.shadowColor = "rgba(0,0,0,.45)"; ctx.shadowBlur = 3;
      for (const it of items) {
        boltPath(ctx, it.x, it.y, h);
        ctx.fillStyle = ageColor((end - it.t) / 60e3);
        ctx.fill(); ctx.stroke();
      }
      LX.shown = items.length;
    },
  });

  function liTimeISO(t) { return new Date(t).toISOString().replace(/\.\d+Z$/, "Z"); }

  const LI_W = Math.round((LI_BOX.e - LI_BOX.w) / LI_BOX.res), LI_H = Math.round((LI_BOX.n - LI_BOX.s) / LI_BOX.res);
  function liPoints(idx) {  // lit pixel numbers -> lat, lon pairs
    const out = new Float32Array(idx.length * 2);
    for (let k = 0; k < idx.length; k++) {
      const y = Math.floor(idx[k] / LI_W), x = idx[k] - y * LI_W;
      out[2 * k] = LI_BOX.n - (y + 0.5) * LI_BOX.res; out[2 * k + 1] = LI_BOX.w + (x + 0.5) * LI_BOX.res;
    }
    return out;
  }

  // the newest time the satellite service actually has (its list of times); when it stops sending
  // (an outage on their side, e.g. 18-19 Nov 2026) the page shows the last hour it has and says so
  async function liLatest() {
    for (const u of [`${LI_WMS.replace("/wms", "/mtg_fd/li_afa/wms")}?service=WMS&request=GetCapabilities&version=1.3.0`,
                     `${LI_WMS}?service=WMS&request=GetCapabilities&version=1.3.0`]) {
      const ac = new AbortController(), kill = setTimeout(() => ac.abort(), 25e3);
      try {
        const r = await fetch(u, { cache: "no-store", signal: ac.signal });
        if (!r.ok) continue;
        const x = await r.text(), i = x.indexOf("li_afa");
        const m = i >= 0 && /<Dimension[^>]*name="time"[^>]*>([^<]+)</.exec(x.slice(i));
        if (!m) continue;
        const end = Date.parse(m[1].trim().split(",").pop().split("/")[1] || m[1].trim().split(",").pop());
        if (end) return end;
      } catch (e) { /* try the next address */ } finally { clearTimeout(kill); }
    }
    return 0;
  }

  async function liFetch(t) {
    const B = LI_BOX, W = LI_W, H = LI_H;
    const url = `${LI_WMS}?service=WMS&request=GetMap&version=1.3.0&layers=mtg_fd:li_afa&styles=&crs=EPSG:4326` +
      `&bbox=${B.s},${B.w},${B.n},${B.e}&width=${W}&height=${H}&format=image/png&transparent=true&time=${liTimeISO(t)}`;
    // a request that hangs (phone asleep, weak signal) must not block every later update
    const ac = new AbortController(), kill = setTimeout(() => ac.abort(), 20e3);
    let r;
    try { r = await fetch(url, { mode: "cors", cache: "no-store", signal: ac.signal }); } finally { clearTimeout(kill); }
    if (!r.ok || !(r.headers.get("content-type") || "").startsWith("image/")) return null;
    const blob = await r.blob();
    if (!blob.size) return null;
    const bmp = await createImageBitmap(blob);
    const cv = document.createElement("canvas"); cv.width = W; cv.height = H;
    const cx = cv.getContext("2d", { willReadFrequently: true });
    cx.drawImage(bmp, 0, 0, W, H);
    const d = cx.getImageData(0, 0, W, H).data, idx = [];
    for (let k = 0, n = W * H; k < n; k++) if (d[k * 4 + 3] > 8) idx.push(k);
    return idx;
  }

  // what was fetched stays in this browser, so reopening the page shows the last hour at once
  const LI_CACHE = "swrf.li1";
  function liCacheLoad() {
    try {
      const c = JSON.parse(localStorage.getItem(LI_CACHE) || "{}");
      const old = Date.now() - LI_BACK - LI_WIN;
      for (const [t, idx] of Object.entries(c)) if (+t > old && !LX.got.has(+t)) LX.got.set(+t, liPoints(idx));
      LX.raw = c;
    } catch (e) { LX.raw = {}; }
  }
  function liCacheSave() {
    try {
      const keep = {};
      for (const t of LX.got.keys()) if (LX.raw[t]) keep[t] = LX.raw[t];
      LX.raw = keep;
      localStorage.setItem(LI_CACHE, JSON.stringify(keep));
    } catch (e) { /* storage full or blocked: fine */ }
  }

  function liFrames() {
    if (!LX.on) return;
    const atEnd = S.idx >= S.frames.length - 1;
    if (S.prod === "sat") S.frames = SAT.times.map((t) => ({ t }));
    else if (S.prod === "radar") S.frames = RV.frames.map((f) => ({ t: f.t }));   // the radar's last 12 hours (our archive) then the live 2 hours, every 10 minutes
    else {
      const times = [...LX.got.keys()].sort((a, b) => a - b);
      const newest = times.length ? times[times.length - 1] : 0;
      S.frames = times.filter((t) => t >= newest - LI_WIN).map((t) => ({ t }));
    }
    if (atEnd || !S.playing) S.idx = S.frames.length - 1;
    drawLegend(); showFrame();
  }

  async function liLoad() {
    if (LX.busy && Date.now() - LX.busy < 90e3) return;
    const run = LX.busy = Date.now();
    if (!LX.raw) liCacheLoad();
    // images appear about 10 minutes after their time and keep filling for a while after that, so the
    // newest 30 minutes are asked again on every update (an early empty answer is never kept for good)
    if (!LX.srcAt || Date.now() - LX.srcAt > 5 * 60e3) { const e = await liLatest(); if (e) { LX.srcEnd = e; LX.srcAt = Date.now(); } }
    const nowTop = Math.floor((Date.now() - 5 * 60e3) / LI_STEP) * LI_STEP;
    const top = LX.srcEnd && LX.srcEnd < nowTop ? Math.floor(LX.srcEnd / LI_STEP) * LI_STEP : nowTop, want = [];
    for (let t = top; t > top - LI_BACK; t -= LI_STEP) if (!LX.got.has(t) || t > top - 30 * 60e3) want.push(t);
    let next = 0, since = 0;
    const worker = async () => {
      while (next < want.length) {
        const t = want[next++];
        try {
          const idx = await liFetch(t);
          if (idx) {
            LX.got.set(t, liPoints(idx)); LX.raw[t] = idx;
            if (++since >= 2 || LX.got.size <= 2) { since = 0; liFrames(); }
          }
        } catch (e) { /* not published yet, or offline */ }
      }
    };
    await Promise.all(Array.from({ length: 7 }, worker));  // the server allows 8 at once
    const times = [...LX.got.keys()].sort((a, b) => a - b);
    const newest = times.length ? times[times.length - 1] : 0;
    for (const t of times) if (t < newest - LI_WIN - LI_STEP) LX.got.delete(t);
    LX.failed = !LX.got.size;
    if (LX.busy === run) LX.busy = false;
    liCacheSave();
    liFrames();
  }

  function liEnter() {
    LX.on = true;
    if (vec.layer) { map.removeLayer(vec.layer); vec.layer = null; vec.url = null; }
    stop(); clearOverlay();
    S.rects.forEach((r) => map.removeLayer(r)); S.rects = [];
    $("domChips").hidden = true; $("mapEmpty").hidden = true;
    if (!LX.layer) LX.layer = new BoltLayer();
    LX.layer.addTo(map);
    if (!LX.raw) liCacheLoad();
    S.frames = []; S.idx = 0;
    liFrames();
    liLoad();
    if (S.prod === "sat") satLoad();
    if (Date.now() - RV.got > 2 * 60e3) rvLoad();   // the radar list is fresh every time this mode opens
    clearInterval(LX.timer); LX.timer = setInterval(() => { if (!document.hidden) { liLoad(); if (S.prod === "sat") satLoad(); } }, 2 * 60e3);
  }
  // the phone stops timers while the page is in the background: update at once on return
  // back on the page (Fahad 2 Dec 2026: the satellite stayed 2 hours behind after the phone left the page open): ask the
  // satellite service for its newest time again at once, whatever the last check was
  const liResume = () => { if (!LX.on) return; liLoad(); if (S.prod === "sat") { SAT.endAt = 0; SAT.busy = 0; satLoad(); } };
  document.addEventListener("visibilitychange", () => { if (!document.hidden) liResume(); });
  window.addEventListener("pageshow", (e) => { if (e.persisted) liResume(); });
  window.addEventListener("focus", liResume);
  function liExit() {
    LX.on = false;
    clearInterval(LX.timer); LX.timer = null;
    stop();
    if (LX.layer) map.removeLayer(LX.layer);
    satOff();
    $("domChips").hidden = false;
    $("mapEmpty").hidden = !!(S.man && Object.keys(S.man.domains).length);
  }

  function liShow() {
    S.idx = Math.max(0, Math.min(S.idx, S.frames.length - 1));
    const f = S.frames[S.idx];
    $("timeRange").max = Math.max(0, S.frames.length - 1);
    $("timeRange").value = S.idx;
    satSync(f);
    if ($("satVidBtn")) $("satVidBtn").hidden = !(LX.on && (S.prod === "sat" || S.prod === "radar"));
    if ($("satRangeBtn")) { $("satRangeBtn").hidden = !(LX.on && S.prod === "sat"); satRangeLabel(); }
    $("timeLabel").textContent = f ? (S.prod === "sat" ? (SAT.range === "d2" ? fmtStamp.format(f.t) : `القمر الصناعي ${fmtClock.format(f.t)}`) : S.prod === "radar" ? `الرادار ${fmtClock.format(f.t)}` : `البرق في الساعة المنتهية ${fmtClock.format(f.t)}`)
      : S.prod === "sat" ? (SAT.failed ? "تعذّر جلب صور القمر الصناعي، سيُعاد المحاولة" : "جارٍ جلب صور القمر الصناعي…")
      : S.prod === "radar" ? "جارٍ جلب صور الرادار…"
      : LX.busy ? "جارٍ جلب رصد البرق…" : "تعذّر جلب رصد البرق، سيُعاد المحاولة";
    if (LX.layer) LX.layer.redraw();
    rvSync();
    if (S.prod === "sat") { satNote(); return; }
    const n = $("liCount"); if (n && S.prod !== "radar") n.textContent = liLate() + (f ? (LX.shown ? `مواضع البرق: ${num(LX.shown)}` : "لا برق في هذه الساعة") : "");
  }
  function liLate() {
    return LX.srcEnd && Date.now() - LX.srcEnd > 40 * 60e3
      ? `مصدر البرق (القمر الأوروبي) متوقف منذ ${new Date(LX.srcEnd).toDateString() === new Date().toDateString() ? "" : "أمس "}${fmtClock.format(LX.srcEnd)}، المعروض آخر ما أرسله. ` : "";
  }

  function liLegend() {
    if (S.prod === "sat") return satLegend();
    if (S.prod === "radar") return rvLegend();
    const svg = (c) => `<svg viewBox="-6 -6 12 12" width="13" height="13"><path d="M-0.1,-5 L3,-5 L1,-1 L3,-1 L-2.2,5 L-0.4,0.4 L-2.4,0.4 Z" fill="${c}" stroke="#1a1000" stroke-width=".7" stroke-linejoin="round"/></svg>`;
    const keys = LI_AGES.map(([m, c], i) => `<span>${svg(c)}${i === 0 ? `آخر ${num(m)} د` : `حتى ${num(m)} د`}</span>`).join("");
    setMini(`linear-gradient(to right, ${LI_AGES.map(([m, c]) => c).join(", ")})`);
    $("legend").innerHTML = `<div class="legend-title"><span>البرق المرصود من القمر الأوروبي، يتحدث كل ٥ دقائق</span><span id="liCount">${liLate()}${LX.shown ? `مواضع البرق: ${num(LX.shown)}` : ""}</span></div>
      <div class="bolt-key">${keys}</div>`;
  }


  // ------------------------------------------------------------------ live satellite clouds
  // One look only (Fahad 2 Dec 2026, a screen recording of the «Meteosat FCI GeoColour» loop: «احذف جميع الألوان
  // الموجودة واجعلها بهذا الشكل تماما وعلى الكرة الأرضية كاملة»): EUMETSAT's GeoColour picture of the third-generation
  // Meteosat over 0° (true colour by day; by night high clouds white, low clouds and fog pale blue, city lights
  // golden over a dark blue ground), every 10 minutes for the last 3 hours, drawn as the service sends it (no
  // repainting). The rest of the globe: NOAA's GeoColour from GOES-East and GOES-West (NASA GIBS, newest picture),
  // and where no satellite has GeoColour (east Asia and Australia) the world infrared cloud map of EUMETSAT laid
  // as white over the night lights. The picture alone: the rings of fast-cooling tops were removed (Fahad 3 Dec 2026:
  // «الدوائر الحمراء للخلية التي تبرد بسرعه لا فائدة منها»، then «اترك الخريطة كذا .. وبدون دوائر حمراء ايضا»).
  const SAT_STEP = 10 * 60e3, SAT_BACK = 3 * 3600e3;
  // how far back the slider goes (Fahad 2 Dec 2026: «المهم عندي أتابع حركة الاخاديد لما تكون نشطة»): the last 3 hours
  // every 10 minutes, or the last 2 days every hour to follow a trough across the Mediterranean and the Kingdom
  const SAT_RANGES = { h3: [SAT_STEP, SAT_BACK, "آخر ٣ ساعات"], d2: [3600e3, 48 * 3600e3, "آخر يومين (كل ساعة)"] };
  const SAT_GEO = "mtg_fd:rgb_geocolour";
  const SAT = { view: "geo", range: SAT_RANGES[store.get("satr")] ? store.get("satr") : "h3", times: [], img: new Map(), tiles: new Map(), busy: 0,
    failed: false, end: 0, endAt: 0, layer: null };
  map.createPane("sat"); map.getPane("sat").style.zIndex = 610; map.getPane("sat").style.pointerEvents = "none";
  const satKey = (t, v) => v + t;
  async function satLatest() {
    const ac = new AbortController(), kill = setTimeout(() => ac.abort(), 25e3);
    try {
      const r = await fetch(`${LI_WMS.replace("/wms", "/mtg_fd/rgb_geocolour/wms")}?service=WMS&request=GetCapabilities&version=1.3.0`, { cache: "no-store", signal: ac.signal });
      if (!r.ok) return 0;
      const x = await r.text(), m = /<Dimension[^>]*name="time"[^>]*>([^<]+)</.exec(x);
      if (!m) return 0;
      const last = m[1].trim().split(",").pop();
      return Date.parse(last.includes("/") ? last.split("/")[1] : last) || 0;
    } catch (e) { return 0; } finally { clearTimeout(kill); }
  }
  // The whole globe in one picture per time, put together tile by tile on the page:
  //  1. under everything, for east Asia and Australia (no GeoColour satellite there in a free service): the day side
  //     from NASA's Blue Marble and the night side dark blue with the city lights (Black Marble), split by the sun of
  //     the picture time, with the world infrared cloud map of EUMETSAT laid on as white clouds;
  //  2. GOES-West and GOES-East GeoColour (NOAA, through NASA GIBS, newest picture);
  //  3. Meteosat (0°) GeoColour of EUMETSAT at the picture time, the main picture.
  // Each satellite fades out towards the edge of its view (great-circle distance from the point under it 66-73°),
  // so the dark limb and the stretched edge pixels never show and the pictures join softly.
  const SAT_SRC = [   // [name, longitude under the satellite]
    ["goesW", -137.2], ["goesE", -75.2], ["mtg", 0]];
  const SAT_GIBS = "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/";
  const SAT_STATIC = new Map();   // tiles that do not change with the picture time (kept while the page is open)
  function satImg(url) {
    return fetch(url, { mode: "cors" }).then((r) => (r.ok && (r.headers.get("content-type") || "").startsWith("image/") ? r.blob() : null))
      .then((b) => (b ? createImageBitmap(b) : null)).catch(() => null);
  }
  function satOnce(key, url) {   // a static tile, fetched once
    if (!SAT_STATIC.has(key)) { SAT_STATIC.set(key, satImg(url)); if (SAT_STATIC.size > 600) SAT_STATIC.delete(SAT_STATIC.keys().next().value); }
    return SAT_STATIC.get(key);
  }
  // a GIBS tile of maximum level lvl for tile c (a part of the parent tile when c is finer): [bitmap, sx, sy, sw]
  function satGibs(id, time, lvl, ext, c, fixed) {
    const d = Math.max(0, c.z - lvl), z = c.z - d, x = c.x >> d, y = c.y >> d, sw = 256 >> d;
    const url = `${SAT_GIBS}${id}/default/${time}/GoogleMapsCompatible_Level${lvl}/${z}/${y}/${x}.${ext}`;
    const p = fixed ? satOnce(url, url) : satImg(url);
    return p.then((b) => (b ? [b, (c.x - (x << d)) * sw, (c.y - (y << d)) * sw, sw] : null));
  }
  function satWms(layer, t, c, fixed) {
    const R = 20037508.342789244, sz = 2 * R / 2 ** c.z, x0 = -R + c.x * sz, y1 = R - c.y * sz;
    const url = `${LI_WMS}?service=WMS&request=GetMap&version=1.3.0&layers=${layer}&styles=&crs=EPSG:3857` +
      `&bbox=${[x0, y1 - sz, x0 + sz, y1].join(",")}&width=256&height=256&format=image/png&transparent=true${t ? `&time=${liTimeISO(t)}` : ""}`;
    return (fixed ? satOnce(url, url) : satImg(url)).then((b) => (b ? [b, 0, 0, 256] : null));
  }
  function satPix(src) {   // a source [bitmap, sx, sy, sw] -> 256x256 RGBA pixels, or null
    if (!src) return null;
    const cv = document.createElement("canvas"); cv.width = cv.height = 256;
    const cx = cv.getContext("2d", { willReadFrequently: true });
    cx.imageSmoothingEnabled = true;
    cx.drawImage(src[0], src[1], src[2], src[3], src[3], 0, 0, 256, 256);
    try { return cx.getImageData(0, 0, 256, 256).data; } catch (e) { return null; }
  }
  function satSun(t) {   // the point under the sun at time t: [lat, lon] in radians
    const d = new Date(t), n = (t - Date.UTC(d.getUTCFullYear(), 0, 1)) / 864e5;
    const g = 2 * Math.PI / 365 * n, dec = 0.4093 * Math.sin(2 * Math.PI * (284 + n) / 365);
    const eq = 229.18 * (0.000075 + 0.001868 * Math.cos(g) - 0.032077 * Math.sin(g) - 0.014615 * Math.cos(2 * g) - 0.040849 * Math.sin(2 * g));
    const utcMin = d.getUTCHours() * 60 + d.getUTCMinutes() + eq;
    return [dec, (180 - utcMin / 4) * Math.PI / 180];
  }
  const SatTiles = L.GridLayer.extend({
    createTile(c, done) {
      const tile = document.createElement("canvas");
      tile.width = tile.height = 256;
      const t = this.options.t;
      Promise.all([
        satGibs("BlueMarble_NextGeneration", "default", 8, "jpg", c, true),
        satGibs("VIIRS_Black_Marble", "2016-01-01", 8, "png", c, true),
        satWms("mumi:worldcloudmap_ir108", 0, c, true),
        satGibs("GOES-West_ABI_GeoColor", "default", 7, "png", c, false),
        satGibs("GOES-East_ABI_GeoColor", "default", 7, "png", c, false),
        satWms(SAT_GEO, t, c, false),
      ]).then(([bm, bk, ir, gw, ge, mtg]) => {
        const day = satPix(bm), night = satPix(bk), cl = satPix(ir), srcs = [satPix(gw), satPix(ge), satPix(mtg)];
        const cx = tile.getContext("2d"), im = cx.createImageData(256, 256), o = im.data;
        const n = 256 * 2 ** c.z, [sLat, sLon] = satSun(t), sinS = Math.sin(sLat), cosS = Math.cos(sLat);
        const lons = new Float32Array(256), cosLat = new Float32Array(256), sinLat = new Float32Array(256);
        for (let i = 0; i < 256; i++) lons[i] = ((c.x * 256 + i + 0.5) / n * 360 - 180) * Math.PI / 180;
        for (let j = 0; j < 256; j++) { const la = Math.atan(Math.sinh(Math.PI * (1 - 2 * (c.y * 256 + j + 0.5) / n))); cosLat[j] = Math.cos(la); sinLat[j] = Math.sin(la); }
        const subs = SAT_SRC.map(([, lo]) => lo * Math.PI / 180), c66 = Math.cos(66 * Math.PI / 180), c73 = Math.cos(73 * Math.PI / 180);
        for (let j = 0; j < 256; j++) for (let i = 0; i < 256; i++) {
          const k = 4 * (j * 256 + i);
          // the base: day or night by the sun (soft over a few degrees around the edge of daylight)
          const el = sinLat[j] * sinS + cosLat[j] * cosS * Math.cos(lons[i] - sLon);
          const w = Math.min(1, Math.max(0, (el + 0.1) / 0.2));
          let r = 35, g = 42, b = 72;
          if (night) { const v = (night[k] + night[k + 1] + night[k + 2]) / 3, lt = Math.max(0, v - 40) / 215;
            r = 255 - (255 - r) * (1 - lt * 1.0); g = 255 - (255 - g) * (1 - lt * 0.85); b = 255 - (255 - b) * (1 - lt * 0.45); }
          if (day && w > 0) { r = r * (1 - w) + day[k] * w; g = g * (1 - w) + day[k + 1] * w; b = b * (1 - w) + day[k + 2] * w; }
          if (cl && cl[k + 3] > 8) {   // clouds from the infrared: white by day, white to pale blue by night
            const a = Math.min(0.95, Math.max(0, (cl[k] - 88) / 120));
            const cr = 235 - 30 * (1 - w) * (1 - a), cg = 238 - 18 * (1 - w) * (1 - a), cb = 242;
            r = r * (1 - a) + cr * a; g = g * (1 - a) + cg * a; b = b * (1 - a) + cb * a;
          }
          // the satellites in turn (GOES-West, GOES-East, Meteosat on top), each fading out near the edge of its view
          for (let q = 0; q < 3; q++) {
            const p = srcs[q];
            if (!p || p[k + 3] < 8) continue;
            const cc = cosLat[j] * Math.cos(lons[i] - subs[q]);
            if (cc <= c73) continue;
            const a = Math.min(1, (cc - c73) / (c66 - c73)) * p[k + 3] / 255;
            r = r * (1 - a) + p[k] * a; g = g * (1 - a) + p[k + 1] * a; b = b * (1 - a) + p[k + 2] * a;
          }
          o[k] = r; o[k + 1] = g; o[k + 2] = b; o[k + 3] = 255;
        }
        cx.putImageData(im, 0, 0);
        done(null, tile);
      }).catch(() => done(null, tile));
      return tile;
    },
  });
  function satTileLayer(t) {
    const k = satKey(t, "geo");
    let l = SAT.tiles.get(k);
    if (!l) {
      l = new SatTiles({ t, pane: "sat", tileSize: 256, maxNativeZoom: 8, maxZoom: 19, minZoom: 1, keepBuffer: 1,
        updateWhenIdle: true, opacity: 0, attribution: "صور الأقمار الصناعية: EUMETSAT، NOAA/NASA" });
      l._ready = false;
      l.on("load", () => { l._ready = true; if (l === SAT.want) satShowLayer(l); });
      SAT.tiles.set(k, l);
    }
    return l;
  }
  function satShowLayer(l) {   // the new picture appears when its tiles are in; the previous one goes then
    l.setOpacity(1);
    for (const [k, x] of SAT.tiles) if (x !== l && x !== SAT.pre && map.hasLayer(x)) { x.setOpacity(0); map.removeLayer(x); }
    SAT.shown = l;
  }
  async function satLoad() {
    if (SAT.busy && Date.now() - SAT.busy < 90e3) return;
    const run = SAT.busy = Date.now();
    // the newest time is asked again every 5 minutes, and every call once the newest picture is over 35 minutes old
    if (!SAT.endAt || Date.now() - SAT.endAt > 5 * 60e3 || Date.now() - SAT.end > 35 * 60e3) { const e = await satLatest(); if (e) { SAT.end = e; SAT.endAt = Date.now(); } }
    SAT.failed = !SAT.end;
    const [step, back] = SAT_RANGES[SAT.range];
    const top = Math.floor((SAT.end || Date.now() - 25 * 60e3) / SAT_STEP) * SAT_STEP, last = Math.floor(top / step) * step;
    const times = [];
    for (let t = last - back; t <= last; t += step) times.push(t);
    if (last !== top) times.push(top);   // the newest picture always last
    const changed = times.join() !== SAT.times.join();
    SAT.times = times;
    for (const [k, l] of SAT.tiles) { const t = +k.replace(/^\D+/, ""); if (t < times[0]) { if (map.hasLayer(l)) map.removeLayer(l); SAT.tiles.delete(k); } }
    if (changed && LX.on && S.prod === "sat") liFrames();
    if (SAT.busy === run) SAT.busy = 0;
    if (LX.on && S.prod === "sat") { satNote(); const f = S.frames[S.idx]; if (f) satSync(f); }
  }
  function satTimes() {
    if (LX.on && S.prod === "sat") liFrames();
  }
  function satSync(f) {
    if (!(LX.on && S.prod === "sat") || !f) return;
    if (map.getMinZoom() > 1) map.setMinZoom(1);   // the whole globe can be seen in this layer
    if ($("satVidBtn")) $("satVidBtn").hidden = false;
    document.body.classList.add("sat-live");   // the picture alone: no place names and no lightning bolts (Fahad 2 Dec 2026)
    const l = satTileLayer(f.t);
    SAT.want = l;
    if (!map.hasLayer(l)) l.addTo(map);
    if (l._ready) satShowLayer(l);
    // the next picture loads behind, so stepping or playing does not wait
    const i = SAT.times.indexOf(f.t), nt = SAT.times[i + 1];
    if (SAT.pre && SAT.pre !== l && SAT.pre !== SAT.shown && map.hasLayer(SAT.pre)) map.removeLayer(SAT.pre);
    SAT.pre = null;
    if (nt) { const n = satTileLayer(nt); if (!map.hasLayer(n)) { n.setOpacity(0); n.addTo(map); } SAT.pre = n; }
  }
  function satOff() {
    for (const l of SAT.tiles.values()) if (map.hasLayer(l)) map.removeLayer(l);
    if ($("satVidBtn")) $("satVidBtn").hidden = true;
    if ($("satRangeBtn")) $("satRangeBtn").hidden = true;
    document.body.classList.remove("sat-live");
    if (map.getMinZoom() < 4) { map.setMinZoom(4); if (map.getZoom() < 4) map.setZoom(4); }
    SAT.shown = SAT.pre = SAT.want = null;
  }
  function satNote() {
    const n = $("liCount");
    if (!n) return;
    const late = SAT.end && Date.now() - SAT.end > 60 * 60e3 ? `مصدر الصور متوقف منذ ${fmtClock.format(SAT.end)}، المعروض آخر ما أرسله. ` : "";
    n.textContent = late;
  }
  function satLegend() {
    setMini("linear-gradient(to right, #1c2340, #3b4a78, #9fc3ef, #f2f2f2, #e8b45a)");
    const chips = Object.entries(SAT_RANGES).map(([k, [, , n]]) => `<button type="button" class="chip${k === SAT.range ? " active" : ""}" data-satr="${k}">${n}</button>`).join("");
    $("legend").innerHTML = `<div class="legend-title"><span>الأقمار الصناعية بالألوان الطبيعية</span><span id="liCount"></span></div>
      <div class="sat-chips">${chips}</div>
      <div class="legend-title"><span>نهارًا كما تراها العين، وليلًا السحب العالية بيضاء والمنخفضة والضباب زرقاء فاتحة وأضواء المدن ذهبية</span></div>`;
    $("legend").querySelectorAll("[data-satr]").forEach((b) => b.addEventListener("click", (e) => {
      e.stopPropagation();
      satSetRange(b.dataset.satr);
    }));
    satNote();
    satRangeLabel();
  }
  function satSetRange(k) {
    if (SAT.range === k || !SAT_RANGES[k]) return;
    SAT.range = k; store.set("satr", k); stop();
    satOff(); SAT.busy = 0; satLegend();
    satLoad().then(() => { S.frames = SAT.times.map((t) => ({ t })); S.idx = S.frames.length - 1; liShow(); });
  }
  // the range on the time bar itself (Fahad 2 Dec 2026: the choice inside the folded key was not seen): one tap switches
  // between the last 3 hours and the last 2 days
  function satRangeLabel() { const b = $("satRangeBtn"); if (b) b.textContent = SAT.range === "d2" ? "يومان" : "٣ ساعات"; }

  // the sources line sits just above the time bar (its height changes with the legend): --mbh on the map
  (function () {
    const mb = document.querySelector(".map-bottom"), mp = map.getContainer();
    if (!mb) return;
    const set = () => mp.style.setProperty("--mbh", mb.offsetHeight + "px");
    set();
    if (window.ResizeObserver) new ResizeObserver(set).observe(mb); else window.addEventListener("resize", set);
    const at = mp.querySelector(".leaflet-control-attribution");
    if (at) at.addEventListener("click", (e) => { if (e.target.tagName !== "A") at.classList.toggle("open"); });
  })();

  // ------------------------------------------------------------------ satellite loop as a video
  // (Fahad 2 Dec 2026: «ابي احفظها فيديو وعليها شعاري»): a camera button in the time bar of the satellite layer makes an
  // MP4 of the chosen range (last 3 hours or last 2 days) over the map as it is on screen (the satellite picture, the
  // view as the full-size Meteosat picture, no names, bolts or borders), under the strip with his name and logo (model/mapvideo.js, SWRF_VIDEO).
  const SATV = { busy: false };
  (function () {
    const b = document.createElement("button");
    b.className = "icon-btn"; b.id = "satVidBtn"; b.hidden = true; b.title = "صنع فيديو"; b.setAttribute("aria-label", "صنع فيديو");
    b.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="6" width="13" height="12" rx="2"/><path d="M15 10l6-3v10l-6-3z"/></svg>';
    b.style.cssText = "display:inline-flex;align-items:center;justify-content:center";
    $("btnNext").after(b);
    b.onclick = () => satVideo();
    const rb = document.createElement("button");
    rb.className = "icon-btn"; rb.id = "satRangeBtn"; rb.hidden = true; rb.title = "المدة: آخر ٣ ساعات أو آخر يومين"; rb.setAttribute("aria-label", rb.title);
    rb.style.cssText = "width:auto;min-width:44px;padding:0 10px;font-size:.78rem;white-space:nowrap;border-radius:999px";
    b.after(rb);
    rb.onclick = () => satSetRange(SAT.range === "d2" ? "h3" : "d2");
    const css = document.createElement("style");
    css.textContent = `#satVidBtn[hidden],#satRangeBtn[hidden]{display:none!important}
body.sat-live .leaflet-labels-pane, body.sat-live .leaflet-lightning-pane{display:none!important}
.satv-box{position:fixed;inset:0;z-index:3000;background:rgba(0,0,0,.72);display:flex;align-items:center;justify-content:center;padding:16px}
.satv-card{background:var(--surface,#161616);color:var(--ink,#fff);border:1px solid var(--line,#333);border-radius:14px;padding:14px;width:min(560px,100%);max-height:92vh;overflow:auto;direction:rtl}
.satv-card h4{margin:0 0 8px;font-size:.95rem}.satv-card video{width:100%;border-radius:10px;background:#000;display:block;margin-top:8px}
.satv-card .vid-row{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
.satv-card .vid-lab{font-size:.8rem;color:var(--muted,#8a8a8a);margin:8px 0 6px}
.satv-card .vid-chips{display:flex;gap:6px;flex-wrap:wrap}
.satv-card .vid-chips button{border:1px solid var(--line,#333);background:transparent;color:inherit;border-radius:999px;padding:6px 12px;font:inherit;font-size:.85rem}
.satv-card .vid-chips button.on{background:#4a86f5;border-color:#4a86f5;color:#fff}
.satv-card .vid-span{margin:10px 0 0;font-size:.8rem}`;
    document.head.appendChild(css);
  })();
  const fmtEN = new Intl.DateTimeFormat("en-GB", { timeZone: TZ, day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit", hour12: true });
  // the picture's layers on screen, bottom to top: the satellite tiles of the frame shown, then the borders and names
  function satvLayers(kind) {
    const mr = map.getContainer().getBoundingClientRect(), out = [];
    const vis = (e) => { for (let x = e; x && x !== map.getContainer(); x = x.parentElement) { const st = getComputedStyle(x); if (st.display === "none" || st.visibility === "hidden" || +st.opacity < 0.05) return false; } return true; };
    const panes = kind === "radar" ? ["radar", "regions"] : ["sat"];
    for (const pn of panes) {
      const pane = pn === "sat" ? SAT.shown && SAT.shown.getContainer() : map.getPane(pn);   // only the frame shown
      if (!pane) continue;
      for (const e of pane.querySelectorAll("canvas, svg")) {
        if (e.tagName.toLowerCase() === "svg" && e.closest("canvas")) continue;
        if (!vis(e)) continue;
        const r = e.getBoundingClientRect();
        if (!r.width || !r.height || r.right < mr.left || r.left > mr.right || r.bottom < mr.top || r.top > mr.bottom) continue;
        out.push({ e, r });
      }
    }
    return { mr, out };
  }
  async function satvSvg(e) {
    const c = e.cloneNode(true);
    c.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    c.setAttribute("width", e.getBoundingClientRect().width); c.setAttribute("height", e.getBoundingClientRect().height);
    c.style.transform = "";
    const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(c)], { type: "image/svg+xml" }));
    try { const im = new Image(); im.src = url; await im.decode(); return im; } finally { setTimeout(() => URL.revokeObjectURL(url), 1000); }
  }
  // the basemap under the radar, read once per video (tiles fetched again so the page may read them; the toned-down
  // satellite base gets its CSS filter applied by hand, since phones do not all support canvas filters)
  function satvTone(d) {   // brightness(.64) contrast(1.1) saturate(.62) sepia(.14), in that order
    const s = 0.62, a = 0.14;
    for (let k = 0; k < d.length; k += 4) {
      let r = d[k] * 0.64, g = d[k + 1] * 0.64, b = d[k + 2] * 0.64;
      r = (r - 127.5) * 1.1 + 127.5; g = (g - 127.5) * 1.1 + 127.5; b = (b - 127.5) * 1.1 + 127.5;
      const r1 = (0.213 + 0.787 * s) * r + (0.715 - 0.715 * s) * g + (0.072 - 0.072 * s) * b;
      const g1 = (0.213 - 0.213 * s) * r + (0.715 + 0.285 * s) * g + (0.072 - 0.072 * s) * b;
      const b1 = (0.213 - 0.213 * s) * r + (0.715 - 0.715 * s) * g + (0.072 + 0.928 * s) * b;
      const r2 = (1 - 0.607 * a) * r1 + 0.769 * a * g1 + 0.189 * a * b1;
      const g2 = 0.349 * a * r1 + (1 - 0.314 * a) * g1 + 0.168 * a * b1;
      const b2 = 0.272 * a * r1 + 0.534 * a * g1 + (1 - 0.869 * a) * b1;
      d[k] = r2; d[k + 1] = g2; d[k + 2] = b2;
    }
  }
  async function satvBase(size, mr) {
    const cv = document.createElement("canvas"); cv.width = size.W; cv.height = size.H - size.H0;
    const ctx = cv.getContext("2d", { willReadFrequently: true }), sc = size.s;
    ctx.fillStyle = "#111"; ctx.fillRect(0, 0, cv.width, cv.height);
    let tone = false;
    const jobs = [];
    for (const im of map.getPane("tilePane").querySelectorAll("img.leaflet-tile-loaded")) {
      const r = im.getBoundingClientRect(), cont = im.closest(".leaflet-layer");
      if (!r.width || r.right < mr.left || r.left > mr.right || r.bottom < mr.top || r.top > mr.bottom) continue;
      if (cont && +getComputedStyle(cont).opacity < 0.05) continue;
      if (im.closest(".sat-dark")) tone = true;
      jobs.push(satImg(im.src).then((b) => { if (b) ctx.drawImage(b, (r.left - mr.left) * sc, (r.top - mr.top) * sc, r.width * sc, r.height * sc); }));
    }
    for (const c of map.getPane("tilePane").querySelectorAll(".paper-base canvas.leaflet-tile-loaded")) {   // the light map: drawn by the page
      const r = c.getBoundingClientRect(), cont = c.closest(".leaflet-tile-container");
      if (!r.width || (cont && +getComputedStyle(cont).opacity < 0.05)) continue;
      ctx.drawImage(c, (r.left - mr.left) * sc, (r.top - mr.top) * sc, r.width * sc + 0.5, r.height * sc + 0.5);
    }
    await Promise.all(jobs);
    if (tone) { try { const d = ctx.getImageData(0, 0, cv.width, cv.height); satvTone(d.data); ctx.putImageData(d, 0, 0); } catch (e) { /* unreadable */ } }
    return cv;
  }
  async function satvFrame(size, sub, t, kind) {
    const { mr, out } = satvLayers(kind);
    if (!size.W) {
      const s = Math.min(3, 1280 / Math.max(mr.width, mr.height * 1.08));
      const r16 = (v) => Math.max(16, Math.ceil(v / 16) * 16);
      size.s = s; size.W = r16(mr.width * s); size.H0 = Math.round(Math.max(70, size.W * 0.075) / 2) * 2;
      size.H = r16(size.H0 + mr.height * s);
      size.cv = document.createElement("canvas"); size.cv.width = size.W; size.cv.height = size.H;
    }
    const ctx = size.cv.getContext("2d"), sc = size.s;
    ctx.fillStyle = "#111"; ctx.fillRect(0, 0, size.W, size.H);
    ctx.save(); ctx.beginPath(); ctx.rect(0, size.H0, size.W, size.H - size.H0); ctx.clip();
    if (kind === "radar") { if (!size.base) size.base = await satvBase(size, mr); ctx.drawImage(size.base, 0, size.H0); }
    for (const { e, r } of out) {
      const src = e.tagName.toLowerCase() === "svg" ? await satvSvg(e).catch(() => null) : e;
      if (src) ctx.drawImage(src, (r.left - mr.left) * sc, size.H0 + (r.top - mr.top) * sc, r.width * sc, r.height * sc);
    }
    // then the Meteosat GeoColour picture itself for the whole view at the video's full size, as the service sends it
    // (Fahad 2 Dec 2026: «نفس الجودة والدقه والالوان» of the 48 h loops, which were made this way)
    if (t && kind !== "radar") {
      const b = map.getBounds(), p0 = L.CRS.EPSG3857.project(b.getSouthWest()), p1 = L.CRS.EPSG3857.project(b.getNorthEast());
      const w = size.W, h = size.H - size.H0;
      const im = await satImg(`${LI_WMS}?service=WMS&request=GetMap&version=1.3.0&layers=${SAT_GEO}&styles=&crs=EPSG:3857` +
        `&bbox=${[p0.x, p0.y, p1.x, p1.y].join(",")}&width=${w}&height=${h}&format=image/png&transparent=true&time=${liTimeISO(t)}`);
      if (im) ctx.drawImage(im, 0, size.H0, w, h);
    }
    ctx.restore();
    SWRF_VIDEO.strip(ctx, size.W, size.H0, kind === "radar" ? "Rain radar (NCM radars via RainViewer)" : "Satellite GeoColour (EUMETSAT, NOAA/NASA)", sub);
    return size.cv;
  }
  async function satvReady(t0, kind, t) {   // the frame's satellite tiles (or radar picture) are in, or 25 s passed
    while (Date.now() - t0 < 25e3) {
      if (kind === "radar" ? RV.canvas && RV.canvas._drawnT === t : SAT.want && SAT.want._ready && SAT.shown === SAT.want) return true;
      await new Promise((r) => setTimeout(r, 150));
    }
    return false;
  }
  async function satVideo() {
    const kind = S.prod;
    if (SATV.busy || !window.SWRF_VIDEO || !(LX.on && (kind === "sat" || kind === "radar")) || !S.frames.length) return;
    SATV.busy = true; stop();
    const box = document.createElement("div");
    box.className = "satv-box";
    box.innerHTML = `<div class="satv-card"><h4>${kind === "radar" ? "فيديو الرادار" : "فيديو صور الأقمار الصناعية"}</h4><p class="vid-msg">جارٍ التجهيز…</p><div class="vid-out"></div><div class="vid-row"><button type="button" class="vid-act alt satv-close">إغلاق</button></div></div>`;
    document.body.appendChild(box);
    const msg = (t) => { box.querySelector(".vid-msg").textContent = t; };
    let closed = false;
    box.querySelector(".satv-close").onclick = () => { closed = true; box.remove(); };
    const idx0 = S.idx, all = S.frames.slice();
    let frames = all;
    // the radar's period (Fahad 2 Dec 2026: «خلني أقدر أحدد الوقت. ساعة»): how long, ending now or at the time shown
    if (kind === "radar" && all.length > 2) {
      const T = (f) => +f.t, last = T(all[all.length - 1]), first = T(all[0]), here = T(all[Math.min(idx0, all.length - 1)]);
      const span = (last - first) / 3600e3, hrs = [1, 2, 3, 6, 12].filter((h) => h < span + 0.2);
      const atEnd = idx0 >= all.length - 1;
      const pick = await new Promise((done) => {
        const hm = (t) => new Intl.DateTimeFormat(LOC, { timeZone: TZ, hour: "numeric", minute: "2-digit" }).format(new Date(t));
        let H = hrs.includes(1) ? 1 : hrs[0] || null, E = "now";
        const out = box.querySelector(".vid-out");
        const draw = () => {
          const end = E === "now" ? last : here, a = H ? end - H * 3600e3 : first;
          const cnt = all.filter((f) => T(f) >= a - 1 && T(f) <= end + 1).length;
          out.innerHTML = `<div class="vid-lab">المدة</div><div class="vid-chips">${hrs.map((h) => `<button type="button" data-h="${h}" class="${h === H ? "on" : ""}">${h === 1 ? "ساعة" : h === 2 ? "ساعتان" : num(h) + " ساعات"}</button>`).join("")}<button type="button" data-h="0" class="${!H ? "on" : ""}">الكل (${num(Math.round(span))} س)</button></div>` +
            (atEnd ? "" : `<div class="vid-lab">تنتهي عند</div><div class="vid-chips"><button type="button" data-e="now" class="${E === "now" ? "on" : ""}">آخر صورة ${hm(last)}</button><button type="button" data-e="here" class="${E === "here" ? "on" : ""}">الساعة المعروضة ${hm(here)}</button></div>`) +
            `<p class="muted vid-span">من ${hm(a < first ? first : a)} إلى ${hm(end)}، ${num(cnt)} صورة</p><div class="vid-row"><button type="button" class="vid-act satv-go">اصنع الفيديو</button></div>`;
          out.querySelectorAll("[data-h]").forEach((b) => b.onclick = () => { H = +b.dataset.h || null; draw(); });
          out.querySelectorAll("[data-e]").forEach((b) => b.onclick = () => { E = b.dataset.e; draw(); });
          out.querySelector(".satv-go").onclick = () => { out.innerHTML = ""; done([a, end]); };
        };
        msg("اختر مدة الفيديو.");
        box.querySelector(".satv-close").addEventListener("click", () => done(null));
        draw();
      });
      if (!pick) { SATV.busy = false; return; }
      frames = all.filter((f) => T(f) >= pick[0] - 1 && T(f) <= pick[1] + 1);
      if (frames.length < 2) frames = all;
    }
    const off = all.indexOf(frames[0]), n = frames.length, size = { per: kind === "radar" ? (n > 60 ? 2 : 3) : SAT.range === "d2" ? 3 : 4 };
    await SWRF_VIDEO.logoReady;
    let skipped = 0, blob = null;
    try {
      blob = await SWRF_VIDEO.encode(size, n, async (i) => {
        if (closed) throw new Error("closed");
        msg(`جارٍ تجهيز الصورة ${num(i + 1)} من ${num(n)}…`);
        S.idx = off + i; liShow();
        if (!(await satvReady(Date.now(), kind, frames[i].t))) { skipped++; if (size.W) return null; }
        return satvFrame(size, `${fmtEN.format(frames[i].t)} Makkah time`, frames[i].t, kind);
      }, msg);
    } catch (e) { if (!closed) console.error("[satvideo]", e); }
    S.idx = Math.min(idx0, S.frames.length - 1); liShow();
    SATV.busy = false;
    if (closed) return;
    if (!blob) { msg("تعذّر صنع الفيديو، حاول مرة أخرى."); return; }
    const a = frames[0].t, z = frames[n - 1].t, d = (t) => new Date(t + 3 * 3600e3).toISOString().slice(0, 16).replace("T", " ").replace(":", "");
    const name = `${kind === "radar" ? "رادار" : "قمر صناعي"} ${d(a)} - ${d(z)}.mp4`;
    const url = URL.createObjectURL(blob);
    const file = (() => { try { return new File([blob], name, { type: "video/mp4" }); } catch (e) { return null; } })();
    const canShare = file && navigator.canShare && navigator.canShare({ files: [file] });
    box.querySelector(".vid-out").innerHTML = `<video controls playsinline muted loop autoplay src="${url}"></video>
      <div class="vid-row">${canShare ? '<button type="button" class="vid-act satv-share">مشاركة أو حفظ</button>' : ""}
      <a class="vid-act ${canShare ? "alt" : ""}" href="${url}" download="${name}">تنزيل الفيديو</a></div>`;
    if (canShare) box.querySelector(".satv-share").onclick = () => navigator.share({ files: [file], title: name.replace(/\.mp4$/, "") }).catch(() => {});
    const mb = blob.size / 1048576;
    msg(`جاهز: ${num(n - skipped)} صورة، الحجم ${num(mb, mb < 10 ? 1 : 0)} ميغابايت. يظهر اسمك وشعارك في أعلى الفيديو.`);
  }

  // ------------------------------------------------------------------ the model map as a picture or a video
  // (Fahad 5 Dec 2026: «أحتاج احفظها بدون ما اصور الشاشة وتكون بعلامة مائية وشعاري ويذكر اليوم والتاريخ» and «علامة فيديو
  // بحيث لو بغيت اشغل من الخريطة المطر كل ساعة اختار من كذا الى كذا»). The map is drawn again on one canvas as it is on
  // screen: the basemap tiles, the model picture of the frame (fetched itself, so a fade between frames never shows), the
  // borders, arrows, bolts and names, a soft diagonal watermark, the colour key under it, and the strip with his name and
  // logo and the day and date on top (English, like the videos and map pictures: Fahad 29 Nov 2026).
  const MX = { busy: false };
  const MX_EN = { refl: "Composite radar reflectivity", rain1h: "Hourly rain", rh700: "Relative humidity at 700 hPa",
    cape: "Instability energy (CAPE)", ivt: "Atmospheric rivers (water vapour transport)", refl_day: "Daily max reflectivity",
    rain24: "Accumulated rain (12 to 12)", tsprob: "Thunderstorm probability (12 to 12)", svr: "Severe storm probability",
    wind: "Wind", wup: "Updraft", radar: "Rain radar", sat: "Satellite", lightning: "Lightning" };
  const MX_UNIT = { "٪": "%", "ملم": "mm", "ديسيبل": "dBZ", "جول/كغ": "J/kg", "كغ/م/ث": "kg/m/s", "م/ث": "m/s", "كم/س": "km/h", "°م": "°C" };
  const fmtDayEN = new Intl.DateTimeFormat("en-GB", { timeZone: TZ, weekday: "long", day: "numeric", month: "long", year: "numeric" });
  const fmtHourEN = new Intl.DateTimeFormat("en-GB", { timeZone: TZ, hour: "numeric", hour12: true });
  const fmtShortEN = new Intl.DateTimeFormat("en-GB", { timeZone: TZ, weekday: "short", day: "numeric", month: "short", hour: "numeric", hour12: true });
  const mxModel = () => (MODEL === "ec" ? "ECMWF" : "GFS");
  function mxTitle() {
    if (LX.on) return MX_EN[S.prod] || "Live map";
    if (S.prod === "svr") return `${MX_EN.svr} · ${mxModel()} 0.25°`;
    const p = S.man && S.man.products[S.prod];
    return `${MX_EN[S.prod] || (p && p.label) || "Model map"} · high-resolution model (${mxModel()})`;
  }
  function mxWhen(i) {   // the day and date (and hour) of frame i, in English
    const f = S.frames[i];
    if (!f) return "";
    if (LX.on) return f.t ? `${fmtDayEN.format(new Date(+f.t))}, ${fmtEN.format(new Date(+f.t)).split(", ").pop()} Makkah time` : "";
    if (S.prod === "svr") { const x = SVR().j && SVR().j.days[f.svr]; return x ? fmtDayEN.format(new Date(x.d + "T09:00:00Z")) : ""; }
    const t0 = Date.parse(S.man.init);
    if (f.single) return `From ${fmtShortEN.format(new Date(t0 + f.from * 3600e3))} to ${fmtShortEN.format(new Date(t0 + f.to * 3600e3))} Makkah time`;
    if (f.date) return fmtDayEN.format(new Date(Date.UTC(+f.date.slice(0, 4), +f.date.slice(4, 6) - 1, +f.date.slice(6, 8), 9)));
    const t = new Date(t0 + f.h * 3600e3);
    return `${fmtDayEN.format(t)}, ${fmtHourEN.format(t)} Makkah time`;
  }
  // the model picture(s) of frame i, with their corners
  async function mxPics(i) {
    const f = S.frames[i];
    if (!f || LX.on) return [];
    if (S.prod === "svr") {
      const x = SVR().j && SVR().j.days[f.svr], e = SVR().j && SVR().j.extent;
      return x ? [{ url: svrURL(x), bounds: [[e[2], e[0]], [e[3], e[1]]] }] : [];
    }
    const d = S.man && S.man.domains[S.dom];
    if (!d) return [];
    let items = null;
    if (d.members) items = memberItems(f).items;
    else if (NEWPAL[S.prod] && d.points) items = [{ id: S.dom, url: frameURL(i), bounds: d.bounds }];
    if (items) {
      if (!items.length) return [];
      const r = await mosaicURL(items).catch(() => null);
      return r ? [{ url: r.url, bounds: r.bounds }] : items.filter((x) => x.url);
    }
    const u = frameURL(i);
    return u ? [{ url: u, bounds: d.bounds }] : [];
  }
  const mxImg = (u) => (/^(blob|data):/.test(u) ? satImg(u) : satImg(u + (u.includes("?") ? "&" : "?") + "c=1"));
  // the basemap tiles under the map (fetched again so the page may read them), each layer at its own strength
  async function mxBase(size, mr) {
    const cv = document.createElement("canvas"); cv.width = size.W; cv.height = size.mh;
    const ctx = cv.getContext("2d", { willReadFrequently: true }), sc = size.s;
    ctx.fillStyle = "#111"; ctx.fillRect(0, 0, cv.width, cv.height);
    const layers = [...map.getPane("tilePane").querySelectorAll(".leaflet-layer")];
    for (const lay of layers) {
      const op = +getComputedStyle(lay).opacity;
      if (op < 0.05 || getComputedStyle(lay).display === "none") continue;
      const tone = lay.classList.contains("sat-dark");
      const lc = document.createElement("canvas"); lc.width = cv.width; lc.height = cv.height;
      const lx = lc.getContext("2d", { willReadFrequently: true }), jobs = [];
      for (const im of lay.querySelectorAll(lay.classList.contains("paper-base") ? "canvas.leaflet-tile-loaded" : "img.leaflet-tile-loaded")) {
        const r = im.getBoundingClientRect();
        if (!r.width || r.right < mr.left || r.left > mr.right || r.bottom < mr.top || r.top > mr.bottom) continue;
        const cont = im.closest(".leaflet-tile-container");
        if (cont && +getComputedStyle(cont).opacity < 0.05) continue;
        if (!im.src) { lx.drawImage(im, (r.left - mr.left) * sc, (r.top - mr.top) * sc, r.width * sc + 0.5, r.height * sc + 0.5); continue; }
        jobs.push(satImg(im.src).then((b) => { if (b) lx.drawImage(b, (r.left - mr.left) * sc, (r.top - mr.top) * sc, r.width * sc + 0.5, r.height * sc + 0.5); }));
      }
      await Promise.all(jobs);
      if (tone) { try { const d = lx.getImageData(0, 0, lc.width, lc.height); satvTone(d.data); lx.putImageData(d, 0, 0); } catch (e) { /* unreadable */ } }
      ctx.globalAlpha = op; ctx.drawImage(lc, 0, 0); ctx.globalAlpha = 1;
    }
    return cv;
  }
  // canvases and drawings above the model picture: radar, borders, arrows and bolts, the towns' canvas
  function mxPanes(mr) {
    const out = [];
    const vis = (e) => { for (let x = e; x && x !== map.getContainer(); x = x.parentElement) { const st = getComputedStyle(x); if (st.display === "none" || st.visibility === "hidden" || +st.opacity < 0.05) return false; } return true; };
    const panes = LX.on && S.prod === "sat" && SAT.shown ? [SAT.shown.getContainer()] : [];
    for (const pn of ["radar", "regions", "lightning", "labels"]) panes.push(map.getPane(pn));
    for (const pane of panes) {
      if (!pane) continue;
      for (const e of pane.querySelectorAll("canvas, svg")) {
        if (e.tagName.toLowerCase() === "svg" && e.closest("canvas")) continue;
        if (!vis(e)) continue;
        const r = e.getBoundingClientRect();
        if (!r.width || !r.height || r.right < mr.left || r.left > mr.right || r.bottom < mr.top || r.top > mr.bottom) continue;
        out.push({ e, r, op: +getComputedStyle(e).opacity || 1 });
      }
    }
    return out;
  }
  // the Arabic names (page text, not pictures): written again with the same font, colour and soft dark halo
  function mxNames(ctx, mr, sc, y0) {
    const range = document.createRange();
    for (const sp of map.getPane("labels").querySelectorAll(".map-name:not(.hid) span")) {
      if (!sp.offsetParent) continue;
      const tn = [...sp.childNodes].find((n) => n.nodeType === 3 && n.textContent.trim());
      if (!tn) continue;
      range.selectNodeContents(tn);
      const tr = range.getBoundingClientRect(), sr = sp.getBoundingClientRect(), st = getComputedStyle(sp);
      if (!tr.width || tr.right < mr.left || tr.left > mr.right || tr.bottom < mr.top || tr.top > mr.bottom) continue;
      const X = (v) => (v - mr.left) * sc, Y = (v) => y0 + (v - mr.top) * sc;
      ctx.save();
      ctx.font = `${st.fontStyle} ${st.fontWeight} ${parseFloat(st.fontSize) * sc}px ${st.fontFamily}`;
      ctx.direction = "rtl"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
      const ink = document.body.classList.contains("paper-map");
      ctx.shadowColor = ink ? "rgba(250,246,237,.95)" : "rgba(0,0,0,.85)"; ctx.shadowBlur = 3 * sc;
      ctx.fillStyle = st.color;
      ctx.fillText(tn.textContent.trim(), X((tr.left + tr.right) / 2), Y((tr.top + tr.bottom) / 2));
      if (sp.parentElement.classList.contains("map-name-p")) {   // the town's dot
        const dot = sp.parentElement.classList.contains("g") ? 3 : 4;
        let cx = null, cy = (tr.top + tr.bottom) / 2;
        if (sr.right - tr.right > 3) cx = sr.right - dot / 2;
        else if (tr.left - sr.left > 3) cx = sr.left + dot / 2;
        else if (tr.top - sr.top > 3) { cx = (tr.left + tr.right) / 2; cy = sr.top + dot / 2; }
        if (cx != null) { ctx.shadowBlur = 2 * sc; ctx.fillStyle = ink ? "#1d2c33" : "#fff"; ctx.beginPath(); ctx.arc(X(cx), Y(cy), dot / 2 * sc, 0, Math.PI * 2); ctx.fill(); }
      }
      ctx.restore();
    }
  }
  function mxWatermark(ctx, x0, y0, w, h, sc) {   // soft diagonal name across the map
    ctx.save();
    ctx.beginPath(); ctx.rect(x0, y0, w, h); ctx.clip();
    const fam = getComputedStyle(document.body).fontFamily || "sans-serif", px = Math.round(Math.max(w, h) * 0.045);
    ctx.font = `500 ${px}px ${fam}`; ctx.direction = "ltr"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillStyle = document.body.classList.contains("paper-map") && !LX.on ? "rgba(36,52,59,.06)" : "rgba(255,255,255,.055)";
    ctx.translate(x0 + w / 2, y0 + h / 2); ctx.rotate(-Math.PI / 7);
    const step = ctx.measureText("Fahad AlEissa").width * 1.9, row = px * 5.2, R = Math.hypot(w, h) / 2 + step;
    for (let y = -R, k = 0; y <= R; y += row, k++) for (let x = -R + (k % 2) * step / 2; x <= R; x += step) ctx.fillText("Fahad AlEissa", x, y);
    ctx.restore();
  }
  function mxLegend(ctx, W, y, HL, sc) {   // the colour key under the map
    ctx.fillStyle = "#111111"; ctx.fillRect(0, y, W, HL);
    const p = LX.on ? null : S.prod === "svr" ? SVR().j && { unit: "٪", legend: SVR().j.legend } : S.man && S.man.products[S.prod];
    if (!p || !p.legend || !p.legend.stops) return;
    const lg = p.legend, fam = getComputedStyle(document.body).fontFamily || "sans-serif";
    const x0 = W * 0.06, x1 = W * 0.94, by = y + HL * 0.22, bh = HL * 0.24;
    const g = ctx.createLinearGradient(x0, 0, x1, 0);
    const col = (x) => rgba(x.c, x.a);
    if (lg.bands) lg.stops.slice(0, -1).forEach((x, i) => { g.addColorStop(x.p, col(x)); g.addColorStop(Math.max(x.p, lg.stops[i + 1].p - 1e-4), col(x)); });
    else lg.stops.forEach((x) => g.addColorStop(Math.max(0, Math.min(1, x.p)), col(x)));
    ctx.fillStyle = g; ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(x0, by, x1 - x0, bh, bh / 2); else ctx.rect(x0, by, x1 - x0, bh);
    ctx.fill();
    ctx.fillStyle = "#c8c8c8"; ctx.font = `500 ${Math.round(HL * 0.2)}px ${fam}`; ctx.textAlign = "center"; ctx.textBaseline = "top"; ctx.direction = "ltr";
    const step = lg.stops.length > 7 ? 2 : 1;
    lg.stops.forEach((x, i) => { if (i % step === 0 || i === lg.stops.length - 1) ctx.fillText(String(+x.v.toFixed(x.v < 1 ? 1 : 0)), x0 + (x1 - x0) * x.p, by + bh + HL * 0.08); });
    ctx.textAlign = "left"; ctx.textBaseline = "middle";
    ctx.fillText(MX_UNIT[p.unit] || "", x1 + W * 0.012, by + bh / 2);
  }
  function mxSize(mr, maxSide, maxScale) {
    const legend = !LX.on;
    const r16 = (v) => Math.max(16, Math.ceil(v / 16) * 16);
    const s = Math.min(maxScale, maxSide / Math.max(mr.width, mr.height * 1.2));
    const W = r16(mr.width * s), H0 = Math.round(Math.max(70, W * 0.075) / 2) * 2, HL = legend ? Math.round(Math.max(56, W * 0.06) / 2) * 2 : 0;
    const mh = Math.round(mr.height * s), H = r16(H0 + mh + HL);
    const cv = document.createElement("canvas"); cv.width = W; cv.height = H;
    return { s, W, H0, HL, mh, H, cv };
  }
  async function mxFrame(size, i) {
    const mp = map.getContainer(), mr = mp.getBoundingClientRect(), sc = size.s, ctx = size.cv.getContext("2d");
    ctx.fillStyle = "#111"; ctx.fillRect(0, 0, size.W, size.H);
    if (!size.base) size.base = await mxBase(size, mr);
    ctx.save(); ctx.beginPath(); ctx.rect(0, size.H0, size.W, size.mh); ctx.clip();
    ctx.drawImage(size.base, 0, size.H0);
    for (const { url, bounds } of await mxPics(i)) {   // the model picture of this frame
      const im = await mxImg(url);
      if (!im) continue;
      const b = L.latLngBounds(bounds), p0 = map.latLngToContainerPoint(b.getSouthWest()), p1 = map.latLngToContainerPoint(b.getNorthEast());
      ctx.drawImage(im, p0.x * sc, size.H0 + p1.y * sc, (p1.x - p0.x) * sc, (p0.y - p1.y) * sc);
    }
    for (const { e, r, op } of mxPanes(mr)) {
      const src = e.tagName.toLowerCase() === "svg" ? await satvSvg(e).catch(() => null) : e;
      if (!src) continue;
      ctx.globalAlpha = Math.min(1, op);
      try { ctx.drawImage(src, (r.left - mr.left) * sc, size.H0 + (r.top - mr.top) * sc, r.width * sc, r.height * sc); } catch (e2) { /* skipped */ }
      ctx.globalAlpha = 1;
    }
    mxNames(ctx, mr, sc, size.H0);
    mxWatermark(ctx, 0, size.H0, size.W, size.mh, sc);
    ctx.restore();
    if (size.HL) mxLegend(ctx, size.W, size.H0 + size.mh, size.H - size.H0 - size.mh, sc);
    else { ctx.fillStyle = "#111"; ctx.fillRect(0, size.H0 + size.mh, size.W, size.H - size.H0 - size.mh); }
    window.SWRF_VIDEO.strip(ctx, size.W, size.H0, mxTitle(), mxWhen(i));
    return size.cv;
  }
  async function mxVecReady() {   // the arrows of the frame are drawn (or 15 s passed)
    const t0 = Date.now();
    while (VEC[S.prod] && vec.url && vec.done !== vec.url && Date.now() - t0 < 15e3) await new Promise((r) => setTimeout(r, 120));
  }
  function mxBox(title) {
    const box = document.createElement("div");
    box.className = "satv-box";
    box.innerHTML = `<div class="satv-card"><h4>${title}</h4><p class="vid-msg">جارٍ التجهيز…</p><div class="vid-out"></div><div class="vid-row"><button type="button" class="vid-act alt satv-close">إغلاق</button></div></div>`;
    document.body.appendChild(box);
    const o = { box, closed: false, msg: (t) => { box.querySelector(".vid-msg").textContent = t; }, out: box.querySelector(".vid-out") };
    box.querySelector(".satv-close").onclick = () => { o.closed = true; box.remove(); };
    box.addEventListener("click", (e) => { if (e.target === box) { o.closed = true; box.remove(); } });
    return o;
  }
  const mxStamp = (s) => s.replace(/[\\/:*?"<>|,]/g, " ").replace(/\s+/g, " ").trim();
  function mxOffer(o, blob, name, type, what) {
    const url = URL.createObjectURL(blob);
    const file = (() => { try { return new File([blob], name, { type }); } catch (e) { return null; } })();
    const canShare = file && navigator.canShare && navigator.canShare({ files: [file] });
    const view = type.startsWith("video") ? `<video controls playsinline muted loop autoplay src="${url}"></video>` : `<img src="${url}" alt="" style="width:100%;border-radius:10px;display:block;margin-top:8px">`;
    o.out.innerHTML = `${view}<div class="vid-row"><a class="vid-act" href="${url}" download="${name}">${what}</a>
      ${canShare ? '<button type="button" class="vid-act alt mx-share">مشاركة</button>' : ""}</div>`;
    if (canShare) o.out.querySelector(".mx-share").onclick = () => navigator.share({ files: [file], title: name.replace(/\.\w+$/, "") }).catch(() => {});
  }
  // the picture of the frame on screen
  async function mapShot() {
    if (MX.busy || !window.SWRF_VIDEO || !S.frames.length) return;
    MX.busy = true; stop();
    const o = mxBox("حفظ الخريطة صورة");
    try {
      await SWRF_VIDEO.logoReady;
      const mr = map.getContainer().getBoundingClientRect();
      const size = mxSize(mr, 2400, Math.max(2, Math.min(3, window.devicePixelRatio || 2)));
      let cv;
      if (LX.on && (S.prod === "sat" || S.prod === "radar")) {
        const f = S.frames[S.idx];
        size.H = size.H - size.HL; size.HL = 0; size.cv.height = size.H;
        cv = await satvFrame(size, `${mxWhen(S.idx)}`, f && f.t, S.prod);
      } else cv = await mxFrame(size, S.idx);
      const blob = await new Promise((r) => cv.toBlob(r, "image/jpeg", 0.93));
      if (o.closed) return;
      if (!blob) throw new Error("no picture");
      const name = mxStamp(`${(LX.on ? MX_EN[S.prod] : (MX_EN[S.prod] || "map"))} ${mxWhen(S.idx).replace(" Makkah time", "")}`) + ".jpg";
      mxOffer(o, blob, name, "image/jpeg", "حفظ الصورة");
      o.msg("جاهزة: عليها اسمك وشعارك واليوم والتاريخ، وعلامة مائية خفيفة.");
    } catch (e) { console.error("[mapshot]", e); if (!o.closed) o.msg("تعذّر حفظ الصورة، حاول مرة أخرى."); }
    finally { MX.busy = false; }
  }
  // a video of the model map between two chosen frames (each hour half a second, each day one second)
  async function mapVideo() {
    if (MX.busy || !window.SWRF_VIDEO || LX.on || S.frames.length < 2) return;
    MX.busy = true; stop();
    const o = mxBox("فيديو الخريطة");
    const idx0 = S.idx, all = S.frames.slice(), N = all.length;
    const lab = (i) => (S.prod === "svr" ? (() => { const x = SVR().j.days[all[i].svr]; return fmtDay.format(new Date(x.d + "T09:00:00Z")); })() : frameLabel(all[i]));
    const pick = await new Promise((done) => {
      const opts = all.map((f, i) => `<option value="${i}">${lab(i)}</option>`).join("");
      o.out.innerHTML = `<div class="vid-lab">من</div><select class="mx-a">${opts}</select>
        <div class="vid-lab">إلى</div><select class="mx-b">${opts}</select>
        <p class="muted vid-span mx-n"></p><div class="vid-row"><button type="button" class="vid-act mx-go">اصنع الفيديو</button></div>`;
      const a = o.out.querySelector(".mx-a"), b = o.out.querySelector(".mx-b"), n = o.out.querySelector(".mx-n");
      a.value = String(Math.min(idx0, N - 2)); b.value = String(Math.min(N - 1, +a.value + (S.prod === "svr" ? 7 : 24)));
      const upd = () => { const k = Math.abs(+b.value - +a.value) + 1; n.textContent = `${num(k)} صورة، نحو ${num(Math.round(k * (S.prod === "svr" ? 1 : 0.5) + 1))} ثانية`; };
      a.onchange = b.onchange = upd; upd();
      o.msg("اختر البداية والنهاية.");
      o.box.querySelector(".satv-close").addEventListener("click", () => done(null));
      o.out.querySelector(".mx-go").onclick = () => { const x = +a.value, y = +b.value; o.out.innerHTML = ""; done([Math.min(x, y), Math.max(x, y)]); };
    });
    if (!pick || o.closed) { MX.busy = false; return; }
    const [i0, i1] = pick, n = i1 - i0 + 1;
    const size = mxSize(map.getContainer().getBoundingClientRect(), 1280, 3);
    size.per = S.prod === "svr" ? 10 : 5;
    let blob = null;
    try {
      await SWRF_VIDEO.logoReady;
      blob = await SWRF_VIDEO.encode(size, n, async (k) => {
        if (o.closed) throw new Error("closed");
        o.msg(`جارٍ تجهيز الصورة ${num(k + 1)} من ${num(n)}…`);
        S.idx = i0 + k; showFrame(); await mxVecReady();
        return mxFrame(size, i0 + k);
      }, o.msg);
    } catch (e) { if (!o.closed) console.error("[mapvideo]", e); }
    S.idx = Math.min(idx0, S.frames.length - 1); showFrame();
    MX.busy = false;
    if (o.closed) return;
    if (!blob) { o.msg("تعذّر صنع الفيديو، حاول مرة أخرى."); return; }
    const name = mxStamp(`${MX_EN[S.prod] || "map"} ${mxWhen(i0).replace(" Makkah time", "")} - ${mxWhen(i1).replace(" Makkah time", "")}`) + ".mp4";
    mxOffer(o, blob, name, "video/mp4", "تنزيل الفيديو");
    const mb = blob.size / 1048576;
    o.msg(`جاهز: ${num(n)} صورة، الحجم ${num(mb, mb < 10 ? 1 : 0)} ميغابايت. اسمك وشعارك والتاريخ في أعلى الفيديو.`);
  }
  (function () {
    // the video button beside ‹ ▶ › (model maps; the satellite and radar keep their own), the picture button under «موقعي»
    const v = document.createElement("button");
    v.className = "icon-btn"; v.id = "mapVidBtn"; v.title = "صنع فيديو"; v.setAttribute("aria-label", "صنع فيديو");
    v.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="6" width="13" height="12" rx="2"/><path d="M15 10l6-3v10l-6-3z"/></svg>';
    v.style.cssText = "display:inline-flex;align-items:center;justify-content:center";
    $("btnNext").after(v);
    v.onclick = () => mapVideo();
    // the picture button sits under the map options button, top right (Fahad 5 Dec 2026: «اجعلها تحتها»)
    const sb = document.createElement("button");
    sb.type = "button"; sb.className = "map-menu-btn"; sb.id = "mapShotBtn"; sb.title = "حفظ الخريطة صورة"; sb.setAttribute("aria-label", "حفظ الخريطة صورة");
    sb.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v11M7 10l5 5 5-5"/><path d="M4 17v2a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-2"/></svg>';
    $("mapMenu").after(sb);
    sb.onclick = () => mapShot();
    const css = document.createElement("style");
    css.textContent = `#mapVidBtn[hidden]{display:none!important}
.satv-card select{width:100%;height:38px;border-radius:10px;border:1px solid var(--line,#333);background:var(--surface-2,#1d1d1d);color:var(--ink,#fff);font:inherit;font-size:.86rem;padding:0 8px}`;
    document.head.appendChild(css);
    const sync = () => { v.hidden = LX.on || S.frames.length < 2; };
    setInterval(sync, 700); sync();
  })();

  // ------------------------------------------------------------------ live rain radar
  // Saudi weather radars (National Center for Meteorology) through the free RainViewer service:
  // the last two hours every 10 minutes, tiles up to zoom 7 (enlarged beyond). Free for personal use,
  // with the source named. In lightning mode the radar follows the lightning time; over the model
  // maps it shows the latest picture. A pill turns it on and off (remembered in this browser).
  const RV_API = "https://api.rainviewer.com/public/weather-maps.json";
  const RV_ARCH = (window.SWRF_DATA || "").replace("/model-data/", "/radar-archive/");
  var RV = { on: false, host: "", frames: [], layers: new Map(), cur: null, timer: null, got: 0 };
  map.createPane("radar"); map.getPane("radar").style.zIndex = 620; map.getPane("radar").style.pointerEvents = "none";
  async function rvLoad() {
    try {
      const r = await fetch(RV_API, { cache: "no-store" });
      if (!r.ok) throw new Error(r.status);
      const j = await r.json();
      RV.host = j.host || "https://tilecache.rainviewer.com";
      RV.live = ((j.radar && j.radar.past) || []).map((f) => ({ t: f.time * 1000, path: f.path, key: f.path }));
      RV.got = Date.now();
    } catch (e) { /* offline or service down: keep what we have */ }
    // our own archive keeps 12 hours (the free service only 2): older pictures come from it (Fahad 18 Nov 2026)
    try {
      const r = await fetch(`${RV_ARCH}index.json?t=${Math.floor(Date.now() / 300e3)}`);
      if (r.ok) RV.arch = await r.json();
    } catch (e) { /* no archive yet */ }
    // join both lists by time (the newest picture always last, whichever source has it); the free
    // service's pictures disappear after about 2 hours, so older times are drawn from our archive
    const now = Date.now(), by = new Map();
    for (const f of (RV.arch && RV.arch.frames) || []) by.set(f.t * 1000, { t: f.t * 1000, arch: true, key: "a" + f.t });
    for (const f of RV.live || []) if (now - f.t < 100 * 60e3 || !by.has(f.t)) by.set(f.t, f);
    RV.frames = [...by.values()].filter((f) => now - f.t < 24.2 * 3600e3).sort((a, b) => a.t - b.t);
    if (LX.on && S.prod === "radar") liFrames(); else rvSync();
  }
  // The free service sends one colour scheme ("Universal Blue"); each pixel is turned back into its
  // reflectivity (dBZ) and repainted in the classic radar colours used by the Saudi met service.
  const RV_UB = [[15, 0x88ddee], [16, 0x6cd1eb], [17, 0x51c5e8], [18, 0x36bae5], [19, 0x1baee2], [20, 0x00a3e0], [21, 0x009ad5], [22, 0x0091ca],
    [23, 0x0088bf], [24, 0x007fb4], [25, 0x0077aa], [26, 0x0070a3], [27, 0x00699c], [28, 0x006295], [29, 0x005b8e], [30, 0x005588],
    [31, 0x005180], [32, 0x004e78], [33, 0x004a70], [34, 0x004768], [35, 0xffee00], [36, 0xffe000], [37, 0xffd200], [38, 0xffc500],
    [39, 0xffb700], [40, 0xffaa00], [41, 0xff9f00], [42, 0xff9500], [43, 0xff8b00], [44, 0xff8100], [45, 0xff4400], [46, 0xf23600],
    [47, 0xe62800], [48, 0xd91b00], [49, 0xcd0d00], [50, 0xc10000], [51, 0xa80000], [52, 0x8f0000], [53, 0x760000], [54, 0x5d0000],
    [55, 0xffaaff], [56, 0xff9fff], [57, 0xff95ff], [58, 0xff8bff], [59, 0xff81ff], [60, 0xff77ff], [61, 0xff6cff], [62, 0xff62ff],
    [63, 0xff58ff], [64, 0xff4eff], [65, 0xffffff]];
  // the rain maps' colour family on the radar (30 Dec 2026): greens for weak echoes, blue, then sand, coral and wine for
  // the heavy cores. Most Saudi echoes are weak (10-30 dBZ), so the greens deepen early and stay visible on the light
  // map; the step from blue to sand is short, so the cores stand out and no muddy mix appears between them.
  const RV_PAL = [[5, "#86d0c1"], [12, "#72c8b8"], [18, "#4fb8ac"], [25, "#2f9c9b"], [31, "#1f7a91"], [37, "#185f7d"],
    [38.5, "#eca67c"], [42, "#f39070"], [45, "#fa765a"], [49, "#d8433f"], [54, "#9c2748"], [60, "#5d1a3f"], [66, "#4a1433"]];
  const RV_RGB = RV_PAL.map(([d, c]) => [d, parseInt(c.slice(1, 3), 16), parseInt(c.slice(3, 5), 16), parseInt(c.slice(5, 7), 16)]);
  function rvColor(d) {
    if (d <= RV_RGB[0][0]) return RV_RGB[0];
    for (let k = 1; k < RV_RGB.length; k++) {
      const b = RV_RGB[k];
      if (d <= b[0]) { const a = RV_RGB[k - 1], t = (d - a[0]) / (b[0] - a[0]); return [d, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t]; }
    }
    return RV_RGB[RV_RGB.length - 1];
  }
  const rvMemo = new Map();
  function rvDbz(r, g, b, a) {
    // the weak echoes (below 15 dBZ) are a see-through beige whose opacity grows with dBZ
    if (r > 0x60 && Math.abs(r - g) < 0x18 && b < g && b > 0x50) return a < 0x64 ? -10 + (a - 0x14) / 5.3 : 5 + (a - 0x64) / 10;
    const k = (r << 16) | (g << 8) | b;
    let d = rvMemo.get(k);
    if (d === undefined) {
      let best = 1e9;
      for (const [z, c] of RV_UB) {
        const dr = r - (c >> 16), dg = g - ((c >> 8) & 255), db = b - (c & 255), e = dr * dr + dg * dg + db * db;
        if (e < best) { best = e; d = z; }
      }
      if (rvMemo.size < 50000) rvMemo.set(k, d);
    }
    return d;
  }
  // Each picture is read once at its own resolution (zoom 7 at most) as dBZ plus a weight (the see-through
  // edges), then every map tile is drawn at the map's zoom by bilinear blending of dBZ, so the echoes stay
  // smooth when zoomed in instead of showing the 1 km squares.
  const RV_SRC = new Map();
  const RV_AC = new Map();   // decoded archive pictures, the last few only (each is a few MB)
  function rvArch(t) {
    const key = "a" + t;
    if (RV_AC.has(key)) { const p = RV_AC.get(key); RV_AC.delete(key); RV_AC.set(key, p); return p; }
    const pr = new Promise((res) => {
      const img = new Image();
      img.crossOrigin = "anonymous";
      img.onload = () => {
        try {
          const cv = document.createElement("canvas"); cv.width = img.width; cv.height = img.height;
          const cx = cv.getContext("2d", { willReadFrequently: true });
          cx.drawImage(img, 0, 0);
          const p = cx.getImageData(0, 0, img.width, img.height).data, v = new Uint8Array(img.width * img.height);
          for (let k = 0; k < v.length; k++) v[k] = p[4 * k];
          res({ v, w: img.width, h: img.height });
        } catch (e) { res(null); }
      };
      img.onerror = () => res(null);
      img.src = `${RV_ARCH}f/${t}.png`;
    });
    RV_AC.set(key, pr);
    while (RV_AC.size > 6) RV_AC.delete(RV_AC.keys().next().value);
    return pr;
  }
  function rvSource(path, z, x, y) {
    const key = `${path}/${z}/${x}/${y}`;
    if (RV_SRC.has(key)) return RV_SRC.get(key);
    const pr = new Promise((res) => {
      const img = new Image();
      img.crossOrigin = "anonymous";
      img.onload = () => {
        try {
          const cv = document.createElement("canvas"); cv.width = cv.height = 256;
          const cx = cv.getContext("2d", { willReadFrequently: true });
          cx.drawImage(img, 0, 0, 256, 256);
          const p = cx.getImageData(0, 0, 256, 256).data, D = new Float32Array(65536), W = new Float32Array(65536);
          for (let k = 0; k < 65536; k++) {
            const a = p[4 * k + 3];
            if (a < 6) continue;
            const d = rvDbz(p[4 * k], p[4 * k + 1], p[4 * k + 2], a);
            if (d < 0) continue;
            const opaque = !(p[4 * k] > 0x60 && Math.abs(p[4 * k] - p[4 * k + 1]) < 0x18 && p[4 * k + 2] < p[4 * k + 1] && p[4 * k + 2] > 0x50);
            const w = opaque ? a / 255 : 1;
            D[k] = d * w; W[k] = w;
          }
          res({ D, W });
        } catch (e) { RV.cors = false; res(null); }
      };
      img.onerror = () => res(null);
      img.src = `${RV.host}${path}/256/${z}/${x}/${y}/2/1_0.png`;
    });
    RV_SRC.set(key, pr);
    if (RV_SRC.size > 400) RV_SRC.delete(RV_SRC.keys().next().value);
    return pr;
  }
  // One canvas over the whole map view (no tiles, so no seams): every screen pixel takes its dBZ by bilinear
  // blending of the four nearest radar pixels, then its colour.
  const RadarCanvas = L.Layer.extend({
    onAdd(m) {
      this._c = L.DomUtil.create("canvas", "leaflet-zoom-hide");
      m.getPane("radar").appendChild(this._c);
      m.on("moveend zoomend resize", this.redraw, this);
      this.redraw();
    },
    onRemove(m) { m.off("moveend zoomend resize", this.redraw, this); L.DomUtil.remove(this._c); },
    setFrame(f) { this.f = f; this.path = f.key; this.redraw(); },
    getAttribution() { return '<a href="https://www.rainviewer.com/" target="_blank" rel="noopener">RainViewer</a>'; },
    async redraw() {
      const m = this._map; if (!m || !this.f) return;
      const tok = this._tok = (this._tok || 0) + 1, fr = this.f, path = fr.path, A = fr.arch && RV.arch;
      const size = m.getSize(), zoom = m.getZoom(), z = A ? 7 : Math.max(0, Math.min(7, Math.ceil(zoom))), sc = 2 ** (z - zoom), n = 2 ** z;
      const tl = m.containerPointToLayerPoint([0, 0]), org = tl.add(m.getPixelOrigin());
      const gx0 = org.x * sc, gy0 = org.y * sc;
      const tx0 = Math.floor((gx0 - 1) / 256), tx1 = Math.floor((gx0 + size.x * sc + 1) / 256);
      const ty0 = Math.max(0, Math.floor((gy0 - 1) / 256)), ty1 = Math.min(n - 1, Math.floor((gy0 + size.y * sc + 1) / 256));
      const T = new Map(), jobs = [];
      let AV = null;
      if (A) jobs.push(rvArch(fr.t / 1000).then((x) => { AV = x; }));
      else for (let tx = tx0; tx <= tx1; tx++) for (let ty = ty0; ty <= ty1; ty++) {
        const wx = ((tx % n) + n) % n;
        jobs.push(rvSource(path, z, wx, ty).then((src) => { if (src) T.set(tx * 4096 + ty, src); }));
      }
      await Promise.all(jobs);
      if (tok !== this._tok || !this._map) return;
      const W = size.x, H = size.y, c = this._c;
      c.width = W; c.height = H; c.style.width = W + "px"; c.style.height = H + "px";
      L.DomUtil.setPosition(c, tl);
      const cx = c.getContext("2d"), im = cx.createImageData(W, H), q = im.data;
      let lastK = -1e9, src = null;
      const ax0 = A ? A.x0 : 0, ay0 = A ? A.y0 : 0, aw = A ? A.w : 0, ah = A ? A.h : 0;
      const at = A ? (X, Y, out) => {   // archive picture: one grey image, v = (dBZ + 10) * 3
        const x = X - ax0, y = Y - ay0;
        const v = AV && x >= 0 && y >= 0 && x < aw && y < ah ? AV.v[y * aw + x] : 0;
        if (!v) { out[0] = 0; out[1] = 0; return; }
        out[0] = v / 3 - 10; out[1] = 1;
      } : (X, Y, out) => {   // dBZ*weight and weight of one radar pixel (global pixel numbers at zoom z)
        const tx = Math.floor(X / 256), ty = Math.floor(Y / 256), k = tx * 4096 + ty;
        if (k !== lastK) { lastK = k; src = T.get(k) || null; }
        if (!src) { out[0] = 0; out[1] = 0; return; }
        const o = (Y - ty * 256) * 256 + (X - tx * 256);
        out[0] = src.D[o]; out[1] = src.W[o];
      };
      const a = [0, 0], b = [0, 0], e = [0, 0], f = [0, 0];
      for (let j = 0; j < H; j++) {
        const gy = gy0 + (j + 0.5) * sc - 0.5, Y0 = Math.floor(gy), ty = gy - Y0;
        if (Y0 < 0 || Y0 + 1 >= n * 256) continue;
        for (let i = 0; i < W; i++) {
          const gx = gx0 + (i + 0.5) * sc - 0.5, X0 = Math.floor(gx), tx = gx - X0;
          at(X0, Y0, a); at(X0 + 1, Y0, b); at(X0, Y0 + 1, e); at(X0 + 1, Y0 + 1, f);
          const k0 = (1 - tx) * (1 - ty), k1 = tx * (1 - ty), k2 = (1 - tx) * ty, k3 = tx * ty;
          const w = a[1] * k0 + b[1] * k1 + e[1] * k2 + f[1] * k3;
          if (w < 0.04) continue;
          const d = (a[0] * k0 + b[0] * k1 + e[0] * k2 + f[0] * k3) / w;
          if (d < 5) continue;
          const col = rvColor(d), o = 4 * (j * W + i);
          // weak (green) echoes see-through so the ground shows, rain from blue upward nearly solid
          const al = d < 10 ? 105 + (d - 5) * 9 : d < 12 ? 150 + (d - 10) * 25 : 205;
          q[o] = col[1]; q[o + 1] = col[2]; q[o + 2] = col[3]; q[o + 3] = al * Math.min(1, w * 1.6);
        }
      }
      cx.putImageData(im, 0, 0); this._drawnT = fr.t;
    },
  });
  function rvLegend() {
    const lo = RV_PAL[0][0], hi = RV_PAL[RV_PAL.length - 1][0], at = (d) => ((d - lo) / (hi - lo) * 100).toFixed(1);
    const grad = `linear-gradient(to right, ${RV_PAL.map(([d, c]) => `${c} ${at(d)}%`).join(", ")})`;
    setMini(grad);
    $("legend").innerHTML = `<div class="legend-title"><span>رادارات المركز الوطني للأرصاد، صورة كل ١٠ دقائق</span><span>ديسيبل</span></div>
      <div class="legend-bar" style="background:${grad}"></div>
      <div class="legend-ticks">${[10, 20, 30, 40, 50, 60].map((d) => `<span style="left:${at(d)}%">${num(d)}</span>`).join("")}</div>
      <div class="legend-title" style="margin-top:2px;direction:ltr"><span>رذاذ</span><span>خفيف</span><span>متوسط</span><span>غزير</span><span>برد</span></div>`;
  }
  function rvLayer() {
    if (!RV.canvas) RV.canvas = new RadarCanvas({ pane: "radar" });
    if (!map.hasLayer(RV.canvas)) RV.canvas.addTo(map);
    return RV.canvas;
  }
  function rvPick() {
    if (!RV.frames.length) return null;
    if (LX.on && S.frames[S.idx]) {   // the radar picture closest before the lightning time
      const t = S.frames[S.idx].t; let best = RV.frames[0];
      for (const f of RV.frames) if (f.t <= t + (S.prod === "radar" ? 0 : 5 * 60e3)) best = f;
      return best;
    }
    return RV.frames[RV.frames.length - 1];
  }
  function rvSync() {
    if (!RV) return;
    const btn = $("rvBtn"), forced = S.prod === "radar";
    if (btn) btn.hidden = forced;   // in the radar entry the radar is always on
    if (!RV.on && !forced) {
      if (RV.canvas) map.removeLayer(RV.canvas);
      RV.cur = null;
      if (btn) { btn.classList.remove("active"); btn.setAttribute("aria-pressed", "false"); btn.textContent = "الرادار"; }
      return;
    }
    if (btn) { btn.classList.add("active"); btn.setAttribute("aria-pressed", "true"); }
    const f = rvPick();
    if (!f) { if (btn) btn.textContent = "الرادار…"; return; }
    if (btn) btn.textContent = `الرادار ${fmtClock.format(f.t)}`;
    const l = rvLayer();
    if (RV.cur === f.key && l.path === f.key) return;
    RV.cur = f.key;
    l.setFrame(f);   // the previous picture stays until the new one is drawn
    // fetch the neighbours so sliding through time does not wait
    const i = RV.frames.indexOf(f), zoom = map.getZoom(), z = Math.max(0, Math.min(7, Math.ceil(zoom))), sc = 2 ** (z - zoom), n = 2 ** z;
    const pb = map.getPixelBounds(), x0 = Math.floor(pb.min.x * sc / 256), x1 = Math.floor(pb.max.x * sc / 256);
    const y0 = Math.max(0, Math.floor(pb.min.y * sc / 256)), y1 = Math.min(n - 1, Math.floor(pb.max.y * sc / 256));
    for (const k of [i - 1, i + 1]) if (RV.frames[k] && RV.frames[k].arch) rvArch(RV.frames[k].t / 1000);
    for (const k of [i - 1, i + 1, i + 2]) if (RV.frames[k] && !RV.frames[k].arch) for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) rvSource(RV.frames[k].path, z, ((x % n) + n) % n, y);
  }
  function rvToggle() {
    RV.on = !RV.on; store.set("rv", RV.on ? "1" : "0");
    if (RV.on && (!RV.frames.length || Date.now() - RV.got > 5 * 60e3)) rvLoad(); else rvSync();
  }
  rvLoad();
  // refresh every 2.5 minutes while the radar is on screen (also in the radar entry itself), and at once
  // when the phone comes back to the page, so a page left open never stays on an old picture
  const rvWanted = () => RV.on || S.prod === "radar" || LX.on;
  RV.timer = setInterval(() => { if (rvWanted() && !document.hidden) rvLoad(); }, 2.5 * 60e3);
  document.addEventListener("visibilitychange", () => { if (!document.hidden && rvWanted() && Date.now() - RV.got > 60e3) rvLoad(); });
  window.addEventListener("pageshow", (e) => { if (e.persisted && rvWanted()) rvLoad(); });

  // ------------------------------------------------------------------ time controls
  function stop() { if (S.playing) { clearInterval(S.playing); S.playing = null; $("btnPlay").textContent = "▶"; } }
  $("btnPlay").onclick = () => {
    if (S.playing) return stop();
    $("btnPlay").textContent = "❚❚";
    S.playing = setInterval(() => { S.idx = (S.idx + 1) % Math.max(1, S.frames.length); showFrame(); }, 750);
  };
  $("btnPrev").onclick = () => { stop(); S.idx = Math.max(0, S.idx - 1); showFrame(); };
  $("btnNext").onclick = () => { stop(); S.idx = Math.min(S.frames.length - 1, S.idx + 1); showFrame(); };
  $("timeRange").oninput = (e) => { stop(); S.idx = +e.target.value; showFrame(); };
  $("prodSelect").onchange = (e) => setProduct(e.target.value);

  // ------------------------------------------------------------------ cities
  // the places shown on the map and in the cities tab (older runs carry a longer list)
  const CITY_KEEP = new Set(["makkah", "jumum", "taif", "jeddah", "rabigh", "khulais", "kamil", "lith", "qunfudhah", "madinah"]);
  function series(c, key) { return (c.series && c.series[key]) || []; }

  function reflColor(v) { return v >= 10 ? colorAt("refl", v) : null; }

  function cityChart(c) {
    const W = 340, H = 128, padL = 6, padR = 26, top = 8, bot = 30;
    const t2 = series(c, "t2").filter((x) => x[1] != null);
    const rain = series(c, "rain").filter((x) => x[1] != null);
    const refl = series(c, "refl").filter((x) => x[1] != null);
    const all = t2.map((x) => x[0]);
    if (!all.length) return "";
    const maxH = Math.max(...all, 1);
    const X = (h) => padL + (W - padL - padR) * (h / maxH);
    const tv = t2.map((x) => x[1]);
    let tmin = Math.floor(Math.min(...tv) - 1), tmax = Math.ceil(Math.max(...tv) + 1);
    const plotH = H - top - bot - 10;
    const Y = (t) => top + plotH * (1 - (t - tmin) / Math.max(1, tmax - tmin));
    const rmax = Math.max(5, ...rain.map((x) => x[1]));
    const RY = (r) => top + plotH - plotH * 0.85 * (r / rmax);
    let s = `<svg class="chart" viewBox="0 0 ${W} ${H}" direction="ltr">`;
    // local midnights
    const init = Date.parse(S.man.init);
    for (let h = 0; h <= maxH; h++) {
      const t = new Date(init + h * 3600e3);
      const hr = +new Intl.DateTimeFormat("en-GB", { timeZone: TZ, hour: "numeric", hour12: false }).format(t);
      if (hr === 0 || hr === 24) {
        s += `<line x1="${X(h)}" x2="${X(h)}" y1="${top}" y2="${H - bot + 12}" stroke="currentColor" stroke-opacity=".15"/>`;
      }
      if (hr === 12) s += `<text x="${X(h)}" y="${H - 4}" text-anchor="middle">${fmtDayShort.format(t)}</text>`;
    }
    const bw = Math.max(1.5, (W - padL - padR) / maxH - 0.8);
    for (const [h, r] of rain) if (r >= 0.1) s += `<rect x="${X(h) - bw}" y="${RY(r)}" width="${bw}" height="${top + plotH - RY(r)}" fill="#2a7fdc" opacity=".8"/>`;
    const sy = H - bot + 2;
    for (const [h, v] of refl) { const col = reflColor(v); if (col) s += `<rect x="${X(h) - bw}" y="${sy}" width="${bw + 0.6}" height="7" fill="${col}"/>`; }
    s += `<rect x="${padL}" y="${sy}" width="${W - padL - padR}" height="7" fill="none" stroke="currentColor" stroke-opacity=".12"/>`;
    s += `<polyline fill="none" stroke="#e2502a" stroke-width="2" points="${t2.map(([h, v]) => `${X(h).toFixed(1)},${Y(v).toFixed(1)}`).join(" ")}"/>`;
    s += `<text x="${W - 2}" y="${Y(tmax) + 9}" text-anchor="end">${num(tmax)}°</text><text x="${W - 2}" y="${Y(tmin)}" text-anchor="end">${num(tmin)}°</text>`;
    return s + "</svg>";
  }

  function citySummary(c) {
    const acc = series(c, "acc").filter((x) => x[1] != null);
    const refl = series(c, "refl").filter((x) => x[1] != null).map((x) => x[1]);
    const t2 = series(c, "t2").filter((x) => x[1] != null).map((x) => x[1]);
    const total = acc.length ? acc[acc.length - 1][1] - acc[0][1] : 0;
    const parts = [];
    if (t2.length) parts.push(`${num(Math.min(...t2))}° إلى ${num(Math.max(...t2))}°`);
    parts.push(total >= 0.1 ? `مطر ${num(total, 1)} ملم` : "بلا مطر يُذكر");
    if (refl.length && Math.max(...refl) >= 35) parts.push(`انعكاسية حتى ${num(Math.max(...refl))}`);
    return parts.join(" · ");
  }

  function drawCities() {
    const box = $("cityList");
    if (!S.meteo || !S.meteo.cities.length) { box.innerHTML = `<p class="muted">لا توجد بيانات مدن لهذا التشغيل بعد.</p>`; return; }
    const q = $("cityFilter").value.trim();
    const res = Object.fromEntries(Object.entries((S.man && S.man.domains) || {}).map(([k, d]) => [k, d.res]));
    box.innerHTML = S.meteo.cities.filter((c) => !q || c.name.includes(q)).map((c) => `
      <div class="city"><div class="city-head"><span class="city-name">${c.name}</span>
      <span class="city-sum">${res[c.domain] || ""}</span></div>
      <div class="city-sum">${citySummary(c)}</div>${cityChart(c)}</div>`).join("");
  }
  $("cityFilter").oninput = drawCities;

  function drawCityMarkers() {
    if (S.cityLayer) map.removeLayer(S.cityLayer);
    S.cityLayer = L.layerGroup().addTo(map);
    return;  // the base map already names the cities; the extra dots and Arabic labels were clutter
    // eslint-disable-next-line no-unreachable
    if (!S.meteo) return;
    for (const c of S.meteo.cities) {
      L.circleMarker([c.lat, c.lon], { bubblingMouseEvents: false, radius: 4, color: "#0b1d2c", weight: 1.5, fillColor: "#ffffff", fillOpacity: 1 })
        .bindTooltip(c.name, { permanent: true, direction: "right", offset: [6, 0], className: "city-label" })
        .bindPopup(() => `<strong>${c.name}</strong><div class="city-sum">${citySummary(c)}</div>${cityChart(c)}`, { maxWidth: 360, minWidth: 280 })
        .addTo(S.cityLayer);
    }
  }

  // ------------------------------------------------------------------ tap anywhere
  function lccForward(pr, lon, lat) {
    const r = Math.PI / 180, R = pr.R;
    const p1 = pr.truelat1 * r, p2 = pr.truelat2 * r, p0 = pr.ref_lat * r, l0 = pr.stand_lon * r;
    const t = (p) => Math.tan(Math.PI / 4 + p / 2);
    const n = Math.log(Math.cos(p1) / Math.cos(p2)) / Math.log(t(p2) / t(p1));
    const F = Math.cos(p1) * Math.pow(t(p1), n) / n;
    const rho = R * F / Math.pow(t(lat * r), n), rho0 = R * F / Math.pow(t(p0), n);
    const th = n * (lon * r - l0);
    return [rho * Math.sin(th), rho0 - rho * Math.cos(th)];
  }
  async function pointData(dom) {
    const d = S.man.domains[dom];
    if (!d || !d.points) return null;
    const key = base(d) + S.run + dom + d.points.hours.length;   // the branch too: never one model's points for the other
    if (!S.points[key]) {
      S.points[key] = fetch(`${base(d)}runs/${S.run}/${d.points.file}?n=${d.points.hours.length}`)
        .then((r) => (r.ok ? r.arrayBuffer() : null)).then((b) => (b ? new Uint8Array(b) : null)).catch(() => null);
    }
    return { info: d.points, bytes: await S.points[key] };
  }
  const DECODE = { rain1h: (c) => (c / 25) ** 2, refl: (c) => c / 3, t2: (c) => c / 4 - 10, wind: (c) => c / 2 };
  async function pointSeries(lat, lon) {
    // every domain that contains the point, coarse first; finer domains replace the hours they cover
    const dxOf = (k) => { const d = S.man.domains[k]; return d.dx || (d.points && d.points.dx) || 0; };
    const order = Object.keys(S.man.domains).sort((a, b) => dxOf(b) - dxOf(a) || a.localeCompare(b));
    const merged = {};
    let best = null;
    for (const dom of order) {
      const pd = await pointData(dom);
      if (!pd || !pd.bytes) continue;
      const P = pd.info, [x, y] = lccForward(S.man.domains[dom].proj || S.man.proj, lon, lat);
      const i = Math.round((x - P.x00) / P.dx), j = Math.round((y - P.y00) / P.dx);
      if (i < 1 || j < 1 || i > P.nx - 2 || j > P.ny - 2) continue;
      best = dom;
      const nh = P.hours.length;
      P.vars.forEach((v, k) => {
        const m = merged[v] || (merged[v] = new Map());
        P.hours.forEach((h, hi) => {
          // the first hour of a domain has no rain or gust yet
          if (hi === 0 && (v === "rain1h" || v === "wind")) { if (!m.has(h)) m.set(h, null); return; }
          m.set(h, DECODE[v](pd.bytes[((k * nh + hi) * P.ny + j) * P.nx + i]));
        });
      });
    }
    if (!best) return null;
    const series = {};
    for (const [v, m] of Object.entries(merged)) series[v] = [...m.entries()].sort((p, q) => p[0] - q[0]);
    series.rain = series.rain1h.map(([h, v]) => [h, v == null ? null : Math.round(v * 10) / 10]);
    let acc = 0;
    series.acc = series.rain.map(([h, v]) => [h, (acc += v || 0)]);
    return { dom: best, series, lat, lon };
  }
  function pointHTML(pt) {
    if (!pt) return `<div class="muted">خارج مجالات النموذج</div>`;
    const f = S.frames[S.idx];
    const h = f && f.h != null ? f.h : null;
    const at = (v) => { const r = (pt.series[v] || []).find((x) => x[0] === h); return r ? r[1] : null; };
    const res = (S.man.domains[pt.dom] || {}).res || "";
    const sv = S.prod === "svr" ? svrAt(pt.lat, pt.lon) : null;
    const now = S.prod === "svr" ? `<div class="pt-now"><span>${SVR_LABEL}: <b>${sv == null ? "—" : num(sv) + "٪"}</b></span></div>` : h == null ? "" : `<div class="pt-now">
        <span><b>${num(at("rain"), 1)}</b> ملم</span><span><b>${num(at("refl"))}</b> ديسيبل</span>
        <span><b>${num(at("t2"))}</b>°</span><span><b>${num(at("wind"))}</b> كم/س</span></div>`;
    return `<div class="pt-head"><strong>${num(pt.lat, 2)}° ش، ${num(pt.lon, 2)}° ق</strong><small>${res}</small></div>
      ${now}<div class="city-sum">${citySummary(pt)}</div>${cityChart(pt)}`;
  }
  map.on("click", async (e) => {
    if (!S.man || LX.on) return;
    const pop = L.popup({ maxWidth: 360, minWidth: 290 }).setLatLng(e.latlng).setContent(`<div class="muted">جارٍ التحميل…</div>`).openOn(map);
    const pt = await pointSeries(e.latlng.lat, e.latlng.lng);
    pop._pt = pt; S.pointPopup = pop;
    pop.setContent(pointHTML(pt));
  });

  // ------------------------------------------------------------------ runs
  const fmtRun = new Intl.DateTimeFormat(LOC, { timeZone: TZ, day: "numeric", month: "long", hour: "numeric" });
  function runShort(r) {
    return fmtRun.format(new Date(Date.UTC(+r.slice(0, 4), +r.slice(4, 6) - 1, +r.slice(6, 8), +r.slice(8, 10))));
  }
  function runName(r) {
    const t = new Date(Date.UTC(+r.slice(0, 4), +r.slice(4, 6) - 1, +r.slice(6, 8), +r.slice(8, 10)));
    return `تشغيل ${fmtStamp.format(t)}`;
  }

  // each model keeps to its own files (Fahad, 19 Nov 2026: never mix GFS and ECMWF): a load started for one model
  // or run is dropped if the model or run changed while it was still reading, and every grid carries its own
  // branch address, so a map can never take one grid from one model and another grid from the other
  let loadTok = 0;
  async function loadRun(run, first) {
    const tok = ++loadTok, D = DATA, RG = REGIONS, M = MODEL;
    const stale = () => tok !== loadTok || M !== MODEL || D !== DATA;
    S.run = run;
    let man = null, meteo = null;
    try { man = await getJSON(`${D}runs/${run}/manifest.json`); } catch (e) { man = null; }
    try { meteo = await getJSON(`${D}runs/${run}/meteo.json`); } catch (e) { meteo = null; }
    if (stale()) return;
    if (man) for (const d of Object.values(man.domains || {})) if (!d.base) d.base = D;
    S.man = man; S.meteo = meteo;
    // the 9 km grids (the Kingdom-wide run and the western 9 km parent) are not shown: only 3 km (Fahad, 13 Nov 2026)
    S.k1wait = false;
    if (M === "gfs") try {  // the 1 km nest (GFS runs only) (only its own grid; the 9 and 3 km grids there just feed it)
      const k1 = await getJSON(`${DATA_1K}runs/${run}/manifest.json`);
      S.k1wait = !(k1.domains && k1.domains.d03) && k1.status === "running";
      if (S.man && k1.domains && k1.domains.d03) {
        S.man.domains.d03 = { ...k1.domains.d03, base: DATA_1K, proj: k1.proj };
        S.man.products = { ...(k1.products || {}), ...(S.man.products || {}) };
      }
    } catch (e) { S.k1wait = S.runs && S.runs[0] && S.runs[0].run === run && S.runs[0].status === "running"; }
    if (stale()) return;
    const B9 = M === "gfs" ? DATA_SA : DATA0.replace("/model-data/", "/model-data-ec-sa/");
    let sa9 = null;
    try { const m9 = await getJSON(`${B9}runs/${run}/manifest.json`); if (m9.domains && m9.domains.sa) sa9 = { ...m9.domains.sa, base: B9, proj: m9.proj }; } catch (e) { sa9 = null; }
    if (stale()) return;
    const regs = await Promise.all(RG.map(async ([id, B]) => {
      try { return [B, await getJSON(`${B}runs/${run}/manifest.json`)]; } catch (e) { return null; }
    }));
    if (stale()) return;
    for (const x of regs) {
      if (!x) continue;
      const [B, m] = x;
      {
        for (const [k, d] of Object.entries(m.domains || {})) {
          if (!S.man) S.man = { ...m, domains: {} };
          S.man.domains[k] = { ...d, base: B, proj: m.proj };
        }
        if (S.man) S.man.products = { ...(m.products || {}), ...(S.man.products || {}) };
      }
    }
    if (S.man) {   // the Kingdom at 3 km: the western highlands and the regional grids drawn together
      const dxOf = (d) => d.dx || (d.points && d.points.dx) || 0;
      for (const [k, d] of Object.entries(S.man.domains)) if (dxOf(d) > 5000 || k === "d01" || k === "sa") delete S.man.domains[k];
      const mem = ["d02", ...REGIONS.map((r) => r[0])].filter((k) => S.man.domains[k] && dxOf(S.man.domains[k]) === 3000);
      delete S.man.domains.k3;
      if (mem.length >= 2) {
        const ds = mem.map((k) => S.man.domains[k]);
        const hours = [...new Set(ds.flatMap((d) => d.hours || []))].sort((a, b) => a - b);
        const days = {};
        ds.forEach((d) => (d.days || []).forEach((x) => { days[x.date] = Math.max(days[x.date] || 0, x.hours); }));
        const b = ds.map((d) => d.bounds).filter(Boolean);
        const k3 = { name: "المملكة", res: "٣ كم", members: mem, hours, days: Object.keys(days).sort().map((k) => ({ date: k, hours: days[k] })),
          products: [...new Set(ds.flatMap((d) => d.products || []))],
          bounds: [[Math.min(...b.map((x) => x[0][0])), Math.min(...b.map((x) => x[0][1]))], [Math.max(...b.map((x) => x[1][0])), Math.max(...b.map((x) => x[1][1]))]] };
        for (const p of SINGLE) { const r = ds.find((d) => d[p]); if (r) k3[p] = r[p]; }
        if (sa9) k3.bg = sa9;
        S.man.domains.k3 = k3;
      }
    }
    if (S.meteo && S.meteo.cities) S.meteo.cities = S.meteo.cities.filter((c) => CITY_KEEP.has(c.id));
    if (S.man) for (const k of Object.keys(NEWPAL)) {   // old banded humidity/instability runs: show the new scale
      const p = S.man.products[k];
      if (p && p.legend && p.legend.bands) { p.oldLegend = p.legend; p.legend = newLegend(k); }
    }
    if (S.man) for (const k of ["rain1h", "rain24"]) {
      const p = S.man.products[k], st = p && p.legend && p.legend.bands && p.legend.stops;
      if (!st || st.length !== RAINPAL.length || st.every((x, i) => x.c === RAINPAL[i][0])) continue;
      p.srcLegend = p.legend;
      p.legend = { ...p.legend, stops: st.map((x, i) => ({ ...x, c: RAINPAL[i][0], a: RAINPAL[i][1] })) };
    }
    if (S.man) for (const p of Object.values(S.man.products)) {
      if (Array.isArray(p.legend)) {  // runs made before the gradient colours
        const n = p.legend.length;
        p.legend = { vmin: p.legend[0].v ?? -99, stops: p.legend.map((x, i) => ({ p: i / Math.max(1, n - 1), v: x.v ?? -99, c: x.c, a: 235 })) };
      }
    }
    S.points = {};
    const has = S.man && Object.keys(S.man.domains).length;
    $("mapEmpty").hidden = !!has;
    if (!has) return;
    const st = S.man.status === "running" ? " · جارٍ" : S.man.status === "failed" ? " · ناقص" : "";
    $("runState").textContent = st;
    drawProducts(); drawLegend();
    if (first && !LX.on) { S.dom = domFor(S.prod); buildFrames(false); S.idx = 0; }
    setDomain(S.dom, first);
    drawCityMarkers();
    if (!$("p-cities").hidden) drawCities();
  }

  async function refreshRuns(first) {
    let idx;
    try { idx = await getJSON(DATA + "runs.json"); } catch (e) { idx = { runs: [] }; }
    // evening (12Z) runs only: the daytime run was removed (Fahad, 15 Nov 2026); the morning tab lists its own 00Z runs (Fahad, 17 Nov 2026)
    S.runs = (idx.runs || []).filter((r) => !String(r.run).endsWith("00"));
    const sel = $("runSelect");
    sel.hidden = !S.runs.length;  // the run time lives here, so it shows even with one run
    sel.innerHTML = S.runs.map((r) => `<option value="${r.run}">${runShort(r.run)}${r.status === "running" ? " · جارٍ" : ""}</option>`).join("");
    if (!S.runs.length) { $("mapEmpty").hidden = false; return; }
    if (first || !S.run) {
      const complete = S.runs.find((r) => r.status === "complete");
      const newest = S.runs[0];
      // prefer the newest run once it has at least a day of the 3 km domain
      // a running run is shown once it covers the day through 6 pm (hour 15); before that, the last complete one
      const pick = newest.status === "running" && complete && ((newest.hours || {}).d02 || 0) < 15 ? complete : newest;
      sel.value = pick.run;
      await loadRun(pick.run, true);
    } else {
      sel.value = S.run;
      const cur = S.runs.find((r) => r.run === S.run);
      if (cur && (cur.status === "running" || (S.man && S.man.status === "running"))) await loadRun(S.run, false);
    }
  }
  $("runSelect").onchange = (e) => { stop(); loadRun(e.target.value, true); };
  // the map options panel: one button, three choices; closes after a choice or a tap elsewhere
  function mapMenu(open) {
    $("mapMenu").hidden = !open; $("mapMenuBtn").setAttribute("aria-expanded", open ? "true" : "false");
  }
  $("mapMenuBtn").addEventListener("click", (e) => { e.stopPropagation(); mapMenu($("mapMenu").hidden); });
  $("mapMenu").addEventListener("click", (e) => e.stopPropagation());
  for (const id of ["runSelect", "prodSelect", "modelSelect"]) $(id).addEventListener("change", () => setTimeout(() => mapMenu(false), 150));
  document.addEventListener("click", () => { if (!$("mapMenu").hidden) mapMenu(false); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") mapMenu(false); });

  // GFS / ECMWF: the same model and grids, driven by either; switching reloads the newest run of the chosen one
  function drawModelTabs() {
    const sel = $("modelSelect"); sel.value = MODEL;
    $("modelTxt").textContent = sel.options[sel.selectedIndex] ? sel.options[sel.selectedIndex].textContent : "";
  }
  $("modelSelect").onchange = async (e) => {
    const b = { dataset: { m: e.target.value } };   // one pill for the three runs (Fahad 17 Nov 2026)
    if (b.dataset.m === MODEL) return;
    // keep the same valid time (or day) on the map, so the two drivers compare at a glance
    const f0 = S.frames[S.idx], t0 = f0 && f0.h != null && S.man ? Date.parse(S.man.init) + f0.h * 3600e3 : null;
    stop(); useModel(b.dataset.m); store.set("model", MODEL); drawModelTabs(); setLogLinks();
    S.run = null; S.man = null; S.meteo = null; S.points = {};
    clearOverlay();
    await refreshRuns(true);
    if (!S.runs.length) $("mapEmptyMsg").textContent = MODEL === "ec"
      ? "تشغيل النموذج الأوروبي يبدأ قرابة ١٠:٤٥ مساءً بتوقيت مكة، وتظهر خرائطه هنا ساعة بساعة حتى يكتمل قرابة ٥:٣٠ فجرًا."
      : "النظام قيد التجهيز، ويمكنك متابعة التقدم من تبويب الحالة.";
    if (S.man && S.frames.length && f0) {
      let k = -1;
      if (t0 != null) k = S.frames.findIndex((f) => f.h != null && Date.parse(S.man.init) + f.h * 3600e3 === t0);
      else if (f0.date) k = S.frames.findIndex((f) => f.date === f0.date);
      if (k >= 0) { S.idx = k; showFrame(); }
    }
    if (!$("p-status").hidden) refreshStatus();
  };
  drawModelTabs();

  // ------------------------------------------------------------------ status
  const PH = { install: ["جارٍ التثبيت", "run"], cycle: ["دورة قيد التشغيل", "run"], idle: ["جاهز", "ok"], error: ["متوقف بخطأ", "err"] };
  const STATE = { pending: ["بانتظار", "wait"], running: ["جارٍ", "run"], done: ["تم", "ok"], error: ["خطأ", "err"], skipped: ["تُخطّي", "wait"] };
  function ago(iso) {
    if (!iso) return "";
    const m = Math.round((Date.now() - Date.parse(iso)) / 60000);
    if (m < 1) return "الآن";
    if (m < 60) return `قبل ${num(m)} دقيقة`;
    return `قبل ${num(Math.floor(m / 60))} ساعة و${num(m % 60)} دقيقة`;
  }
  function dur(a, b) {
    if (!a) return "";
    const m = Math.round(((b ? Date.parse(b) : Date.now()) - Date.parse(a)) / 60000);
    return m < 60 ? `${num(m)} د` : `${num(Math.floor(m / 60))} س ${num(m % 60)} د`;
  }
  // the status tab always shows both evening runs (American then European), whichever model tab is selected on the map
  function statusBlock(s, title) {
    const [ph, cls] = PH[s.phase] || [s.phase, "wait"];
    const steps = (s.steps || []).map((x) => {
      const [lab, c] = STATE[x.state] || [x.state, "wait"];
      const note = x.note && !/-\d/.test(x.note) ? arDigits(x.note) : "";
      return `<li><span>${x.label}${note ? ` <small>${note}</small>` : ""}</span>
        <span><small>${x.state === "running" || x.state === "done" ? dur(x.started, x.ended) : ""}</small> <span class="pill ${c}">${lab}</span></span></li>`;
    }).join("");
    const what = (s.cycle || "").length !== 10 ? "التثبيت" : `الدورة: ${runName(s.cycle)}`;
    return `<h3>${title}</h3><div class="phase"><span class="pill ${cls}">${ph}</span></div>
      <div>${arDigits((s.message || "").replace(/\s*\d{10}\s*/, " "))}</div><div class="muted" style="font-size:.8rem">${what} · آخر تحديث ${ago(s.updated)}</div>
      <ul class="steps">${steps}</ul>`;
  }
  // status.json is written by the western grid alone: it says "complete" while the other regions are still running
  // (Fahad 4 Dec 2026: «التشغيل يكتمل في الحالة ... وتكتشف انه لم ينتهي في جميع المناطق»). A run is complete only
  // when every regional grid and the 9 km background have published the same cycle to hour 33.
  const GRID_AR = [["nw", "الشمال الغربي"], ["n", "الشمال"], ["c", "الوسط"], ["e", "الشرق"], ["se", "الجنوب الشرقي"], ["sa", "الخلفية ٩ كم"]];
  async function gridsDone(s, pre) {
    if (!s || s.phase !== "idle" || (s.cycle || "").length !== 10) return s;
    const rows = await Promise.all(GRID_AR.map(([id]) =>
      getJSON(DATA0.replace("/model-data/", `/model-data-${pre}${id}/`) + "runs.json").catch(() => null)));
    const left = [];
    GRID_AR.forEach(([id, lab], i) => {
      const r = ((rows[i] || {}).runs || []).find((x) => x.run === s.cycle);
      if (r && r.status === "complete") return;
      const h = r ? Object.values(r.hours || {})[0] || 0 : 0;
      left.push({ label: lab, state: r ? "running" : "pending", note: r ? `الساعة ${h} من 33` : "", started: r ? s.updated : null });
    });
    if (!rows.some(Boolean) || !left.length) return s;
    return Object.assign({}, s, { phase: "cycle", message: `اكتملت المرتفعات الغربية، ولم يكتمل بعد: ${left.map((x) => x.label).join("، ")}`,
      steps: (s.steps || []).concat(left.map((x) => Object.assign(x, { started: null }))) });
  }
  async function refreshStatus() {
    const GFS_DATA = DATA0, EC_DATA = DATA0.replace("/model-data/", "/model-data-ec/");
    let [g, e] = await Promise.all([GFS_DATA, EC_DATA].map((d) => getJSON(d + "status.json").catch(() => null)));
    [g, e] = await Promise.all([gridsDone(g, ""), gridsDone(e, "ec-")]);
    const s = MODEL === "ec" ? e : g;
    if (!g && !e) { $("statusCard").innerHTML = `<p class="muted">لم تصل حالة الخادم بعد.</p>`; return; }
    const running = [g, e].some((x) => x && (x.phase === "cycle" || x.phase === "install"));
    const err = [g, e].some((x) => x && x.phase === "error");
    const cls = running ? "run" : err ? "err" : "ok";
    $("statusDot").className = "dot " + cls; $("menuDot").className = "dot " + cls;
    $("statusCard").innerHTML = [[g, "تشغيل النموذج الأمريكي"], [e, "تشغيل النموذج الأوروبي"]]
      .map(([x, t]) => x ? statusBlock(x, t) : `<h3>${t}</h3><p class="muted">لم تصل حالته بعد.</p>`)
      .join(`<div style="height:14px"></div>`);
    if (!s) return;
    const [ph] = PH[s.phase] || [s.phase];
    // each cycle runs in two parts, each logged on its own: one row per cycle with both parts' minutes; evening (12Z) cycles only
    const hist = [];
    for (const h of s.history || []) {
      if (!/12$/.test(h.cycle || "")) continue;
      const o = hist.find((x) => x.cycle === h.cycle);
      if (o) { o.minutes += h.minutes || 0; o.ok = o.ok && h.ok; } else hist.push({ cycle: h.cycle, ok: h.ok, minutes: h.minutes || 0 });
    }
    const mins = (m) => (m < 60 ? `${num(m)} د` : `${num(Math.floor(m / 60))} س ${num(m % 60)} د`);
    $("historyList").innerHTML = hist.length ? hist.map((h) => `<div class="hist">
      <span>${runName(h.cycle)}</span><span class="pill ${h.ok ? "ok" : "err"}">${h.ok ? "اكتملت" : "ناقصة"}</span>
      <span class="muted">${mins(h.minutes)}</span></div>`).join("")
      : `<p class="muted">لا دورات مكتملة بعد.</p>`;
    if (!S.runs.length) $("mapEmptyMsg").textContent = `${ph}${s.message ? ": " + s.message : ""}. التفاصيل في تبويب الحالة.`;
  }


  // ------------------------------------------------------------------ MJO and warm/cold events
  const CL = window.SWRF_CLIMATE || DATA0.replace("/model-data/", "/climate-data/");
  const M = { st: null, map: null, layer: "lw", day: 0, img: null, vec: null, vecs: null, loaded: 0 };
  const AR_AREA = { 1: "أفريقيا ونصف الكرة الغربي", 2: "غرب المحيط الهندي", 3: "شرق المحيط الهندي", 4: "القارة البحرية (إندونيسيا)",
                    5: "القارة البحرية (إندونيسيا)", 6: "غرب المحيط الهادئ", 7: "غرب المحيط الهادئ", 8: "نصف الكرة الغربي وأفريقيا" };
  const fmtDayD = new Intl.DateTimeFormat(LOC, { timeZone: "UTC", weekday: "long", day: "numeric", month: "long" });
  const fmtDMo = new Intl.DateTimeFormat(LOC, { timeZone: "UTC", day: "numeric", month: "long" });
  const fmtDM = new Intl.DateTimeFormat(LOC, { timeZone: "UTC", day: "numeric" });
  const dOf = (s) => new Date(s + "T00:00:00Z");
  const strength = (a) => (a < 1 ? "ضعيف" : a < 1.5 ? "متوسط" : a < 2.5 ? "قوي" : "قوي جدًا");
  // the maps come from the evening run, so their first day is yesterday by the time the page is read (17 Nov 2026:
  // the page called the 16th "today" all day of the 17th). Days are named against today's date in Makkah.
  const todayISO = () => new Date(Date.now() + 3 * 3600e3).toISOString().slice(0, 10);
  const dayDiff = (d) => Math.round((dOf(d) - dOf(todayISO())) / 86400e3);
  function dayLab(d) {
    const k = dayDiff(d);
    const rel = k === 0 ? "اليوم" : k === -1 ? "أمس" : k < -1 ? (k === -2 ? "قبل يومين" : `قبل ${num(-k)} ${-k <= 10 ? "أيام" : "يومًا"}`) : after(k);
    return `${rel}: ${fmtDayD.format(dOf(d))}`;
  }
  const todayIdx = (days) => Math.max(0, (days || []).indexOf(todayISO()));

  function scaleColor(lg, v) {
    const st = lg.stops, p = Math.max(0, Math.min(1, (v - lg.vmin) / (lg.vmax - lg.vmin)));
    let k = 0; while (k < st.length - 2 && st[k + 1].p < p) k++;
    const a = st[k], b = st[k + 1], t = b.p > a.p ? (p - a.p) / (b.p - a.p) : 0;
    const h = (c, i) => parseInt(c.slice(i, i + 2), 16);
    return `rgb(${[1, 3, 5].map((i) => Math.round(h(a.c, i) + (h(b.c, i) - h(a.c, i)) * t)).join(",")})`;
  }

  // five summary charts, one per tab (Fahad, 29 Nov 2026: «اهنئك أبدعت ،، أضفها»; server tabx.py): a card shows only
  // when tonight's run drew its picture (mjo.json "tabx" {name: version})
  // the fertility index and the river timetable drawn by the page itself (Fahad, 2 Dec 2026: «الخصب والنهر أولًا»,
  // after the oscillation charts): big Arabic labels on a phone, time running right to left, a tap opens the day/city
  const TX = (() => {
    const C = { bg: "#f6f4ef", grid: "rgba(19,41,61,.07)", ink: "#13293d", muted: "#5f6b76", sea: "#1f7a80" };
    const FONT = 'direction="ltr" font-family="IBM Plex Sans Arabic, Inter, -apple-system, Segoe UI, sans-serif"';
    // five components (Fahad, 16 Dec 2026: «الحدث الدافئ، إشارة MJO، الرطوبة، أخدود، روسبي»), stacked from the bottom
    // in his order; the MJO signal is one reading of the wheel/verdict (the old phase + isolated component merged)
    const DRV = [["warm", "الحدث الدافئ", "#e05a47"], ["mjo", "إشارة MJO", "#f4a261"], ["pw", "الرطوبة", "#2f8f8f"],
                 ["trough", "أخدود", "#13495a"], ["ros", "روسبي", "#8f1d3a"]];
    // rows written before the change carry the phase and the component apart: merge them the same way as the server
    const five = (r) => {
      const d = r.drv || {};
      if (!("mjof" in d)) return r;
      const drv = { warm: d.warm || 0, mjo: Math.max(d.mjo || 0, d.mjof || 0), pw: d.pw || 0, trough: d.trough || 0, ros: d.ros || 0 };
      return { ...r, drv, total: Math.round(Object.values(drv).reduce((a, b) => a + b, 0)) };
    };
    const CLS = (v) => v >= 75 ? "خصب جدًا" : v >= 50 ? "خصب" : v >= 25 ? "ضعيف" : "عقيم";
    const dOf_ = (iso) => new Date(iso.slice(0, 10) + "T12:00:00Z");
    const wdS = new Intl.DateTimeFormat("ar-SA-u-nu-arab-ca-gregory", { timeZone: "UTC", weekday: "short" });
    const dayN = (iso) => num(+iso.slice(8, 10));
    function fertSVG(rows, waves, sel) {
      const W = 360, H = 236, top = 30, bot = 40, L = 10, R = 30, n = rows.length, slot = (W - L - R) / n, bw = slot * .62;
      const X = (i) => W - R - (i + .5) * slot;               // day 1 at the right
      const Y = (v) => top + (H - top - bot) * (1 - v / 100);
      let g = `<svg viewBox="0 0 ${W} ${H}" ${FONT} style="display:block;width:100%;background:${C.bg};border-radius:14px">`;
      for (const v of [25, 50, 75, 100]) g += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="${C.grid}"/>`;
      for (const [v, t] of [[12.5, "عقيم"], [37.5, "ضعيف"], [62.5, "خصب"], [87.5, "خصب جدًا"]])
        g += `<text x="${W - 4}" y="${Y(v)}" font-size="8.5" fill="#5d6773" text-anchor="middle" dominant-baseline="middle" transform="rotate(-90 ${W - 12} ${Y(v)})">${t}</text>`;
      for (const w of waves || []) {
        const i = rows.findIndex((r) => r.d === w.start), j = rows.findIndex((r) => r.d === w.end);
        if (i < 0 && j < 0) continue;
        const a = i < 0 ? 0 : i, b = j < 0 ? n - 1 : j;
        g += `<rect x="${X(b) - slot / 2}" y="${top - 16}" width="${(b - a + 1) * slot}" height="${H - top - bot + 16}" rx="6" fill="rgba(224,90,71,.10)"/>`;
        g += `<text x="${(X(a) + X(b)) / 2}" y="${top - 6}" font-size="10" fill="#e05a47" text-anchor="middle">موجة ${dayN(w.peak || w.start)}</text>`;
      }
      rows.forEach((r, i) => {
        let y0 = 0;
        const on = i === sel;
        for (const [k, , col] of DRV) {
          const v = r.drv[k] || 0; if (v <= 0) continue;
          g += `<rect x="${X(i) - bw / 2}" y="${Y(y0 + v)}" width="${bw}" height="${Y(y0) - Y(y0 + v)}" fill="${col}" opacity="${sel == null || on ? .92 : .45}"/>`;
          y0 += v;
        }
        g += `<text x="${X(i)}" y="${Y(r.total) - 5}" font-size="${on ? 12 : 10.5}" font-weight="700" fill="${on ? C.ink : "#33414f"}" text-anchor="middle">${num(r.total)}</text>`;
        g += `<text x="${X(i)}" y="${H - bot + 14}" font-size="10" font-weight="${on ? 700 : 500}" fill="${on ? C.ink : C.muted}" text-anchor="middle">${dayN(r.d)}</text>`;
        g += `<text x="${X(i)}" y="${H - bot + 27}" font-size="8" fill="${C.muted}" text-anchor="middle">${wdS.format(dOf_(r.d)).replace("ال", "")}</text>`;
        if (on) g += `<rect x="${X(i) - slot / 2 + 1}" y="${top - 18}" width="${slot - 2}" height="${H - top - bot + 48}" rx="7" fill="none" stroke="rgba(19,41,61,.35)"/>`;
        g += `<rect class="tx-hit" data-i="${i}" x="${X(i) - slot / 2}" y="0" width="${slot}" height="${H}" fill="transparent"/>`;
      });
      const ex = rows.map((r, i) => [r.eng, i]).filter(([e]) => e != null);
      if (ex.length > 1) {
        g += `<polyline points="${ex.map(([e, i]) => `${X(i)},${Y(e)}`).join(" ")}" fill="none" stroke="#13293d" stroke-width="1.8" stroke-linejoin="round" pointer-events="none"/>`;
        for (const [e, i] of ex) g += `<circle cx="${X(i)}" cy="${Y(e)}" r="3.2" fill="#13293d" pointer-events="none"/>`;
      }
      return g + "</svg>";
    }
    function fertDetail(r) {
      const parts = DRV.map(([k, lab, col]) => [lab, col, r.drv[k] || 0]).filter((x) => x[2] > 0).sort((a, b) => b[2] - a[2]);
      return `<div class="tx-day"><b>${fmtDayD.format(dOf_(r.d))}</b><span class="tx-score">${num(r.total)} <small>من ١٠٠ · ${CLS(r.total)}</small></span></div>` +
        (parts.length ? `<div class="tx-parts">${parts.map(([lab, col, v]) => `<span><i style="background:${col}"></i>${lab} <b>${num(v)}</b><small>/٢٠</small></span>`).join("")}</div>` : `<p class="muted">لا عامل داعم في هذا اليوم.</p>`) +
        (r.eng != null ? `<div class="tx-eng">اجتماع المكونات فعلًا (قراءة كل ٣ ساعات): <b>${num(r.eng)}</b></div>` : "");
    }
    // ---- river timetable
    const LV = [[150, "#86c6c0", "ضعيف"], [250, "#2f8f8f", "نهر"], [400, "#f4a261", "قوي"], [600, "#e05a47", "شديد"]];
    const lvOf = (v) => { let c = null; for (const l of LV) if (v != null && v >= l[0]) c = l; return c; };
    const hrAr = (iso) => { const h = +iso.slice(11, 13); return h === 0 ? "منتصف الليل" : h === 12 ? "الظهر" : `${num(h % 12)} ${h < 12 ? (h < 5 ? "فجرًا" : "صباحًا") : (h < 17 ? "عصرًا" : h < 19 ? "مساءً" : "ليلًا")}`; };
    function spells(v) {
      const out = []; let j = 0;
      while (j < v.length) {
        if (v[j] != null && v[j] >= LV[0][0]) { const a = j; while (j + 1 < v.length && v[j + 1] != null && v[j + 1] >= LV[0][0]) j++;
          let pk = a; for (let m = a; m <= j; m++) if (v[m] > v[pk]) pk = m; out.push({ a, b: j, pk }); }
        j++;
      }
      return out;
    }
    function rivSVG(info, sel, cur) {
      const t = info.t, n = t.length, rows = info.c, W = 360, nameW = 58, L = 6, top = 34, rh = 24, H = top + rows.length * rh + 8;
      const step = (W - nameW - L) / n, X = (j) => W - nameW - (j + .5) * step;   // time runs right to left
      // the time shown on the river map above (Fahad, 2 Dec 2026: «تفاعلي ويتغير بتحرك النهر»): a line, and the cells
      // under it light up; jc = the 6-hour step nearest that time, or -1 outside the table
      let jc = -1, kf = 0;
      if (cur) { kf = (Date.parse(cur + ":00Z") - Date.parse(t[0] + ":00Z")) / 216e5; const k = Math.floor(kf + 1e-6); if (k >= 0 && k < n) jc = k; }
      let g = `<svg viewBox="0 0 ${W} ${H}" ${FONT} data-w="${W}" data-step="${step}" data-name="${nameW}" data-top="${top}" data-rh="${rh}" style="display:block;width:100%;background:${C.bg};border-radius:14px">`;
      t.forEach((iso, j) => {
        if (iso.slice(11, 13) === "00" && j) g += `<line x1="${X(j) + step / 2}" x2="${X(j) + step / 2}" y1="${top - 22}" y2="${H - 6}" stroke="rgba(19,41,61,.09)"/>`;
        if (iso.slice(11, 13) === "12") g += `<text x="${X(j)}" y="${top - 18}" font-size="10" fill="${C.muted}" text-anchor="middle">${wdS.format(dOf_(iso)).replace("ال", "")} ${dayN(iso)}</text>`;
      });
      if (jc >= 0) g += `<rect x="${X(jc) - step / 2}" y="${top - 12}" width="${step}" height="${H - top + 6}" rx="4" fill="rgba(19,41,61,.07)"/>`;
      rows.forEach((c, r) => {
        const y = top + r * rh + rh / 2, on = r === sel, lit = jc >= 0 && lvOf(c.v[jc]);
        if (on) g += `<rect x="2" y="${y - rh / 2 + 1}" width="${W - 4}" height="${rh - 2}" rx="7" fill="rgba(19,41,61,.06)"/>`;
        g += `<line x1="${L}" x2="${W - nameW}" y1="${y}" y2="${y}" stroke="#e2ddd2" stroke-width="7" stroke-linecap="round"/>`;
        c.v.forEach((v, j) => { const l = lvOf(v); if (l) g += `<rect x="${X(j) - step * .46}" y="${y - 7}" width="${step * .92}" height="14" rx="3.5" fill="${l[1]}" opacity="${jc < 0 || j === jc ? 1 : .55}"/>`; });
        for (const s of spells(c.v)) if (s.b - s.a >= 1) g += `<text x="${X(s.pk)}" y="${y + .5}" font-size="8.5" font-weight="700" fill="#111" text-anchor="middle" dominant-baseline="middle">${num(c.v[s.pk])}</text>`;
        if (lit) g += `<circle cx="${W - nameW + 7}" cy="${y}" r="3.5" fill="${lit[1]}"/>`;
        g += `<text x="${W - 6}" y="${y}" font-size="12" font-weight="${on || lit ? 700 : 600}" fill="${on || lit ? C.ink : jc >= 0 ? "#7c848d" : "#33414f"}" text-anchor="end" dominant-baseline="middle">${c.n}</text>`;
      });
      if (jc >= 0) {
        const xl = X(kf);
        g += `<line x1="${xl}" x2="${xl}" y1="${top - 12}" y2="${H - 4}" stroke="#13293d" stroke-width="1.4" stroke-dasharray="3 3" opacity=".8"/>`;
        g += `<text x="${xl}" y="${top - 2}" font-size="9" font-weight="700" fill="#13293d" text-anchor="middle">${hrAr(cur).replace("منتصف الليل", "١٢ ليلًا")}</text>`;
      }
      g += `<rect class="tx-tap" x="0" y="0" width="${W}" height="${H}" fill="transparent"/>`;
      return g + "</svg>";
    }
    function rivDetail(info, r) {
      const c = info.c[r], sp = spells(c.v), t = info.t;
      if (!sp.length) return `<div class="tx-day"><b>${c.n}</b></div><p class="muted">لا يصل النهر الجوي إلى ${c.n} في الأيام الخمسة القادمة.</p>`;
      return `<div class="tx-day"><b>${c.n}</b></div>` + sp.map((s) => {
        const l = lvOf(c.v[s.pk]), hrs = (s.b - s.a + 1) * 6;
        const nowMk = new Date(Date.now() + 3 * 3600e3).toISOString().slice(0, 16), endT = new Date(Date.parse(t[s.b] + ":00Z") + 6 * 3600e3).toISOString().slice(0, 16);
        const start = s.a === 0 ? (endT <= nowMk ? `مرّ بها اليوم حتى ${hrAr(endT)}` : "فوقها الآن") : `يصل ${fmtDayD.format(dOf_(t[s.a]))} ${hrAr(t[s.a])}`;
        const pkW = s.pk === s.a ? "" : t[s.pk].slice(0, 10) === t[s.a].slice(0, 10) ? ` ${hrAr(t[s.pk])}` : ` ${fmtDayD.format(dOf_(t[s.pk]))} ${hrAr(t[s.pk])}`;
        return `<div class="tx-spell"><i style="background:${l[1]}"></i>${start}، ${s.pk === s.a ? "بشدة" : "ذروته"} <b>${num(c.v[s.pk])}</b> (${l[2]})${pkW}، ويبقى نحو ${num(hrs)} ساعة.</div>`;
      }).join("");
    }
    const KEY = LV.map(([v, col, lab]) => `<span><i style="background:${col}"></i>${lab} من ${num(v)}</span>`).join("");
    const FKEY = DRV.map(([, lab, col]) => `<span><i style="background:${col}"></i>${lab}</span>`).join("") + `<span><i class="ln"></i>اجتماع المكونات</span>`;
    // ---- convection clock as a board (Fahad, 2 Dec 2026: «ساعة الحمل… مثل الخصب والنهر»): a row per zone, 8 cells per
    // day (3-hour frames, Makkah time), time right to left like the river timetable; colour = moisture and lift meeting
    const CK = [[0.15, "#86c6c0", "ضعيف"], [0.3, "#2f8f8f", "اجتماع"], [0.45, "#f4a261", "قوي"], [0.6, "#e05a47", "قوي جدًا"]];
    const ckOf = (v) => { let c = null; for (const l of CK) if (v != null && v >= l[0]) c = l; return c; };
    const HRS = [0, 3, 6, 9, 12, 15, 18, 21];
    const hAr = (h) => h === 0 ? "منتصف الليل" : h === 12 ? "الظهر" : `${num(h % 12)} ${h < 12 ? (h < 5 ? "فجرًا" : "صباحًا") : (h < 17 ? "عصرًا" : h < 19 ? "مساءً" : "ليلًا")}`;
    // the column of a Makkah time "YYYY-MM-DDTHH" in a board whose columns start at day d0 and step every `hrs` hours
    const colOf = (t0, hrs, cur) => cur ? (Date.parse(cur.slice(0, 13) + ":00:00Z") - Date.parse(t0 + ":00:00Z")) / (hrs * 3600e3) : null;
    function clockSVG(info, rows, sel, cur) {
      const nd = info.d.length, n = nd * 8, W = 360, nameW = 84, L = 6, top = 34, rh = 22, H = top + rows.length * rh + 8;
      const step = (W - nameW - L) / n, X = (j) => W - nameW - (j + .5) * step;
      const kf = colOf(info.d[0] + "T00", 3, cur), jc = kf != null && kf >= 0 && kf < n ? Math.floor(kf + 1e-6) : -1;
      let g = `<svg viewBox="0 0 ${W} ${H}" ${FONT} data-w="${W}" data-step="${step}" data-name="${nameW}" data-top="${top}" data-rh="${rh}" style="display:block;width:100%;background:${C.bg};border-radius:14px">`;
      info.d.forEach((d, k) => {
        if (k) g += `<line x1="${X(k * 8) + step / 2}" x2="${X(k * 8) + step / 2}" y1="${top - 22}" y2="${H - 6}" stroke="rgba(19,41,61,.10)"/>`;
        g += `<text x="${X(k * 8 + 3.5)}" y="${top - 18}" font-size="10" fill="${C.muted}" text-anchor="middle">${wdS.format(dOf_(d)).replace("ال", "")} ${dayN(d)}</text>`;
        g += `<line x1="${X(k * 8 + 4) + step / 2}" x2="${X(k * 8 + 4) + step / 2}" y1="${top - 8}" y2="${top - 3}" stroke="#5d6773"/>`;   // noon
      });
      if (jc >= 0) g += `<rect x="${X(jc) - step / 2}" y="${top - 2}" width="${step}" height="${H - top - 4}" rx="2" fill="rgba(19,41,61,.08)"/>`;
      rows.forEach((z, r) => {
        const y = top + r * rh + rh / 2, on = r === sel, lit = jc >= 0 && ckOf(z.f[Math.floor(jc / 8)][jc % 8]);
        if (on) g += `<rect x="2" y="${y - rh / 2 + 1}" width="${W - 4}" height="${rh - 2}" rx="7" fill="rgba(19,41,61,.06)"/>`;
        g += `<line x1="${L}" x2="${W - nameW}" y1="${y}" y2="${y}" stroke="#e2ddd2" stroke-width="7" stroke-linecap="round"/>`;
        z.f.forEach((fr, k) => fr.forEach((v, h) => { const l = ckOf(v), j = k * 8 + h;
          if (l) g += `<rect x="${X(j) - step * .5 + .4}" y="${y - 7}" width="${step - .8}" height="14" rx="2" fill="${l[1]}" opacity="${jc < 0 || j === jc ? 1 : .6}"/>`; }));
        if (lit) g += `<circle cx="${W - nameW + 7}" cy="${y}" r="3.5" fill="${lit[1]}"/>`;
        g += `<text x="${W - 6}" y="${y}" font-size="11.5" font-weight="${on || lit ? 700 : 600}" fill="${on || lit ? C.ink : jc >= 0 ? "#7c848d" : "#33414f"}" text-anchor="end" dominant-baseline="middle">${z.n}</text>`;
      });
      if (jc >= 0) {
        const xl = X(kf);
        g += `<line x1="${xl}" x2="${xl}" y1="${top - 2}" y2="${H - 4}" stroke="#13293d" stroke-width="1.3" stroke-dasharray="3 3" opacity=".8"/>`;
      }
      g += `<rect class="tx-tap" x="0" y="0" width="${W}" height="${H}" fill="transparent"/>`;
      return g + "</svg>";
    }
    function clockDetail(info, z) {
      const out = [];
      z.f.forEach((fr, k) => {
        const on = fr.map((v, h) => [v, h]).filter(([v]) => ckOf(v));
        if (!on.length) return;
        const pk = on.reduce((a, b) => (b[0] > a[0] ? b : a)), l = ckOf(pk[0]);
        const a = on[0][1], b = on[on.length - 1][1];
        const span = a === b ? `حول ${hAr(HRS[a])}` : `من ${hAr(HRS[a])} إلى ${hAr((HRS[b] + 3) % 24).replace("منتصف الليل", "منتصف الليل التالي")}`;
        out.push(`<div class="tx-spell"><i style="background:${l[1]}"></i><b>${fmtDayD.format(dOf_(info.d[k]))}</b>: تجتمع المكونات ${span}${a === b ? ` (${l[2]})` : `، وأقواها ${hAr(HRS[pk[1]])} (${l[2]})`}.</div>`);
      });
      // when in the day the zone ignites (the sum of its frames over the five days)
      const tot = HRS.map((_, h) => z.f.reduce((s, fr) => s + (fr[h] || 0), 0)), hb = tot.indexOf(Math.max(...tot));
      const when = hb >= 6 || hb === 0 ? "ليلًا" : hb >= 4 ? "عصرًا" : hb >= 2 ? "صباحًا" : "فجرًا";
      return `<div class="tx-day"><b>${z.n}</b><span class="tx-score">${num(z.b, 1)} <small>من ٥ أقوى يوم</small></span></div>` +
        (out.length ? out.join("") + `<div class="tx-eng">أنشط ساعات هذه المنطقة في الأيام الخمسة: <b>${when}</b></div>`
          : `<p class="muted">لا تجتمع الرطوبة والرفع في ${z.n} خلال الأيام الخمسة.</p>`);
    }
    // ---- humidity column (Fahad, 2 Dec 2026): one city at a time, levels 1000 (bottom) to 500 hPa, 3-hourly, ECMWF
    const RH = [[0, "#e3cba3"], [30, "#f1e6cf"], [45, "#eef0e6"], [60, "#a9d8d3"], [75, "#2f8f8f"], [85, "#13495a"]];
    const rhCol = (v) => { let c = RH[0][1]; for (const [t, col] of RH) if (v >= t) c = col; return c; };
    function humSVG(info, c, cur) {
      const t = info.t, n = t.length, lv = info.lv, W = 360, labW = 34, L = 6, top = 30, rh = 22, H = top + lv.length * rh + 10;
      const step = (W - labW - L) / n, X = (j) => W - labW - (j + .5) * step, Y = (i) => top + (lv.length - 1 - i) * rh;
      const kf = colOf(t[0].slice(0, 13), 3, cur), jc = kf != null && kf >= -.5 && kf < n ? Math.max(0, Math.round(kf)) : -1;
      let g = `<svg viewBox="0 0 ${W} ${H}" ${FONT} data-w="${W}" data-step="${step}" data-name="${labW}" style="display:block;width:100%;background:${C.bg};border-radius:14px">`;
      t.forEach((iso, j) => {
        if (iso.slice(11, 13) === "00" && j) g += `<line x1="${X(j) + step / 2}" x2="${X(j) + step / 2}" y1="${top - 20}" y2="${H - 6}" stroke="rgba(19,41,61,.14)"/>`;
        if (iso.slice(11, 13) === "12") g += `<text x="${X(j)}" y="${top - 14}" font-size="10" fill="${C.muted}" text-anchor="middle">${wdS.format(dOf_(iso)).replace("ال", "")} ${dayN(iso)}</text>`;
      });
      lv.forEach((p, i) => {
        g += `<text x="${W - 4}" y="${Y(i) + rh / 2}" font-size="9" fill="${C.muted}" text-anchor="end" dominant-baseline="middle">${num(p)}</text>`;
        c.r.forEach((row, j) => {
          const v = row[i], x = X(j) - step / 2 + .5, y = Y(i) + 1;
          g += v == null ? `<rect x="${x}" y="${y}" width="${step - 1}" height="${rh - 2}" fill="#d8d2c4" opacity=".55"/>`
            : `<rect x="${x}" y="${y}" width="${step - 1}" height="${rh - 2}" rx="2" fill="${rhCol(v)}" opacity="${jc < 0 || j === jc ? 1 : .8}"/>`;
          if (v != null && j === jc) g += `<text x="${X(j)}" y="${y + rh / 2 - 1}" font-size="7.5" font-weight="700" fill="${v >= 75 ? "#fff" : "#13293d"}" text-anchor="middle" dominant-baseline="middle">${num(v)}</text>`;
        });
      });
      const nb = lv.filter((_, i) => c.r.every((row) => row[i] == null)).length;
      if (nb) g += `<text x="${(W - labW) / 2}" y="${Y(0) + rh / 2 + (nb - 1) * -rh / 2}" font-size="9" fill="#9a8a76" text-anchor="middle" dominant-baseline="middle">تحت سطح الأرض</text>`;
      if (jc >= 0) g += `<rect x="${X(jc) - step / 2}" y="${top - 3}" width="${step}" height="${lv.length * rh + 6}" rx="3" fill="none" stroke="#13293d" stroke-width="1.2"/>`;
      g += `<rect class="tx-tap" x="0" y="0" width="${W}" height="${H}" fill="transparent"/>`;
      return g + "</svg>";
    }
    // per step: deep (850 and 700 near saturation), mid (700 or above only), low (the lowest air only), dry
    function humKind(info, row) {
      const at = (p) => { const i = info.lv.indexOf(p); return i < 0 ? null : row[i]; };
      const low = row.find((v) => v != null), r85 = at(850), r70 = at(700), up = Math.max(at(600) || 0, at(500) || 0);
      if ((r85 || 0) >= 80 && (r70 || 0) >= 80) return [3, "رطب عميق من الأسفل حتى ٧٠٠ أو أعلى: يكفي لمطر مع رافع"];
      if ((r70 || 0) >= 80 || up >= 85) return [2, "رطب في الأعلى فقط، والأسفل أجف: سحب متوسطة وقد يتبخر المطر قبل الأرض"];
      if ((low || 0) >= 85) return [1, "رطوبة قرب السطح فقط: سحب منخفضة أو ضباب، لا مطر"];
      return [0, ""];
    }
    function humDetail(info, c) {
      const ks = c.r.map((row) => humKind(info, row)), t = info.t, out = [];
      let j = 0;
      while (j < ks.length) {
        if (ks[j][0]) { const a = j; while (j + 1 < ks.length && ks[j + 1][0] === ks[a][0]) j++;
          const end = new Date(Date.parse(t[j] + ":00Z") + 3 * 3600e3).toISOString().slice(0, 16);
          const same = t[a].slice(0, 10) === end.slice(0, 10);
          out.push(`<div class="tx-spell"><i style="background:${["", "#eef0e6", "#a9d8d3", "#13495a"][ks[a][0]]}"></i>${fmtDayD.format(dOf_(t[a]))} ${hrAr(t[a])} إلى ${same ? "" : fmtDayD.format(dOf_(end)) + " "}${hrAr(end)}: ${ks[a][1]}.</div>`); }
        j++;
      }
      return `<div class="tx-day"><b>${c.n}</b><small class="muted">ضغط السطح نحو ${num(c.ps)} هكتوباسكال</small></div>` +
        (out.length ? out.join("") : `<p class="muted">العمود جاف فوق ${c.n} في الأيام الثلاثة: لا تشبع في أي طبقة.</p>`);
    }
    const CKEY = CK.map(([, col, lab]) => `<span><i style="background:${col}"></i>${lab}</span>`).join("");
    const HKEY = [["#e3cba3", "جاف"], ["#eef0e6", "٤٥٪"], ["#a9d8d3", "٦٠٪"], ["#2f8f8f", "٧٥٪"], ["#13495a", "تشبع ٨٥٪"]].map(([col, lab]) => `<span><i style="background:${col}"></i>${lab}</span>`).join("");
    return { five, fertSVG, fertDetail, rivSVG, rivDetail, spells, hrAr, KEY, FKEY, clockSVG, clockDetail, humSVG, humDetail, CKEY, HKEY, HRS };
  })();
  function txFert() {
    const T = M.st.tabx || {}, rows = (T.fertility_rows || []).map(TX.five), box = $("txFert");
    if (!box || !rows || !rows.length) return false;
    const waves = (M.st.wave_watch || {}).waves || [];
    let sel = rows.findIndex((r) => r.d === todayISO()); if (sel < 0) sel = 0;
    const draw = () => {
      box.innerHTML = TX.fertSVG(rows, waves, sel);
      $("txFertDay").innerHTML = TX.fertDetail(rows[sel]);
      box.querySelectorAll(".tx-hit").forEach((h) => h.onclick = () => { sel = +h.dataset.i; draw(); tabGo("resp", rows[sel].d + "T12"); });
    };
    txFert.go = (d) => { const i = rows.findIndex((r) => r.d === d); if (i >= 0 && i !== sel) { sel = i; draw(); } };
    $("txFertKey").innerHTML = TX.FKEY;
    draw();
    return true;
  }
  function txRiv() {
    const T = M.st.tabx || {}, full = T.rivtt_info, box = $("txRiv");
    if (!box || !full || !full.c) return false;
    // the timetable from ICON since 19 Dec 2026 (rivtt_info.src); the hint names the model it was read from
    const hn = $("rivttHint");
    if (hn) { hn.dataset.h0 = hn.dataset.h0 || hn.textContent;
      hn.textContent = full.src === "icon" ? hn.dataset.h0.replace("من النموذج الأوروبي كل ٦ ساعات", "من النموذج الألماني كل ٦ ساعات") : hn.dataset.h0; }
    // the region buttons (Fahad, 2 Dec 2026: «النهر عندما يمر احد مدن الوسطى»): the west first, then the rest
    const groups = [...new Set(full.c.map((c) => c.g || "الغرب"))];
    let grp = txRiv.grp && groups.includes(txRiv.grp) ? txRiv.grp : groups[0], info, sel;
    const pick = () => {
      info = { ...full, c: full.c.filter((c) => (c.g || "الغرب") === grp) };
      sel = info.c.findIndex((c) => c.k === "jeddah" || c.k === "riyadh");
      const first = info.c.map((c, i) => [TX.spells(c.v)[0], i]).filter(([s]) => s).sort((a, b) => a[0].a - b[0].a)[0];
      if (first && !(sel >= 0 && TX.spells(info.c[sel].v).length)) sel = first[1];   // Jeddah / Riyadh when the river reaches it
      if (sel < 0) sel = 0;
    };
    const seg = $("txRivSeg");
    const segDraw = () => {
      if (!seg) return;
      seg.hidden = groups.length < 2;
      // a dot on a region the river reaches in these days
      seg.innerHTML = groups.map((g) => { const hit = full.c.some((c) => (c.g || "الغرب") === g && TX.spells(c.v).length);
        return `<button type="button" class="${g === grp ? "on" : ""}" data-g="${g}">${g}${hit ? ' <i class="dot"></i>' : ""}</button>`; }).join("");
      seg.querySelectorAll("button").forEach((b) => b.onclick = () => { grp = txRiv.grp = b.dataset.g; pick(); segDraw(); draw(); });
    };
    pick();
    const draw = () => {
      box.innerHTML = TX.rivSVG(info, sel, txRiv.cur);
      $("txRivCity").innerHTML = TX.rivDetail(info, sel);
      const svg = box.querySelector("svg");
      box.querySelector(".tx-tap").onclick = (e) => {
        // a tap picks the city of its row and moves the river map to the day of its column
        const pt = svg.createSVGPoint(); pt.x = e.clientX; pt.y = e.clientY;
        const p = pt.matrixTransform(svg.getScreenCTM().inverse()), d = svg.dataset;
        const r = Math.floor((p.y - +d.top) / +d.rh);
        if (r >= 0 && r < info.c.length) sel = r;
        const j = Math.floor((+d.w - +d.name - p.x) / +d.step);
        if (j >= 0 && j < info.t.length && p.x < +d.w - +d.name) {
          const R = RIV() || {}, k = (R.days || []).indexOf(info.t[j].slice(0, 10)), sl = $("rivDay");
          if (k >= 0 && sl) { sl.value = k; sl.dispatchEvent(new Event("input")); return; }   // the map redraws this
        }
        draw();
      };
    };
    txRiv.draw = draw;
    $("txRivKey").innerHTML = TX.KEY;
    segDraw();
    draw();
    return true;
  }
  // the time the tab's maps show (the first visible slider of the tab), and moving them all to a time
  const tabSl = (sec) => [...document.querySelectorAll(`#p-mjo [data-sec="${sec}"] input[type=range]`)].filter((o) => o._tOf && !("own" in o.dataset) && !o.closest("[hidden]"));
  function tabTime(sec) {
    if (TBUS.t && TBUS.t[sec]) return TBUS.t[sec];          // the time the person last moved the tab to
    const r = tabSl(sec)[0];
    return r ? r._tOf(+r.value) : null;
  }
  function tabGo(sec, t) {
    // the slider whose nearest frame is closest to t (an hourly map before a daily one); the bus moves the rest
    let best = null, bd = Infinity;
    for (const o of tabSl(sec)) { const i = tbusNearest(o, t); if (i < 0) continue;
      const d = Math.abs(Date.parse(o._tOf(i) + ":00:00Z") - Date.parse(t + ":00:00Z")); if (d < bd) { bd = d; best = [o, i]; } }
    if (!best) return false;
    best[0].value = best[1]; best[0].dispatchEvent(new Event("input")); return true;
  }
  // a board with region buttons, a row (or city) to pick, and the tab's time as a cursor (convection clock, humidity)
  function txBoard(o) {
    const groups = [...new Set(o.items.map((c) => c.g))];
    let grp = o.st.grp && groups.includes(o.st.grp) ? o.st.grp : groups[0], rows, sel = 0;
    const pick = () => { rows = o.items.filter((c) => c.g === grp); sel = Math.max(0, rows.findIndex((c) => c.k === o.st.k)); if (o.st.k == null || rows[sel].k !== o.st.k) sel = o.first(rows); };
    const seg = $(o.seg);
    const segDraw = () => {
      seg.hidden = groups.length < 2;
      seg.innerHTML = groups.map((g) => `<button type="button" class="${g === grp ? "on" : ""}" data-g="${g}">${g}${o.hit(g) ? ' <i class="dot"></i>' : ""}</button>`).join("");
      seg.querySelectorAll("button").forEach((b) => b.onclick = () => { grp = o.st.grp = b.dataset.g; o.st.k = null; pick(); segDraw(); draw(); });
    };
    const draw = () => {
      const box = $(o.box), cur = tabTime(o.sec);
      box.innerHTML = o.svg(rows, sel, cur);
      if (o.chips) $(o.chips).innerHTML = rows.map((c, i) => `<button type="button" class="${i === sel ? "on" : ""}" data-i="${i}">${c.n}</button>`).join("");
      if (o.chips) $(o.chips).querySelectorAll("button").forEach((b) => b.onclick = () => { sel = +b.dataset.i; o.st.k = rows[sel].k; draw(); });
      $(o.det).innerHTML = o.detail(rows[sel]);
      const svg = box.querySelector("svg");
      box.querySelector(".tx-tap").onclick = (e) => {
        const pt = svg.createSVGPoint(); pt.x = e.clientX; pt.y = e.clientY;
        const p = pt.matrixTransform(svg.getScreenCTM().inverse()), d = svg.dataset;
        if (d.rh) { const r = Math.floor((p.y - +d.top) / +d.rh); if (r >= 0 && r < rows.length) { sel = r; o.st.k = rows[r].k; } }
        const j = Math.floor((+d.w - +d.name - p.x) / +d.step), t = p.x < +d.w - +d.name ? o.timeOf(j) : null;
        if (!(t && tabGo(o.sec, t))) draw();   // the maps move, and the bus redraws the board
      };
    };
    o.st.draw = draw;
    $(o.key).innerHTML = o.keyHTML;
    pick(); segDraw(); draw();
    return true;
  }
  function txClock() {
    const info = (M.st.tabx || {}).convclock_info;
    if (!$("txClock") || !info || !info.z || !info.z.length) return false;
    const st = txClock.st || (txClock.st = {}), lit = (z) => z.f.some((fr) => fr.some((v) => v != null && v >= .15));
    return txBoard({ st, sec: "conv", items: info.z, seg: "txClockSeg", box: "txClock", det: "txClockZone", key: "txClockKey", keyHTML: TX.CKEY,
      hit: (g) => info.z.some((z) => z.g === g && lit(z)),
      first: (rows) => { const i = rows.findIndex(lit); return i < 0 ? 0 : i; },
      svg: (rows, sel, cur) => TX.clockSVG(info, rows, sel, cur), detail: (z) => TX.clockDetail(info, z),
      timeOf: (j) => { const d = info.d[Math.floor(j / 8)]; return d && j >= 0 ? d + "T" + String(TX.HRS[j % 8]).padStart(2, "0") : null; } });
  }
  function txHum() {
    const info = (M.st.tabx || {}).humcol_info;
    if (!$("txHum") || !info || !info.c || !info.c.length) return false;
    const st = txHum.st || (txHum.st = { k: "makkah" });
    const wet = (c) => c.r.some((row) => { const i7 = info.lv.indexOf(700), i8 = info.lv.indexOf(850); return (row[i7] || 0) >= 80 && (row[i8] || 0) >= 80; });
    return txBoard({ st, sec: "pw", items: info.c, seg: "txHumSeg", chips: "txHumCity", box: "txHum", det: "txHumDay", key: "txHumKey", keyHTML: TX.HKEY,
      hit: (g) => info.c.some((c) => c.g === g && wet(c)),
      first: (rows) => { const i = rows.findIndex((c) => c.k === "makkah"); return i >= 0 ? i : Math.max(0, rows.findIndex(wet)); },
      svg: (rows, sel, cur) => TX.humSVG(info, rows[sel], cur), detail: (c) => TX.humDetail(info, c),
      timeOf: (j) => info.t[j] ? info.t[j].slice(0, 13) : null });
  }
  // the river map's day (its pictures are at 3 PM Makkah) moves the timetable's line
  function txRivAt(day) {
    txRiv.cur = day ? day + "T15:00" : null;
    if (txRiv.draw) txRiv.draw();
  }
  function tabxCards() {
    const T = M.st.tabx || {};
    for (const k of ["yesterday", "fertility", "humcol", "rivtt", "convclock"]) {
      const c = $("tx_" + k); if (!c) continue;
      c.hidden = !T[k]; if (!T[k]) continue;
      const u = `${CL}fig/${k}.png?v=${encodeURIComponent(T[k])}`;
      // drawn by the page when the numbers are there, the picture otherwise
      const svg = k === "fertility" ? txFert() : k === "rivtt" ? txRiv() : k === "convclock" ? txClock() : k === "humcol" ? txHum() : false;
      const fw = $("tx_" + k + "_a").closest(".figwrap"), sv = $("tx_" + k + "_svg");
      if (fw) fw.hidden = svg; if (sv) sv.hidden = !svg;
      if (!svg) { $("tx_" + k + "_img").src = u; $("tx_" + k + "_a").href = u; }
    }
  }
  async function mjoOpen() {
    if (!M.st || Date.now() - M.loaded > 30 * 60e3) {
      try { M.st = await getJSON(CL + "mjo.json"); M.loaded = Date.now(); } catch (e) {
        $("mjoNow").innerHTML = `<p class="muted">لم تُحسب بيانات التذبذب بعد. تتحدث كل ليلة عند منتصف الليل بتوقيت مكة.</p>`; return;
      }
      mjoText(); mjoPhase(); mjoPwTable();
    }
    tabxCards(); mjoMap(); pwMapCard(); olrCard(); firCard(); wkCard(); phSum(); setTimeout(dayBadges, 0); geoTapSetup(); ksaCard(); ktCard(); kwCard(); vdCard(); mixCard(); meetCard(); airCard(); tcCard(); rsCard(); jetCard(); tpCard(); lweCard(); nwCard(); poolCard(); rivCard(); rstCard(); tropCard(); mjofCard(); waveCard(); tvCard(); tvStrip(); twCard(); beltCard();
    setTimeout(dvAll, 0);
    // the daily report alone in the first tab, and the page opens on it (Fahad 16 Dec 2026: «اعزل التقرير في تبويب لوحده
    // وضعه في اول صفحة التذبذب»)
    mjoSec(M.sec || "daily", true);
  }

  // section tab bar (Fahad 17 Nov 2026): one section at a time instead of one long page
  function mjoSec(k, keepScroll) {
    setTimeout(() => { document.querySelectorAll('#p-mjo span[id$="DayLabel"]').forEach((l) => l._badge && l._badge()); dvAll(); }, 60);
    const bar = $("mjoTabs"); if (!bar || !bar.querySelector(`[data-s="${k}"]`)) k = "daily";
    M.sec = k;
    try { localStorage.setItem("mjoSec", k); } catch (e) {}
    bar.querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.s === k));
    document.querySelectorAll("#p-mjo [data-sec]").forEach((c) => c.classList.toggle("sec-off", c.dataset.sec !== k));
    const on = bar.querySelector("button.on"); if (on && on.scrollIntoView) on.scrollIntoView({ block: "nearest", inline: "center" });
    if (!keepScroll) $("p-mjo").scrollTop = 0;
    // tabs follow Dr. Khalid's chain (Fahad 11 Dec 2026): src -> resp -> river -> fert, Kingdom tools in "local"
    if (k === "report") [txClock.st, txHum.st].forEach((bs) => { if (bs && bs.draw) setTimeout(bs.draw, 120); });   // the boards' cursor: the maps' time
    // four tabs (Fahad's own split, 11 Dec 2026 4:28 PM): src, river, resp (+ fertility), report (+ Kingdom details)
    const nb = k === "src" ? ["twDay", "keDay"] : k === "resp" ? ["waveDay"] : [];
    nb.forEach((id) => { const el = $(id); if (el && el.oninput) el.dispatchEvent(new Event("input")); });  // neighbours of the shown day
  }
  if ($("mjoTabs")) $("mjoTabs").addEventListener("click", (e) => { const b = e.target.closest("button[data-s]"); if (b) mjoSec(b.dataset.s); });

  function mjoText() {
    const st = M.st, obsNow = st.rmm_now;
    const fcToday = (st.rmm_fc || []).find((f) => f.d === todayISO());
    const now = fcToday || st.rmm_today || st.rmm_now;
    const r = st.report;
    $("mjoReport").hidden = !r;
    const para = (l, i, sec) => /^(المصادر|الخلاصة)/.test(l) ? `<p class="${l.startsWith("المصادر") ? "src" : "sum"}">${l}</p>`
      : `<p${i === 0 && sec === 0 ? ' class="lead"' : ""}>${l}</p>`;
    const rainTable = (rows) => {
      if (!rows || !rows.length) return "";
      const cell = (xs) => xs.length ? xs.map((x) => `<span>${x}</span>`).join("") : `<i>—</i>`;
      let t = `<div class="rtab-wrap"><table class="rtab"><colgroup><col class="r"><col class="d"><col class="w"><col class="c"><col class="c"><col class="c"></colgroup><thead><tr><th>المنطقة</th><th>اليوم</th><th>النافذة الزمنية</th>` +
        `<th class="h">غزير</th><th class="m">متوسط</th><th class="l">خفيف</th></tr></thead><tbody>`;
      rows.forEach((x, i) => {
        const first = i === 0 || rows[i - 1].region !== x.region;
        let span = 1;
        if (first) while (i + span < rows.length && rows[i + span].region === x.region) span++;
        t += `<tr class="${first ? "first" : ""}">` + (first ? `<th scope="row" rowspan="${span}">${x.region}</th>` : "") +
          `<td>${x.day}</td><td>${x.window}</td><td class="h">${cell(x.heavy)}</td><td class="m">${cell(x.moderate)}</td><td class="l">${cell(x.light)}</td></tr>`;
      });
      return t + "</tbody></table></div>";
    };
    // the report in Fahad's layout (17 Nov 2026, report2.py): sub-headings, paragraphs, lists and small tables
    // a short label before a colon in bold («الوضع الراهن:»، «الثقة:» ...; six-section report, Fahad 17 Dec 2026)
    const rlab = (t) => String(t).replace(/^([^:،.<]{2,22}):\s/, "<b>$1:</b> ");
    const blocksHTML = (bs) => bs.map((b) => b.h ? `<h4 class="rsub">${b.h}</h4>` : b.p ? `<p>${rlab(b.p)}</p>`
      : b.img ? `<figure class="rfig"><img src="${CL}fig/${b.img}?v=${encodeURIComponent(b.v || "")}" alt="${b.alt || ""}" loading="lazy" onerror="this.closest('figure').remove()"></figure>`
      : b.note ? `<p class="src">${b.note}</p>` : b.ul ? `<ul class="rlist">${b.ul.map((x) => `<li>${x}</li>`).join("")}</ul>`
      // three columns or more: each row becomes a small card on a phone (labels from the head, 2 Dec 2026)
      : b.table ? `<div class="rtab-wrap"><table class="rgen${b.table.head.length >= 3 ? " rcard" : ""}"><thead><tr>${b.table.head.map((x) => `<th>${x}</th>`).join("")}</tr></thead><tbody>${
          b.table.rows.map((r) => `<tr>${r.map((x, i) => i ? `<td data-l="${String(b.table.head[i] || "").replace(/"/g, "&quot;")}">${x}</td>` : `<th scope="row">${x}</th>`).join("")}</tr>`).join("")}</tbody></table></div>` : "").join("");
    const secHTML = (s, k) => {
      if (s.blocks) return blocksHTML(s.blocks);
      if (!s.table || !s.table.length) return s.lines.map((l, i) => para(l, i, k)).join("");
      // the summary first, then the table, then region by region in words
      const j = s.lines.findIndex((l) => l.startsWith("منطقة "));
      const head = j < 0 ? s.lines : s.lines.slice(0, j), rest = j < 0 ? [] : s.lines.slice(j);
      return head.map((l, i) => para(l, i, k)).join("") + rainTable(s.table) +
        (rest.length ? `<h4 class="rsub">التفصيل منطقة منطقة</h4>` + rest.map((l) => para(l, 1, k)).join("") : "");
    };
    if (r && r.sections) r.sections = r.sections.filter((s) => s.kind !== "rain_noon");  // no noon update any more
    if (r) $("mjoReport").innerHTML = (r.v === 2 ? `<div class="rbrand"><b>${r.brand}</b><span dir="ltr">${r.credit}</span><span>${r.date}</span></div>`
      : `<h3>${r.title}</h3>`) +
      // the 160E alert above the sections (Fahad 20 Dec 2026: «تنبيه واضح وصريح»); a forecast crossing is a softer watch box
      (r.alert && r.alert.title ? `<div class="ralert ${r.alert.kind === "alert" ? "hot" : "watch"}" role="${r.alert.kind === "alert" ? "alert" : "note"}"><b>${r.alert.title}</b><p>${r.alert.p || ""}</p>${
        (r.alert.ul || []).length ? `<ul class="rlist">${r.alert.ul.map((x) => `<li>${rlab(x)}</li>`).join("")}</ul>` : ""}</div>` : "") +
      (r.sections && r.sections.length
      ? r.sections.map((s, k) => `<details class="rsec${s.kind ? " " + s.kind : ""}" open><summary>${s.heading}</summary>${secHTML(s, k)}</details>`).join("")
      : (r.lines || []).map((l) => `<p>${l}</p>`).join("")) +
      // the fixed methodology appendix (daily report charter, Fahad 3 Dec 2026): folded, never inside a section
      (r.method && r.method.length ? `<details class="rsec appendix"><summary>الملحق المنهجي الثابت</summary>${r.method.map((l) => `<p class="src">${l}</p>`).join("")}</details>` : "") +
      `<p class="hint">يصدر التقرير مرة كل يوم عند منتصف الليل بتوقيت مكة من تشغيل المساء، وتتحدث خرائط هذه الصفحة مع كل تشغيلة جديدة للنماذج الأمريكي والأوروبي والألماني، كلٌّ فور اكتماله${r.updated || r.issued ? ` · آخر تحديث ${fmtStamp.format(new Date(r.updated || r.issued))}` : ""}.</p>`;
    let html = "";
    if (now) {
      // phase 2 is "weakly supportive" as in the report: the 25-season study found it near normal (16 Nov 2026)
      const wet = [1, 7, 8].includes(now.phase), weak = now.phase === 2, season = st.wet_season;
      html += `<div class="mjo-big"><span>التذبذب الآن في <b>الطور ${num(now.phase)}</b></span><span>بشدة ${num(now.amp, 2)} (${strength(now.amp)})</span></div>
        <div class="mjo-row"><span>الحمل العميق المصاحب</span><span>${AR_AREA[now.phase]}</span></div>
        <div class="mjo-row"><span>أثره على المملكة</span><span class="${season ? (wet || weak ? "wet" : "dry") : ""}">${
          now.amp < 1 ? "ضعيف التأثير لأن التذبذب ضعيف" : !season ? "خارج موسم الأمطار، تأثيره محدود" : wet ? "طور رطب: يدعم الأمطار"
          : weak ? "داعم ضعيف: أثر الطور ٢ قريب من المعتاد، والأقوى الطوران ٨ و١" : "طور جاف: يكبت الأمطار"}</span></div>
        <div class="mjo-row"><span>${now === st.rmm_now ? "آخر رصد" : now.d === todayISO() ? "اليوم (تقدير من جي إف إس)" : "تقدير جي إف إس"}</span><span>${fmtDayD.format(dOf(now.d))}</span></div>` +
        (st.rmm_today && obsNow ? `<div class="mjo-row"><span>آخر رصد رسمي</span><span>${fmtDayD.format(dOf(obsNow.d))}: الطور ${num(obsNow.phase)} بشدة ${num(obsNow.amp, 2)}</span></div>` : "");
    }
    if (st.rmm_fc && st.rmm_fc.length) {
      const i0 = Math.max(0, st.rmm_fc.findIndex((x) => x.d === now.d));
      const f = st.rmm_fc[Math.min(i0 + 10, st.rmm_fc.length - 1)];
      html += `<div class="mjo-row"><span>بعد عشرة أيام تقريبًا</span><span>الطور ${num(f.phase)} بشدة ${num(f.amp, 2)}</span></div>`;
    }
    $("mjoNow").innerHTML = `<h3>التذبذب المداري (مادن-جوليان)</h3>` + html;
    // the maps refresh after every run (maps.yml, 28 Nov 2026): maps_cycle / ec_cycle name the runs behind the maps
    const runOf = (c) => `${fmtDayD.format(dOf(c.slice(0, 4) + "-" + c.slice(4, 6) + "-" + c.slice(6, 8)))} الساعة ${num(+c.slice(8, 10))} غرينتش`;
    // since 22 Dec 2026 each model's maps are published by themselves; the German run has its own stamp (icon_cycle), and
    // ec_cycle "" = the early pass drew without a complete ECMWF run
    const gc = st.maps_cycle || st.cycle, ec = st.ec_cycle === "" ? "" : st.ec_cycle || st.cycle, ic = st.icon_cycle || "";
    $("mjoUpdated").textContent = `آخر تحديث للخرائط: ${fmtStamp.format(new Date(st.updated))} · النموذج الأمريكي دورة ${runOf(gc)}${ec ? ` · الأوروبي دورة ${runOf(ec)}` : ""}${ic ? ` · الألماني دورة ${runOf(ic)}` : ""}`;
  }

  // RMM phase diagram drawn like the Bureau of Meteorology chart (English labels, white panel)
  // the two oscillation charts in one minimal identity (Fahad, 2 Dec 2026: «تصميم أجمل يحملان نفس الهوية البصرية»):
  // drawn here as SVG; supportive phases 7, 8, 1 shaded blue and 2 lighter (weak support; Almazroui 2023 counts 1, 2, 7, 8
  // as the wet phases; our 25 seasons: phase 2 about 120 % of usual, 3-5 about 40 %), forecast amber
  const ID_PICS = true;   // every map picture is drawn in our identity with its own key strip (17 Dec 2026)
  const OSC = (() => {
    // shared minimal identity for the two oscillation charts
    const C = { bg:"#f6f4ef", grid:"rgba(19,41,61,.07)", ring:"rgba(19,41,61,.16)", ink:"#13293d", muted:"#5f6b76",
                sea:"#1f7a80", amber:"#1f7a80", red:"#e05a47", fert:"rgba(224,90,71,.16)", fert2:"rgba(224,90,71,.07)", fertInk:"#e05a47", fc:"#1f7a80", dwell:"#2f8f8f" };
    const MON = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
    const dm = (d) => `${+d.slice(8)} ${MON[+d.slice(5,7)-1]}`;
    function frame(R, size, sectors, labels) {
      // sectors: list of [a0,a1] degrees to tint (supportive), labels: [{a,r,t}]
      const P = 22, S = (size - 2*P) / (2*R), X = (x)=>P+(x+R)*S, Y = (y)=>P+(R-y)*S;
      let g = `<svg viewBox="0 0 ${size} ${size}" direction="ltr" font-family="Inter, -apple-system, Segoe UI, sans-serif" style="display:block;width:100%;background:${C.bg};border-radius:14px">`;
      const rr = R*S, cx = X(0), cy = Y(0);
      for (const [a0,a1,fill] of sectors) {                 // supportive wedge, inside the outer ring only
        const p = (a)=>[cx+rr*Math.cos(a*Math.PI/180), cy-rr*Math.sin(a*Math.PI/180)];
        const [x0,y0]=p(a0),[x1,y1]=p(a1), big = (a1-a0) > 180 ? 1 : 0;
        g += `<path d="M${cx},${cy} L${x0},${y0} A${rr},${rr} 0 ${big} 0 ${x1},${y1} Z" fill="${fill||C.fert}"/>`;
      }
      g += `<circle cx="${cx}" cy="${cy}" r="${rr}" fill="none" stroke="${C.grid}"/>`;
      for (let k = 1; k <= Math.floor(R); k++) g += `<circle cx="${cx}" cy="${cy}" r="${k*S}" fill="none" stroke="${k===1?C.ring:C.grid}" stroke-width="1" ${k===1?'stroke-dasharray="3 4"':''}/>`;
      g += `<line x1="${X(-R)}" y1="${cy}" x2="${X(R)}" y2="${cy}" stroke="${C.grid}"/><line x1="${cx}" y1="${Y(-R)}" x2="${cx}" y2="${Y(R)}" stroke="${C.grid}"/>`;
      for (const l of labels) {
        const x = cx + l.r*S*Math.cos(l.a*Math.PI/180), y = cy - l.r*S*Math.sin(l.a*Math.PI/180);
        g += `<text x="${x}" y="${y}" text-anchor="middle" dominant-baseline="middle" font-size="${l.fs||13}" font-weight="${l.w||500}" fill="${l.c||C.muted}" letter-spacing=".04em">${l.t}</text>`;
      }
      return { g, X, Y, S };
    }
    function path(X, Y, pts, color, w, dash) {
      return `<polyline fill="none" stroke="${color}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" ${dash?`stroke-dasharray="${dash}"`:''} points="${pts.map(p=>`${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join(" ")}"/>`;
    }
    function fadePath(X, Y, pts, color, w) {           // older = fainter
      let g = ""; const n = pts.length;
      for (let i = 1; i < n; i++) g += `<line x1="${X(pts[i-1][0])}" y1="${Y(pts[i-1][1])}" x2="${X(pts[i][0])}" y2="${Y(pts[i][1])}" stroke="${color}" stroke-opacity="${(0.18+0.82*i/n).toFixed(2)}" stroke-width="${w}" stroke-linecap="round"/>`;
      return g;
    }
    const dot = (x,y,r,c,halo) => (halo?`<circle cx="${x}" cy="${y}" r="${r+6}" fill="${c}" fill-opacity=".18"/>`:"") + `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`;
    const tag = (x,y,t,c,anchor="start",w=500,fs=11) => `<text x="${x}" y="${y}" font-size="${fs}" font-weight="${w}" fill="${c}" text-anchor="${anchor}" stroke="${C.bg}" stroke-width="3" paint-order="stroke">${t}</text>`;

    function phaseChart(st, size=560) {
      const R = 3, ang = (p)=>[[180,225],[225,270],[270,315],[315,360],[0,45],[45,90],[90,135],[135,180]][p-1];
      const L = [];
      for (let p = 1; p <= 8; p++) { const [a0,a1]=ang(p); L.push({a:(a0+a1)/2, r:2.75, t:String(p), fs:15, w:600, c:(st.supP||[7,8,1]).includes(p)?C.fertInk:p===2&&!st.supP?"#f4a261":"#8a9199"}); }
      L.push({a:90,r:2.25,t:"W. PACIFIC",fs:10},{a:270,r:2.25,t:"INDIAN OCEAN",fs:10},{a:0,r:2.2,t:"MARITIME",fs:10},{a:180,r:2.2,t:"AFRICA",fs:10});
      const f = frame(R, size, st.supArc || (st.tv ? [[90,225]] : [[90,225],[225,270,C.fert2]]), L), {X,Y} = f; let g = f.g;
      const cl = (v)=>Math.max(-R+.05,Math.min(R-.05,v));
      const obs = (st.rmm_obs||[]).slice(st.tv ? -45 : -40).map(o=>[cl(o.r1),cl(o.r2),o.d]), fc=(st.rmm_fc||[]).map(o=>[cl(o.r1),cl(o.r2),o.d]);
      g += fadePath(X,Y,obs,C.ink,2.6);
      for (let i = obs.length-1-7; i >= 0; i -= 7) g += `<circle cx="${X(obs[i][0])}" cy="${Y(obs[i][1])}" r="2.6" fill="${C.muted}"/>` + tag(X(obs[i][0])+7,Y(obs[i][1])+4,dm(obs[i][2]),C.muted);
      const o = obs[obs.length-1];
      if (fc.length) {
        g += path(X,Y,[o,...fc],C.fc,2.4,"5 5");
        const e = fc[fc.length-1]; g += dot(X(e[0]),Y(e[1]),3.5,C.fc) + tag(X(e[0])+8,Y(e[1])+4,dm(e[2]),C.fc,"start",600);
        const m = fc[Math.floor(fc.length/2)]; g += dot(X(m[0]),Y(m[1]),2.6,C.fc) + tag(X(m[0])+8,Y(m[1])+4,dm(m[2]),C.fc);
      }
      g += dot(X(o[0]),Y(o[1]),5,C.ink,true) + tag(X(o[0])+10,Y(o[1])-8,dm(o[2]),C.ink,"start",700,12);
      g += tag(X(0),Y(-0.15)+4,"weak",C.muted,"middle",400,10);
      return g + "</svg>";
    }

    // the MJO beat in four sectors, Dr. Khalid's new FIR method (5 Dec 2026): angle = longitude of the active centre - 90
    function firChart(F, size=420) {
      const tr = F.track, R = Math.max(...tr.map((p)=>Math.max(Math.abs(p.x),Math.abs(p.y)))) * 1.3 || 1;
      const L = [{a:45,r:R*.86,t:"EAST 2",fs:12,w:600},{a:135,r:R*.86,t:"WEST 1",fs:12,w:600,c:C.fertInk},{a:225,r:R*.86,t:"WEST 2",fs:12,w:600,c:C.fertInk},{a:315,r:R*.86,t:"EAST 1",fs:12,w:600}];
      const f = frame(R, size, [[90,270]], []), {X,Y} = f; let g = f.g.replace(/<circle[^>]*stroke-dasharray[^>]*\/>/g, "");
      for (const l of L) g += `<text x="${X(l.r*Math.cos(l.a*Math.PI/180))}" y="${Y(l.r*Math.sin(l.a*Math.PI/180))}" text-anchor="middle" dominant-baseline="middle" font-size="${l.fs}" font-weight="${l.w}" fill="${l.c||C.muted}">${l.t}</text>`;
      const pts = tr.map((p)=>[p.x,p.y,p.d]), n = pts.length;
      g += fadePath(X,Y,pts,C.ink,2.6);
      for (let i = n-1-10; i >= 0; i -= 10) g += `<circle cx="${X(pts[i][0])}" cy="${Y(pts[i][1])}" r="2.6" fill="${C.muted}"/>` + tag(X(pts[i][0])+7,Y(pts[i][1])+4,dm(pts[i][2]),C.muted);
      const o = pts[n-1];
      g += dot(X(o[0]),Y(o[1]),5,C.ink,true) + tag(X(o[0])+10,Y(o[1])-8,dm(o[2]),C.ink,"start",700,12);
      return g + "</svg>";
    }
    // «شريط المسار» (Fahad 9 Dec 2026: an easier picture than the cloud-track chart): one equator strip Africa ->
    // Americas, blue where the MJO envelope supports the Kingdom's rain (phases 7/8/1), the core today with its motion,
    // the forecast every 3 days to day 15 (weak days = hollow ring: no meaningful position)
    function stripChart(T, W=420) {
      const H = 178, P = 12, lo0 = -20, lo1 = 340, nl = (l)=>{ l = ((l % 360) + 360) % 360; return l >= lo1 ? l - 360 : l; };
      const X = (l)=>P + (nl(l)-lo0)/(lo1-lo0)*(W-2*P), y0 = 50, y1 = 112, yt = 66, yf = 96;
      let g = `<svg viewBox="0 0 ${W} ${H}" direction="ltr" font-family="Inter, -apple-system, Segoe UI, sans-serif" style="display:block;width:100%;background:${C.bg};border-radius:14px">`;
      const band = (a,b,fill)=>`<rect x="${X(a)}" y="${y0}" width="${X(b)-X(a)}" height="${y1-y0}" fill="${fill}"/>`;
      g += band(-20,50,"rgba(224,90,71,.2)") + band(50,165,"rgba(19,41,61,.06)") + band(165,339.9,"rgba(224,90,71,.2)");
      g += `<line x1="${X(-20)}" y1="${(yt+yf)/2}" x2="${X(339.9)}" y2="${(yt+yf)/2}" stroke="${C.bg}" stroke-opacity=".6"/>`;
      g += `<text x="${X(-18)}" y="${yt+4}" font-size="9" fill="${C.ink}" fill-opacity=".55">NOW</text><text x="${X(-18)}" y="${yf+4}" font-size="9" fill="${C.fc}" fill-opacity=".8">FCST</text>`;
      g += `<text x="${(X(165)+X(339))/2}" y="${y0-8}" text-anchor="middle" font-size="11" font-weight="700" fill="${C.fertInk}">SUPPORT</text>`;
      g += `<text x="${(X(50)+X(165))/2}" y="${y0-8}" text-anchor="middle" font-size="11" fill="${C.muted}">NO SUPPORT</text>`;
      g += `<text x="${(X(-20)+X(50))/2}" y="${y0-8}" text-anchor="middle" font-size="11" font-weight="700" fill="${C.fertInk}">SUPPORT</text>`;
      for (const [l,t] of [[15,"AFRICA"],[76,"INDIAN OC."],[142,"MARITIME"],[215,"C. PACIFIC"],[290,"AMERICAS"]])
        g += `<text x="${X(l)}" y="${y1+15}" text-anchor="middle" font-size="9.5" fill="${C.muted}">${t}</text>`;
      const obs = T.obs || [], fc = T.fc || [], o = obs[obs.length-1];
      if (!o) return g + "</svg>";
      const K0 = (T.verdict || {}).core, trail = K0 && K0.track ? K0.track.slice(-6, -1) : obs.slice(-6, -1).filter((x)=>x.amp >= 1).map((x)=>x.env);
      trail.forEach((l,i)=>{ g += `<circle cx="${X(l)}" cy="${yt}" r="3.2" fill="${C.ink}" fill-opacity="${(0.18+0.13*i).toFixed(2)}"/>`; });
      const pts = fc.filter((x)=>x.lead % 3 === 0 && x.lead <= 15), grp = [];
      for (const x of pts) {
        const w = x.amp < 1, last = grp[grp.length-1];
        if (last && last.w === w && (w || Math.abs(nl(x.env)-nl(last.env)) < 15)) { last.to = x.d; continue; }
        grp.push({ env: x.env, w, d: x.d, to: null });
      }
      grp.forEach((q,i)=>{
        const cx = X(q.env), lab = (q.to ? `${dm(q.d)}–${dm(q.to)}` : dm(q.d)) + (q.w ? " weak" : ""), yl = y1 + 32 + (i % 2) * 15;
        g += q.w ? `<circle cx="${cx}" cy="${yf}" r="7" fill="none" stroke="${C.fc}" stroke-width="1.6" stroke-dasharray="2.5 2"/>`
                 : `<circle cx="${cx}" cy="${yf}" r="8" fill="${C.fc}"/>`;
        g += `<line x1="${cx}" y1="${yf+9}" x2="${cx}" y2="${yl-11}" stroke="${C.fc}" stroke-opacity=".4"/>`;
        g += `<text x="${cx}" y="${yl}" text-anchor="middle" font-size="11.5" font-weight="600" fill="${C.fc}">${lab}</text>`;
      });
      // today's core and its motion: the core tracker (tv.verdict.core, OLR core, 7-day slope) when present, else
      // our index envelope; the card's «حركة القلب» row and this strip tell one story
      const K = (T.verdict || {}).core, ref = obs[obs.length-6], cx = X(K ? K.lon : o.env);
      if (K || o.amp >= 1) {
        const dl = ref ? ((o.env - ref.env + 540) % 360) - 180 : 0;
        const dir = K ? (K.dir === "east" ? 1 : K.dir === "west" ? -1 : 0) : dl > 5 ? 1 : dl < -5 ? -1 : 0;
        if (dir) g += `<path d="M${cx+dir*14},${yt-6} L${cx+dir*25},${yt} L${cx+dir*14},${yt+6} Z" fill="${C.ink}"/>`;
        g += `<circle cx="${cx}" cy="${yt}" r="10" fill="${C.ink}" stroke="${C.bg}" stroke-width="2"/>`;
      } else g += `<circle cx="${cx}" cy="${yt}" r="9" fill="none" stroke="${C.ink}" stroke-width="2" stroke-dasharray="3 2"/>`;
      g += `<text x="${cx}" y="${y0-24}" text-anchor="middle" font-size="12.5" font-weight="700" fill="${C.ink}">TODAY ${dm(o.d)}</text><line x1="${cx}" y1="${y0-20}" x2="${cx}" y2="${yt-11}" stroke="${C.ink}" stroke-opacity=".5"/>`;
      return g + "</svg>";
    }
    return { phaseChart, firChart, stripChart };
  })();

  // «الحكم المداري» (tropverdict.py; Fahad, 9 Dec 2026: «قرارا دقيقا ومفيدا وعمليا لقراءة التذبذب»): our own MJO index
  // from CFS clouds and winds, one verdict: is the support active now, when it ends or changes, when it returns
  function tvCard() {
    const T = (M.st || {}).tv;
    const hc = $("tvHovCard");
    if (hc) {
      hc.hidden = !T;
      if (T) { const u = `${CL}fig/tv_hov.png?v=${encodeURIComponent(M.st.updated)}`; $("tvHovFig").src = u; $("tvHovLink").href = u; }
    }
    if (!T || !T.verdict) return;
    const v = T.verdict, dd = (s) => fmtDMo.format(dOf(s));
    const CL_W = { sup: "يدعم أمطار المملكة", p2: "لا يدعم أمطار المملكة (الطور ٢)", supr: "يكبح أمطار المملكة", weak: "ضعيف لا يرجّح شيئًا" };
    const TO_W = { sup: "طور داعم", p2: "الطور ٢ غير الداعم", supr: "أطوار كابحة", weak: "حالة ضعيفة لا ترجّح" };
    const conf = (c) => c ? `، والثقة ${c}` : "";
    // the state NOW from the official index (JMA RMM) when it is at most 3 days old; ours keeps the forecast
    // (out-of-sample test 9 Dec 2026: the official index read the present better; Fahad «طبّقهما»)
    const R = M.st.rmm_now, age = R && R.d ? Math.round((dOf(T.verdict.d) - dOf(R.d)) / 864e5) : 99;
    const off = R && R.amp != null && age >= 0 && age <= 3;
    const clsOf = (p) => p.amp < 1 ? "weak" : [7, 8, 1].includes(p.phase) ? "sup" : p.phase === 2 ? "p2" : "supr";
    const N = off ? { phase: R.phase, amp: R.amp, cls: clsOf(R) } : { phase: v.phase, amp: v.amp, cls: v.now };
    const sup = N.cls === "sup";
    let chip = sup ? "الدعم المداري قائم الآن" : N.cls === "weak" ? "التذبذب ضعيف الآن، فلا دعم مداري يُعتمد عليه" : "لا دعم مداري لأمطار المملكة الآن";
    let rows = `<div class="mjo-big">${N.cls === "weak" ? "<span>بلا طور مؤثر</span>" : `<span>الطور <b>${num(N.phase)}</b></span>`}<span>السعة ${N.amp < 0.1 ? "دون ٠٫١" : num(N.amp, 2)} (${strength(N.amp)})</span></div>`;
    rows += `<div class="mjo-row"><span>الآن</span><span class="${sup ? "wet" : "dry"}">${N.cls === "weak" ? "" : `الحمل في ${AR_AREA[N.phase]}، و`}${CL_W[N.cls]}${off ? ` (المؤشر الرسمي، ${dd(R.d)})` : ""}</span></div>`;
    if (off) rows += `<div class="mjo-row"><span>مؤشرنا</span><span>الطور ${num(v.phase)} بسعة ${num(v.amp, 2)}، ${CL_W[v.now]}؛ ومنه التنبؤ بالأسابيع القادمة</span></div>`;
    if (v.now === "sup") {
      rows += `<div class="mjo-row"><span>متى ينتهي</span><span>${v.until ? `نحو ${dd(v.until)}، ثم ${TO_W[v.next] || ""}${conf(v.until_conf)}` : `مستمر إلى آخر مدى التوقع${conf(v.until_conf)}`}</span></div>`;
    } else if (v.change) {
      rows += `<div class="mjo-row"><span>${off && N.cls !== v.now ? "تغيّر مؤشرنا" : "التغير القادم"}</span><span>نحو ${dd(v.change)} إلى ${TO_W[v.change_to] || ""}${conf(v.change_conf)}</span></div>`;
    }
    if (v.now !== "sup") {
      rows += `<div class="mjo-row"><span>متى يعود الدعم</span><span>${v.ret ? `نحو ${dd(v.ret)}${v.ret_end ? ` حتى ${dd(v.ret_end)}` : ""}${conf(v.ret_conf)}${v.ret_agree ? "، وأكده التشغيل السابق" : "، ولم يؤكده تشغيل سابق بعد"}` : `لا عودة في مدى التوقع الموثوق${v.ret_horizon ? ` (حتى ${dd(v.ret_horizon)})` : ""}`}</span></div>`;
      if (v.ret && !sup) chip += `، وقد يعود نحو ${dd(v.ret)}`;
    }
    // «حركة القلب» (tropverdict.core_track; Fahad 9 Dec 2026 «أضفه سطر تنبيه»): where the convective core is and how it
    // moves, read from the clouds; a warning line only, it never moves the return date (weak in the 2018-2026 test)
    const K = v.core;
    if (K && K.lon != null) {
      const L = K.lon, KT = K.test || {};
      const where = L <= 180 ? `${num(Math.round(L))}° شرقًا` : `${num(Math.round(360 - L))}° غربًا`;
      const area = L < 45 ? "شرق أفريقيا" : L < 100 ? "المحيط الهندي" : L < 150 ? "القارة البحرية" : L < 210 ? "غرب الهادئ" : "وسط الهادئ";
      const mv = K.dir === "east" ? `ويتقدم شرقًا بنحو ${num(Math.abs(K.spd))} م/ث` : K.dir === "west" ? `ويتراجع غربًا بنحو ${num(Math.abs(K.spd))} م/ث` : K.dir === "stall" ? "ومتعثر في مكانه" : "وقد تشكّل هناك قبل أيام قليلة";
      let txt = `القلب عند ${where} في ${area} ${mv}`;
      if (v.now !== "sup" && v.ret) {
        if (K.dir === "west" || K.dir === "stall") txt += `؛ وفي اختبار ٢٠١٨–٢٠٢٦ تأخرت عودة الدعم عن موعد النموذج أكثر من أربعة أيام في ${num(KT.late_back || 44)}٪ من مثل هذه الحالات مقابل ${num(KT.late_east || 31)}٪ حين يتقدم، فقد يتأخر موعد ${dd(v.ret)}`;
        else if (K.dir === "east") txt += `؛ وحين يتقدم صدق موعد العودة في ${num(KT.hit_east || 58)}٪ من الاختبار`;
      }
      rows += `<div class="mjo-row"><span>حركة القلب</span><span>${txt}</span></div>`;
    }
    rows += `<div class="mjo-row"><span>ما يعنيه</span><span>الطور الداعم يجهّز الرطوبة قبل الحالة بسبعة إلى عشرة أيام، والمطر يحتاج أخدودًا يلتقي بها</span></div>`;
    const F = (M.st.fir || {}).mjo, W = (M.st.weekly || {}).weeks;
    const SECW = { E1: "القطاع الشرقي الأول", E2: "القطاع الشرقي الثاني", W1: "القطاع الغربي الأول", W2: "القطاع الغربي الثاني" };
    let cmp = [];
    if (F && F.sector) cmp.push(`نبض التذبذب في ${SECW[F.sector]}، وهو مرشّح بطيء للمسار لا يدخل في الحكم`);
    if (W && W.length) cmp.push(`النوافذ الأسبوعية: ${W.map((x) => `${num(x.p)}٪`).join(" ثم ")} للأسابيع الثاني إلى الرابع (المعتاد ٣٣٪)`);
    if (cmp.length) rows += `<div class="mjo-row"><span>للمقارنة</span><span>${cmp.join("؛ ")}</span></div>`;
    const t = T.test || {};
    rows += `<p class="hint">الحالة الآن من المؤشر الرسمي للوكالة اليابانية حين يكون حديثًا، لأنه قرأ الحاضر أدق في الاختبار خارج العينة؛ والتنبؤ من مؤشرنا: السحب والرياح عند ٨٥٠ و٢٠٠ على خط الاستواء من النظام الموسمي الأمريكي، بطريقة المؤشر الأسترالي، ويوافقه بارتباط ${num((t.bom || [0.91])[0], 2)}. اختبرناه على مواسم ${t.seasons ? "٢٠١٩ إلى ٢٠٢٦" : ""}: بعد يوم في الأطوار ٧ و٨ و١ كان الأسبوع ممطرًا فوق المعتاد في ${num(t.sup || 42)}٪ من المرات، وفي الأطوار ٣ إلى ٦ ${num(t.supr || 32)}٪، وفي الطور ٢ ${num(t.p2 || 16)}٪، والمعتاد ${num(t.base || 33)}٪. والتوقع من تشغيل ${fmtDayD.format(dOf(T.init))}؛ ولا يُعلن عن عودة الدعم بثقة حتى يتفق عليها تشغيلان متتاليان، وعودة بعد ثمانية أيام فأكثر ثقتها منخفضة لأنها صدقت في ٤٠٪ فقط من الاختبار.</p>`;
    const old = `<p class="osc-chip ${sup ? "on" : "off"}">${chip}</p>` + rows;
    $("mjoNow").innerHTML = wheelVerdict(old) || `<h3>الحكم المداري</h3>` + old;
  }

  // ONE reading of the tropical source (Fahad 11 Dec 2026: «توحيد الرؤية بين الخرائط.. منهجنا واضح وموحد في قراءة
  // النظام المداري»): the verdict comes from the eight-phase wheel of the doctor's own index (800 hPa convergence,
  // 15S-15N), told in his four sectors; every other index is folded under «مؤشرات أخرى للمقارنة»
  const PH_LON = [-10, 50, 85, 105, 125, 145, 165, 195, 350];
  function wheelLon(r1, r2) {
    const a = ((Math.atan2(r2, r1) * 180 / Math.PI - 180) % 360 + 360) % 360 / 45, k = Math.floor(a) % 8, f = a - Math.floor(a);
    return ((PH_LON[k] + (PH_LON[k + 1] - PH_LON[k]) * f) % 360 + 360) % 360;
  }
  const SEC_AR = { E1: "الشرقي الأول", E2: "الشرقي الثاني", W1: "الغربي الأول", W2: "الغربي الثاني" };
  // the doctor's sectors by wheel phase: 1-3 Africa and the Indian Ocean (E1), 4-6 the Maritime Continent and the west
  // Pacific (E2), 7 the date line (W1), 8 the western hemisphere (W2)
  const PH_SEC = { 1: "E1", 2: "E1", 3: "E1", 4: "E2", 5: "E2", 6: "E2", 7: "W1", 8: "W2" };
  const secP = (p) => PH_SEC[p.phase];
  const WH_TEST = { 1: "٤١٪ في الأسبوع نفسه (وفيه وقعت حالة ٢٩ نوفمبر إلى ١ ديسمبر) ثم يجف", 2: "٢٣٪", 3: "١٥٪", 4: "٢٣٪", 5: "٣٦٪", 6: "٤٥٪", 7: "٤٨٪", 8: "٤٥٪" };   // 15-day departure wheel, ERA5 2001-22 (11 Dec 2026)
  // phase 1 supports the same week (42 %, the 29 Nov-1 Dec 2026 case fell in it; Fahad 11 Dec), 7 and 8 the week after
  // (54 / 50 %); 6 is the weakest of the three (45 %), told as a weak support until it is retested with its sample
  function wheelCls(p) { return p.amp < 1 ? "weak" : [7, 8, 1].includes(p.phase) ? "sup" : p.phase === 6 ? "sup6" : [2, 3, 4].includes(p.phase) ? "supr" : "mid"; }
  // the four-stage Hovmoller of the departure (Fahad 11 Dec 2026 chose: keep the wheel, add the departure chart)
  function hovCard(Wh) {
    const H = Wh && Wh.hov;
    if (!H || !H.rows || !H.rows.length) return;
    $("hovCard").hidden = false;
    $("hovRead").textContent = H.read || "";
    $("hovFig").src = `${CL}fig/hovd.png?v=${encodeURIComponent((M.st || {}).updated || "")}`;
    hovCard.H = H;
  }
  // «تتبع الحالة» (Fahad 30 Dec 2026): the coming case in every published run of the two models, st.case_track
  // (server nextcase.track, kept by pubmaps.py); model/case_track.json until the first run that carries it
  async function caseCard() {
    const st = M.st || {};
    let T = st.case_track;
    if (T === undefined) T = await fetch("case_track.json").then((r) => r.ok ? r.json() : null).catch(() => null);
    const ok = !!(T && T.rows && T.rows.length && T.b >= todayISO());
    $("caseCard").hidden = !ok;
    if (!ok) return;
    $("caseState").textContent = `${T.title}: ${T.state}`;
    $("caseRead").textContent = T.read;
    const cell = (x) => !Array.isArray(x) ? `<td class="none">—</td>`
      : `<td><b>${fmtDMo.format(dOf(x[0]))}</b><span class="case-bar"><i style="width:${x[1]}%"></i></span><span>${num(x[1])}٪ · ${T.gates[x[2]] || ""}</span></td>`;
    const run = (c) => `<th scope="row">${fmtDMo.format(dOf(`${c.slice(0, 4)}-${c.slice(4, 6)}-${c.slice(6, 8)}`))}<small>${num(+c.slice(8, 10))} غرينتش</small></th>`;
    $("caseRows").innerHTML = `<table class="case-t"><thead><tr><th>التشغيل</th><th>الأوروبي</th><th>الألماني</th></tr></thead><tbody>${
      T.rows.map((x) => `<tr>${run(x.c)}${cell(x.ec)}${cell(x.icon)}</tr>`).join("")}</tbody></table>`;
  }
  // the day of the wheel's slider marked on the Hovmoller (Fahad 11 Dec 2026: «مخطط هوفمولر ايضا لا يتحرك مع الأيام»)
  function hovMark(d) {
    const H = hovCard.H, m = $("hovMark");
    if (!m) return;
    const k = H && H.ax ? H.rows.findIndex((r) => r.d === d) : -1;
    if (k < 0) { m.hidden = true; return; }
    const A = H.ax, y = A.y0 + (k - A.lo) / (A.hi - A.lo) * (A.y1 - A.y0);
    m.style.top = `${(1 - y) * 100}%`; m.style.left = `${A.x0 * 100}%`; m.style.width = `${(A.x1 - A.x0) * 100}%`;
    $("hovMarkLab").textContent = dayLab(d);
    m.hidden = false;
  }
  // «نافذة الخصب القادمة» (Fahad 12 Dec 2026: «متى نافذة الخصب القادمة، لا نريد تفاصيل أخرى»): ONE answer, the same as
  // the report's section 3 (nextwin.py writes st.nextwin when the nightly report is built)
  function nwCard() {
    const N = (M.st || {}).nextwin, c = $("nwCard");
    if (!c) return;
    c.hidden = !(N && N.line);
    if (c.hidden) return;
    $("nwLine").textContent = N.line;
    $("nwLine").className = "nw-line " + (N.state === "none" ? "off" : "on");
    $("nwWhy").innerHTML = (N.why || []).map((t) => `<li>${t}</li>`).join("");
  }

  function wheelVerdict(old) {
    const W = ((M.st || {}).lowwarm || {}).pool, Wh = W && W.wheel;
    if (!Wh || !Wh.obs || !Wh.obs.length) return null;
    const o = Wh.obs[Wh.obs.length - 1], fc = Wh.fc || [], dd = (s) => fmtDMo.format(dOf(s));
    const cls = wheelCls(o), sec = secP(o);
    const CW = { sup: o.phase === 1 ? "يدعم أمطار المملكة في أسبوعه هذا، ثم يغادر الحمل إلى المحيط الهندي" : "يدعم أمطار المملكة",
                 sup6: "تمهيد ودعم ضعيف", supr: "يكبح أمطار المملكة", mid: "طور انتقالي", weak: "ضعيف لا يرجّح شيئًا" };
    let chip = cls === "sup" ? "الدعم المداري قائم الآن" : cls === "weak" ? "التذبذب ضعيف الآن، فلا دعم مداري يُعتمد عليه" : "لا دعم مداري لأمطار المملكة الآن";
    let r = `<div class="mjo-big">${cls === "weak" ? "<span>بلا طور مؤثر</span>" : `<span>الطور <b>${num(o.phase)}</b></span>`}<span>السعة ${num(o.amp, 2)} (${strength(o.amp)})</span></div>`;
    r += `<div class="mjo-row"><span>آخر رصد، ${dd(o.d)}</span><span class="${cls === "sup" ? "wet" : "dry"}">${cls === "weak" ? "" : `فوق ${AR_AREA[o.phase]}، و`}${CW[cls]}</span></div>`;
    const ret = cls === "sup" ? null : fc.find((x) => wheelCls(x) === "sup"), last = fc[fc.length - 1];
    if (cls === "sup") {
      const end = fc.find((x) => wheelCls(x) !== "sup");
      r += `<div class="mjo-row"><span>التوقع</span><span>${end ? `${end.amp < 1 ? "يضعف التذبذب" : `ينتقل إلى الطور ${num(end.phase)} (${CW[wheelCls(end)]})`} نحو ${dd(end.d)}` : `يستمر الدعم إلى آخر التوقع (${dd(last ? last.d : o.d)})`}</span></div>`;
    } else if (ret) {
      r += `<div class="mjo-row"><span>متى يعود الدعم</span><span>نحو ${dd(ret.d)} حين يبلغ الطور ${num(ret.phase)} فوق ${AR_AREA[ret.phase]}</span></div>`;
      chip += `، وقد يعود نحو ${dd(ret.d)}`;
    } else if (last) {
      const wk = fc.find((x) => x.amp < 1);
      r += `<div class="mjo-row"><span>التوقع</span><span>${wk ? `يضعف التذبذب قرابة ${dd(wk.d)}، ` : ""}ولا يبلغ طور الدعم حتى آخر التوقع (${dd(last.d)})</span></div>`;
    }
    hovCard(Wh);
    caseCard();
    r += `<p class="hint">الحكم من عجلة المراحل الثماني: الأطوار ٧ و٨ و١ تدعم أمطار المملكة، و٢ و٣ و٤ تكبحها. والطور الداعم يجهّز الرطوبة قبل الحالة بأسبوع تقريبًا، والمطر يحتاج معه أخدودًا.</p>`;
    return `<h3>الحكم المداري</h3><p class="osc-chip ${cls === "sup" ? "on" : "off"}">${chip}</p>` + r;
  }

  // «شريط المسار»: the strip + one Arabic line (where the core is, where it goes, when support comes)
  function tvStrip() {
    const T = (M.st || {}).tv, c = $("tvStripCard");
    if (!c) return;
    c.hidden = !(T && T.obs && T.obs.length);
    if (c.hidden) return;
    $("tvStrip").innerHTML = OSC.stripChart(T);
    const v = T.verdict || {}, o = T.obs[T.obs.length-1], ref = T.obs[T.obs.length-6], dd = (x) => fmtDMo.format(dOf(x));
    // the same areas as the card's «حركة القلب» row
    const reg = (l) => { l = ((l % 360) + 360) % 360; return l >= 300 ? "الأمريكتين" : l < 45 ? "شرق أفريقيا" : l < 100 ? "المحيط الهندي" : l < 150 ? "القارة البحرية" : l < 210 ? "غرب الهادئ" : "وسط الهادئ"; };
    let t;
    const K = v.core;
    if (K) {   // same wording as the card's «حركة القلب» row (core tracker)
      const at = K.lon > 180 ? `${num(Math.round(360 - K.lon))}° غربًا` : `${num(Math.round(K.lon))}° شرقًا`;
      const sp = K.spd != null ? num(Math.round(Math.abs(K.spd))) : "";
      t = `القلب عند ${at} في ${reg(K.lon)} ` + (K.dir === "east" ? `ويتقدم شرقًا بنحو ${sp} م/ث` : K.dir === "west" ? `ويتراجع غربًا بنحو ${sp} م/ث`
          : K.dir === "stall" ? "ومتعثر في مكانه" : "وقد تشكّل هناك قبل أيام قليلة");
    } else if (o.amp < 1) t = "التذبذب ضعيف الآن بلا قلب واضح";
    else {
      const dl = ref ? ((o.env - ref.env + 540) % 360) - 180 : 0;
      t = `القلب فوق ${reg(o.env)} ${dl > 5 ? "ويتقدم شرقًا" : dl < -5 ? "ويتراجع غربًا" : "شبه ثابت"}`;
    }
    if (v.now === "sup") t += v.until ? `، والدعم مستمر حتى نحو ${dd(v.until)}` : "، والدعم مستمر";
    else {
      if (v.change_to === "weak" && v.change) t += `، ويضعف نحو ${dd(v.change)}`;
      if (v.ret) {
        const f = (T.fc || []).find((x) => x.d === v.ret);
        t += `، ثم ${f && f.amp >= 1 ? `يظهر الدعم فوق ${reg(f.env)}` : "يعود الدعم"} نحو ${dd(v.ret)} (ثقة ${v.ret_conf || "منخفضة"})`;
      } else t += "، ولا عودة للدعم في مدى التوقع الموثوق";
    }
    $("tvStripLine").textContent = t + ".";
  }

  function mjoPhase() {
    // the phase chart IS the doctor's wheel (Fahad 11 Dec 2026 chose «عجلة مؤشر الدكتور» as the one reference)
    const Wh = ((M.st || {}).lowwarm || {}).pool && M.st.lowwarm.pool.wheel;
    if (Wh && Wh.obs && Wh.obs.length) {
      // the forecast walks day by day (Fahad 11 Dec 2026: «مؤشر يشغل توقعات mjo لخريطة التذبذب تمشي بالايام»)
      const FC = (Wh.fc || []).slice(0, 15), r = $("phDay");
      const draw = () => {
        const k = Math.min(+r.value || 0, FC.length), p = k ? FC[k - 1] : Wh.obs[Wh.obs.length - 1];
        $("mjoPhase").innerHTML = OSC.phaseChart({ rmm_obs: Wh.obs, rmm_fc: FC.slice(0, k), tv: true, supArc: [[90, 225]], supP: [7, 8, 1] });
        $("phDayLabel").textContent = `${k ? "توقع" : "آخر رصد،"} ${dayLab(p.d)}`;
        hovMark(p.d);
        const c = wheelCls(p);
        $("phDayLine").hidden = true;   // the verdict box under the chart says it (16 Dec 2026)
        $("phDayLine").textContent = `${k ? "في هذا اليوم من التوقع" : "اليوم"}: ` + (c === "weak" ? `التذبذب ضعيف (السعة ${num(p.amp, 2)})، لا طور مؤثر`
          : `الطور ${num(p.phase)} فوق ${AR_AREA[p.phase]} (القطاع ${SEC_AR[secP(p)]}) بسعة ${num(p.amp, 2)}، ${c === "sup" ? "داعم" : c === "sup6" ? "تمهيد ودعم ضعيف" : c === "supr" ? "كابح" : "انتقالي"}`)
          + (k <= 7 ? "، والثقة عالية" : k <= 12 ? "، والثقة متوسطة" : "، والثقة منخفضة") + ".";
      };
      $("phTime").hidden = !FC.length;
      r.max = FC.length;
      // opens on today: the last observed day is yesterday, and the Hovmoller under it starts today (30 Dec 2026)
      if (!mjoPhase.init) { mjoPhase.init = true; r.value = FC.findIndex((p) => p.d === todayISO()) + 1; r.oninput = draw; }
      r._tOf = (i) => { const p = i ? FC[i - 1] : Wh.obs[Wh.obs.length - 1]; return p && p.d + "T12"; };
      draw();
      const o = Wh.obs[Wh.obs.length - 1], c = $("mjoPhaseChip"), k = wheelCls(o);
      if (c) { c.hidden = false; c.textContent = `الطور ${num(o.phase)} · السعة ${num(o.amp, 2)} · ${k === "weak" ? "ضعيف" : k === "sup" ? "داعم" : k === "sup6" ? "دعم ضعيف" : k === "supr" ? "كابح" : "انتقالي"} · القطاع ${SEC_AR[secP(o)]}`; c.className = "osc-chip " + (k === "sup" ? "on" : "off"); }
      if ($("poolWheelBox")) $("poolWheelBox").dataset.moved = "1";
      return;
    }
    const st0 = M.st, T = st0.tv;
    const st = T && T.obs && T.obs.length ? { rmm_obs: T.obs, rmm_fc: (T.fc || []).slice(0, 15), tv: true } : st0, obs = st.rmm_obs || [];
    $("mjoPhase").innerHTML = obs.length ? OSC.phaseChart(st) : "";
    const o = obs[obs.length - 1], c = $("mjoPhaseChip");
    if (c) {
      c.hidden = !o;
      if (o) { c.textContent = `الطور ${num(o.phase)} · السعة ${num(o.amp, 2)} · ${o.amp < 1 ? "ضعيف" : "نشط"}`; c.className = "osc-chip " + (o.amp >= 1 && (st.tv ? [7, 8, 1] : [7, 8, 1, 2]).includes(o.phase) ? "on" : "off"); }
    }
  }

  // Arabia's precipitable water, moved from the warm-event card to «الرطوبة» under the table (Fahad, 20 Nov 2026)
  function pwMapCard() {
    const st = M.st, days = st.days || [];
    const show = (k) => {
      const url = `${CL}fig/pw_${String(k).padStart(2, "0")}.png?v=${encodeURIComponent(st.updated)}`;
      $("pwFig").src = url; $("pwFigLink").href = url;
      $("pwDayLabel").textContent = days[k] ? dayLab(days[k]) : "";
      const lg = (st.figs || {}).pw;
      if (!lg) { $("pwLegend").innerHTML = ""; return; }
      const grad = lg.stops.map((x) => `${x.c} ${(x.p * 100).toFixed(1)}%`).join(", ");
      $("pwLegend").innerHTML = legendHTML(lg);
    };
    $("pwDay").max = Math.max(0, days.length - 1);
    if (!pwMapCard.done) { $("pwDay").value = todayIdx(days); pwMapCard.done = true; }
    $("pwDay").oninput = (e) => show(+e.target.value);
    $("pwDay")._tOf = (i) => days[i] && days[i] + "T15";
    show(+$("pwDay").value || 0);
  }

  // the day and date written over every map that has a day slider, kept in step with the slider and the play button
  // (Fahad, 20 Nov 2026: «أي خريطة فيها تشغيل أيام في اعلى الصورة اكتب التاريخ واليوم»)
  // the title box over each day-slider map (Fahad, 20 Nov 2026: «التواريخ في الخرائط والأيام مع شرح بسيط أبيها
  // بالطريقة ذي»): 20 Nov morning: not over the map but a strip above it, like the drawn convection map (title with the day and
  // date, then one short line); it follows the slider and the play button. Maps that draw their own title are left alone.
  // the river and its storms from the German or the European model, one choice for both maps (Fahad, 22 Dec 2026: «إضافة
  // الأوروبي بجانبها للمقارنة بينهما»): st.river (ICON) and st.river_ec (ECMWF, the same pictures named ec…)
  const RIV_EC = () => !!(M.rivEc && M.st && M.st.river_ec);
  const RIV = () => (RIV_EC() ? M.st.river_ec : (M.st || {}).river);
  const RIV_OTHER = () => (!M.st || !M.st.river_ec ? null : RIV_EC() ? { n: "الألماني", R: M.st.river } : { n: "الأوروبي", R: M.st.river_ec });
  const RIV_PRE = () => (RIV_EC() ? "ec" : "");
  const rivSwitch = () => `<span class="mdl-sw" role="group" aria-label="النموذج">${[["", "الألماني"], ["1", "الأوروبي"]].map(([v, t]) =>
    `<button type="button" data-ec="${v}" class="${!!v === RIV_EC() ? "on" : ""}" aria-pressed="${!!v === RIV_EC()}">${t}</button>`).join("")}</span>`;
  // the other model at the same moment: both cards are redrawn and their sliders go back to the time they showed
  function rivPick(ec) {
    if (!!ec === RIV_EC()) return;
    plStop();
    const sl = ["rivDay", "rstDay"].map((id) => { const o = $(id); return [o, o && o._tOf ? o._tOf(+o.value) : null]; });
    M.rivEc = !!ec;
    rivCard(); rstCard();
    TBUS.busy = true;
    try {
      for (const [o, t] of sl) {
        if (!o || !o._tOf || !t) continue;
        const i = tbusNearest(o, t);
        o.value = i >= 0 ? i : o.max;
        o.dispatchEvent(new Event("input", { bubbles: true }));
      }
    } finally { TBUS.busy = false; }
  }
  $("p-mjo").addEventListener("click", (e) => { const b = e.target.closest(".mdl-sw button"); if (b) rivPick(b.dataset.ec); });
  const RIV_MODEL = () => { const m = M.st && RIV() && RIV().model; return m === "gfs" ? "النموذج الأمريكي" : /^icon/.test(m || "") ? "النموذج الألماني" : "النموذج الأوروبي"; };
  // the Red Sea maps are GFS alone again (Fahad, 22 Dec 2026); rows of 19-22 Dec carry wind: "icon"
  const RS_SRC = (r) => r && r.wind === "icon"
    ? `الرياح فيها من النموذج الألماني والطاقة من ${r.src === "gfs" ? "الأمريكي" : "الأوروبي"}`
    : `من ${r && r.src === "gfs" ? "النموذج الأمريكي" : "النموذج الأوروبي"}`;
  const MAP_BOX = {
    twDayLabel: () => ["عائلة روسبي عند ٢٠٠ هكتوباسكال — النموذج الأمريكي", "المرجاني فوق المملكة يدعم الأمطار، والفيروزي يكبتها"],
    keDayLabel: () => ["موجات كلفن عند ٢٠٠ هكتوباسكال — النموذج الأمريكي", "المرجاني فوق المملكة يدعم الأمطار، والفيروزي يكبتها"],
    beltDayLabel: () => ["اللوحة الاستوائية الشاملة — النموذج الأمريكي", "حول الأرض من ٣٥ جنوبًا إلى ٣٥ شمالًا، والخطوط مراكز الموجات"],
    mjofDayLabel: () => [($("mjofLayer").querySelector(".on") || {}).dataset?.l === "mjop"
      ? "الأمطار المرتبطة بالتذبذب — النموذج الأمريكي" : "مكوّن التذبذب المعزول عند ٨٠٠ هكتوباسكال — النموذج الأمريكي",
      "المرجاني يدعم الأمطار والفيروزي يكبتها، فانظر إلى لون المملكة"],
    waveDayLabel: () => ["موجات روسبي عند ٥٠٠ هكتوباسكال — النموذج الأمريكي", "الفيروزي أخدود منخفض والمرجاني مرتفع، والأسهم اتجاه الرياح"],
    // the river and its storm chance follow the model named in mjo.json (Fahad, 19 Dec 2026: rivers from ICON alone)
    rivDayLabel: () => [`النهر الجوي — ${RIV_MODEL()}`, ""],
    mixDayLabel: () => ["اجتماع عناصر المطر — النموذج الأوروبي", ""],
    meetDayLabel: () => ["لقاء الأخدود بالرطوبة — النموذج الأوروبي", ""],
    airDayLabel: () => ["حركة الهواء — النموذج الأوروبي", ""],
    rstDayLabel: () => [`العواصف الرعدية على مسار النهر — ${RIV_MODEL()}`, ""],
    pwDayLabel: () => [`رطوبة الجزيرة العربية — النموذج ${M.st && M.st.pw_model === "ecmwf" ? "الأوروبي" : "الأمريكي"}`, "الماء القابل للهطول نسبة إلى معدله: الأخضر والأزرق أرطب من المعتاد"],
  };
  function dayBadges() {
    document.querySelectorAll('#p-mjo span[id$="DayLabel"]').forEach((lab) => {
      const spec = MAP_BOX[lab.id];
      const card = lab.closest(".card");
      if (!spec || !card || card.dataset.badge) return;
      let fig = card.querySelector(".figwrap, #beltPanels");
      if (!fig) return;
      card.dataset.badge = "1";
      const b = document.createElement("div");
      b.className = "map-head";
      b.dir = "rtl";
      fig.parentNode.insertBefore(b, fig);
      const put = () => {
        const t = (lab.textContent || "").trim();
        const sp = spec();
        b.hidden = !t || !sp;
        if (b.hidden) { lab.style.display = ""; return; }
        // only what the card does not already say (Fahad, 20 Nov 2026: «لا تعيد تكرار ما هو موجود»): the card keeps
        // its title and legend, the strip gives the day, the date and the model
        const mdl = (sp[0].split(" — ")[1] || "").trim();
        const sw = (lab.id === "rivDayLabel" || lab.id === "rstDayLabel") && M.st && M.st.river_ec;
        b.classList.toggle("has-sw", !!sw);
        b.innerHTML = `<b>${t}</b>${mdl ? `<small${sw ? " hidden" : ""}>${mdl}</small>` : ""}${sw ? rivSwitch() : ""}`;
        lab.style.display = "none";      // the strip above the map says it: no second copy under the slider
      };
      new MutationObserver(put).observe(lab, { childList: true, characterData: true, subtree: true });
      card.addEventListener("click", () => setTimeout(put, 50));
      put();
      lab._badge = put;
    });
  }

  // tap any map of the page for its latitude and longitude (Fahad, 20 Nov 2026: «واي خريطة اضغط على اي جزء منها يظهر
  // لي خطوط الطول والعرض»): mjo.json "geo" gives each picture's map panels (figure fractions + lon/lat extent); the
  // Kingdom maps keep their own tap (.ksa-map). A tap shows a pin and a box under the map with a copy button and a link
  // to the full picture.
  function geoTapSetup() {
    if (geoTapSetup.done) return;
    geoTapSetup.done = true;
    $("p-mjo").addEventListener("click", (ev) => {
      const img = ev.target.closest("img");
      if (!img || img.closest(".ksa-map")) return;
      const G = Object.assign({}, (M.st && M.st.geo) || {});
      const RX = M.st && M.st.rsflow && M.st.rsflow.extent;   // the Red Sea flow map fills its picture edge to edge
      if (RX && !G["rsf.png"]) G["rsf.png"] = [[0, 1, 0, 1, RX[0], RX[1], RX[2], RX[3]]];
      const file = ((img.currentSrc || img.src || "").split("?")[0].split("/").pop() || "").replace(/^ec(?=r(iv|sa|st|sth)_)/, "");
      const pans = G[file.replace(/^waveh(?=_)/, "wave").replace(/(_\d+)+(?=\.(png|webp)$)/, "").replace(/\.webp$/, ".png")];   // the 3-hourly frames too
      if (!pans) return;
      const r = img.getBoundingClientRect();
      const fx = (ev.clientX - r.left) / r.width, fy = 1 - (ev.clientY - r.top) / r.height;
      const p = pans.find((q) => fx >= q[0] && fx <= q[1] && fy >= q[2] && fy <= q[3]);
      const a = img.closest("a");
      if (a) ev.preventDefault();
      const card = img.closest(".card");
      if (!card) return;
      let box = card.querySelector(".geo-coord");
      if (!box) {
        box = document.createElement("div");
        box.className = "ksa-coord geo-coord";
        const anchor = card.querySelector(".mjo-time") || card.lastElementChild;
        card.insertBefore(box, anchor);
      }
      let pin = card.querySelector(".geo-pin");
      if (!p) { box.hidden = true; if (pin) pin.hidden = true; return; }
      let lon = p[4] + (fx - p[0]) / (p[1] - p[0]) * (p[5] - p[4]);
      const lat = p[6] + (fy - p[2]) / (p[3] - p[2]) * (p[7] - p[6]);
      lon = ((lon + 540) % 360) - 180;
      const ns = lat >= 0 ? "شمالًا" : "جنوبًا", ew = lon >= 0 ? "شرقًا" : "غربًا";
      const txt = `${lat.toFixed(4)}, ${lon.toFixed(4)}`;
      box.hidden = false;
      box.innerHTML = `<span>خط العرض <b>${AR_DIG(Math.abs(lat).toFixed(2))}</b> ${ns}، خط الطول <b>${AR_DIG(Math.abs(lon).toFixed(2))}</b> ${ew}`
        + (a ? ` · <a href="${a.href}" target="_blank" rel="noopener">الصورة كاملة</a>` : "") + `</span><button type="button">نسخ</button>`;
      box.querySelector("button").onclick = async (e2) => {
        try { await navigator.clipboard.writeText(txt); e2.target.textContent = "نُسخت"; } catch (_) { e2.target.textContent = "تعذّر النسخ"; }
        setTimeout(() => { e2.target.textContent = "نسخ"; }, 1500);
      };
      // the pin, on the picture's own box (it scrolls with a wide map)
      const host = img.parentElement;
      if (getComputedStyle(host).position === "static") host.style.position = "relative";
      if (!pin || pin.parentElement !== host) {
        if (pin) pin.remove();
        pin = document.createElement("i");
        pin.className = "ksa-pin geo-pin";
        host.appendChild(pin);
      }
      const hr = host.getBoundingClientRect();
      pin.hidden = false;
      pin.style.left = (ev.clientX - hr.left) + "px";
      pin.style.top = (ev.clientY - hr.top) + "px";
    });
  }

  function mjoMap() {
    if (!M.st) return;
    if (!M.bound) {
      M.bound = true;
      document.querySelectorAll("#mjoLayer button").forEach((b) => b.onclick = () => {
        document.querySelectorAll("#mjoLayer button").forEach((x) => x.classList.toggle("on", x === b));
        M.layer = b.dataset.l; mjoShow();
      });
      $("mjoDay").oninput = (e) => { M.day = +e.target.value; mjoShow(); };
    }
    $("mjoDay").max = (M.st.days || []).length - 1;
    if (!M.dayInit) { M.dayInit = true; M.day = todayIdx(M.st.days); $("mjoDay").value = M.day; }
    mjoShow();
  }

  // the Kingdom maps (Fahad, 17 Nov 2026): humidity at 700 and 500 hPa, where the surface winds meet with the surface
  // lows, and the 500 hPa temperature; GFS alone, 12 UTC (3 PM Makkah) of each day
  const KSA_HINT = {
    krh7: "الرطوبة النسبية عند ٧٠٠ هكتوباسكال (نحو ٣ كم فوق سطح البحر) من توقع جي إف إس. الفيروزي رطوبة تكفي لنمو السحب الركامية (٦٠٪ فأكثر)، والرملي هواء جاف يُضعف السحب أثناء نموها، والأعمدة تحت الخريطة الرطوبة فوق المدن. الخطوط عند ٥٠ و٧٠ و٩٠٪.",
    krh5: "الرطوبة النسبية عند ٥٠٠ هكتوباسكال (نحو ٥٫٥ كم). رطوبة هذه الطبقة تسمح للسحاب بالنمو إلى ارتفاع كبير، وتُظهر السحب المتوسطة والعالية التي تصحب الأخاديد والمنخفضات. الخطوط عند ٥٠ و٧٠ و٩٠٪.",
    kconv: "الألوان مواضع تصادم الرياح السطحية (تقارب الرياح عند ١٠ أمتار بعد تنعيم نحو ٤٠ كم)، وفيها يُدفع الهواء إلى الصعود. الخطوط البيضاء اتجاه الرياح، والخطوط الداكنة الضغط عند سطح البحر كل هكتوباسكالين. «منخفض» تحيط به خطوط ضغط مغلقة، و«منخفض ضعيف» أقل من ذلك. لا يُعلَّم منخفض فوق أرض أعلى من ١٠٠٠ متر، لأن الضغط هناك محسوب لا مقاس. الخط الأزرق المتقطع أخدود البحر الأحمر: لسان الضغط المنخفض الممتد من السودان وجنوب البحر شمالًا، يحمل الرطوبة الجنوبية نحو جدة ومكة، والمثلث آخر امتداده. يُحكم عليه بمتوسط ضغط الثالثة عصرًا والثالثة فجرًا، لأن حرارة العصر تخفض الضغط فوق اليابسة فتخفيه.",
    kt5: "درجة الحرارة عند ٥٠٠ هكتوباسكال (نحو ٥٫٥ كم). البرودة في الأعلى (الفيروزي) مع دفء السطح تزيد عدم الاستقرار، والدفء (المرجاني) يكبح نمو السحب. الخطوط كل درجتين، والأعمدة تحت الخريطة الحرارة فوق المدن.",
  };
  // names over the Kingdom maps, written by the page at a constant small size (Fahad, 18 Nov 2026: the names drawn in the
  // pictures grew big and heavy when zoomed, and some sat away from their dots). [name, lat, lon, side, tier]; tier 2
  // shows from zoom 1.5, tier 3 from zoom 2. Seas and countries are faint and dotless.
  const KMAP_NAMES = [
    ["الرياض", 24.71, 46.68, "n", 1], ["جدة", 21.54, 39.17, "w", 1], ["مكة", 21.42, 39.83, "n", 1], ["المدينة", 24.47, 39.61, "n", 1],
    ["الدمام", 26.43, 50.10, "w", 1], ["أبها", 18.22, 42.50, "e", 1], ["جازان", 16.89, 42.55, "w", 1], ["تبوك", 28.38, 36.57, "n", 1],
    ["حائل", 27.52, 41.69, "n", 1], ["سكاكا", 29.97, 40.21, "n", 1],
    ["الطائف", 21.27, 40.42, "e", 2], ["بريدة", 26.33, 43.97, "n", 2], ["نجران", 17.49, 44.13, "e", 2], ["الباحة", 20.01, 41.47, "e", 2],
    ["ينبع", 24.09, 38.06, "w", 2], ["الأحساء", 25.38, 49.59, "s", 2], ["وادي الدواسر", 20.47, 44.78, "e", 2], ["عرعر", 30.98, 41.04, "n", 2],
    ["القنفذة", 19.13, 41.08, "w", 3], ["الليث", 20.15, 40.27, "w", 3], ["رابغ", 22.80, 39.03, "w", 3], ["العلا", 26.60, 37.92, "e", 3],
    ["الوجه", 26.23, 36.47, "w", 3], ["أملج", 25.05, 37.27, "w", 3], ["بيشة", 19.98, 42.60, "e", 3], ["شرورة", 17.47, 47.11, "n", 3],
    ["الخرج", 24.15, 47.30, "s", 3], ["الدوادمي", 24.50, 44.39, "n", 3], ["حفر الباطن", 28.43, 45.97, "n", 3], ["الجبيل", 27.00, 49.66, "w", 3],
    ["القريات", 31.33, 37.34, "n", 3], ["خميس مشيط", 18.30, 42.73, "s", 3],
    ["البحر الأحمر", 19.6, 38.5, "c", 0], ["الخليج العربي", 27.3, 51.4, "c", 0], ["اليمن", 15.6, 46.5, "c", 0], ["السودان", 16.5, 34.6, "c", 0],
    ["العراق", 32.4, 44.2, "c", 0], ["الأردن", 31.0, 36.4, "c", 0], ["الإمارات", 23.5, 54.3, "c", 0], ["إيران", 31.5, 53.0, "c", 0],
  ];
  function kmapNames(inner, ext) {
    if (inner.querySelector(".kmap-names")) return;
    const [w, e, s, n] = ext, box = document.createElement("div"); box.className = "kmap-names";
    for (const [name, lat, lon, side, tier] of KMAP_NAMES) {
      if (lon < w || lon > e || lat < s || lat > n) continue;
      const el = document.createElement("span");
      el.className = `kn kn-${side} t${tier}`; el.style.left = ((lon - w) / (e - w) * 100).toFixed(3) + "%"; el.style.top = ((n - lat) / (n - s) * 100).toFixed(3) + "%";
      el.innerHTML = (side === "c" ? "" : "<i></i>") + `<b>${name}</b>`;
      box.appendChild(el);
    }
    inner.appendChild(box); inner.dataset.z = 0;
  }
  // zoom buttons, and the coordinates of a tapped point (Fahad, 17 Nov 2026). The map is a plain latitude-longitude
  // picture of the extent [west, east, south, north], edge to edge, so a point's place in the picture gives its position.
  const AR_DIG = (t) => String(t).replace(/\d/g, (c) => "٠١٢٣٤٥٦٧٨٩"[c]).replace(".", "٫");
  // the Kingdom maps come from ECMWF since 19 Nov 2026 (Fahad), drawn in the card style: names, title, explanation and
  // legend are inside the picture, so the page adds no names or legend of its own over them (model set in mjo.json)
  const MODEL_AR = (m) => m === "gfs" ? "النموذج الأمريكي" : /^icon/.test(m || "") ? "النموذج الألماني" : "النموذج الأوروبي";
  const CARDED = (o) => !!(o && o.model);
  const fixModel = (t, o) => !CARDED(o) ? t : t.replace(/توقع جي إف إس|النموذج الأمريكي/g, MODEL_AR(o.model));
  // Skew-T of a tapped point at the hour the map shows, GFS and ECMWF (Fahad, 28 Nov 2026; model/sounding.js, loaded
  // on the first tap). SND_AT[card]() gives the card's {d, h}; every card's show() calls sndRefresh so the reading
  // follows the map's hour.
  const SND_AT = {}, SND_PT = {};
  function sndLoad() {
    if (window.SKEWT) return Promise.resolve();
    return sndLoad.p || (sndLoad.p = new Promise((ok, no) => { const sc = document.createElement("script"); sc.src = "sounding.js?v=20261202pc1"; sc.onload = ok; sc.onerror = no; document.head.append(sc); }));
  }
  function sndBox(card) {
    let b = $(card + "Snd");
    if (!b) {
      b = document.createElement("div"); b.id = card + "Snd"; b.className = "snd"; b.hidden = true;
      const a = $(card + "Coord") || $(card + "Fig").closest(".figwrap, .ksa-map"); a.after(b);
    }
    return b;
  }
  function sndTap(card, lat, lon) { SND_PT[card] = [lat, lon]; sndRefresh(card); }
  function sndRefresh(card) {
    const pt = SND_PT[card], at = SND_AT[card] && SND_AT[card]();
    if (!pt || !at || !at.d) return;
    sndLoad().then(() => window.SKEWT.show(sndBox(card), pt[0], pt[1], at)).catch(() => {});
  }
  function ksaZoomSetup(ext) {
    if (ksaZoomSetup.done) { ksaZoomSetup.ext = ext; return; }
    ksaZoomSetup.done = true; ksaZoomSetup.ext = ext;
    const LV = [1, 1.5, 2, 3];
    let z = 0, pt = null;
    const sc = $("ksaScroll"), inner = $("ksaInner"), img = $("ksaFig");
    const zoom = (d) => {
      const nz = Math.max(0, Math.min(LV.length - 1, z + d)); if (nz === z) return;
      const cx = (sc.scrollLeft + sc.clientWidth / 2) / sc.scrollWidth, cy = (sc.scrollTop + sc.clientHeight / 2) / sc.scrollHeight;
      // the box keeps the map's height at zoom 1, so a zoomed map scrolls both ways inside it
      if (z === 0) sc.style.height = sc.clientHeight + "px";
      z = nz; inner.style.width = LV[z] * 100 + "%"; inner.dataset.z = z;
      if (z === 0) sc.style.height = "";
      // keep the tapped point (or the middle) in view
      const fx = pt ? pt[0] : cx, fy = pt ? pt[1] : cy;
      sc.scrollLeft = fx * sc.scrollWidth - sc.clientWidth / 2; sc.scrollTop = fy * sc.scrollHeight - sc.clientHeight / 2;
      $("ksaIn").disabled = z === LV.length - 1; $("ksaOut").disabled = z === 0;
    };
    $("ksaIn").onclick = () => zoom(1); $("ksaOut").onclick = () => zoom(-1);
    img.addEventListener("click", (ev) => {
      const r = img.getBoundingClientRect(), fx = (ev.clientX - r.left) / r.width, fy = (ev.clientY - r.top) / r.height;
      if (fx < 0 || fx > 1 || fy < 0 || fy > 1) return;
      pt = [fx, fy];
      const pin = $("ksaPin"); pin.hidden = false; pin.style.left = fx * 100 + "%"; pin.style.top = fy * 100 + "%";
      ksaZoomSetup.pt = pt; ksaTapText();
    });
  }
  // a value of the 0.5 deg grids (ksa_vals.bin, ksa_wind.bin) at a point, bilinear
  function kGridAt(G, D, k, c, lat, lon) {
    if (!G || !D) return null;
    const fy = (G.lat0 - lat) / G.d, fx = (lon - G.lon0) / G.d, nc = G.order.length;
    if (fy < 0 || fx < 0 || fy > G.ny - 1 || fx > G.nx - 1) return null;
    const j = Math.min(G.ny - 2, Math.floor(fy)), i = Math.min(G.nx - 2, Math.floor(fx)), ty = fy - j, tx = fx - i;
    const at = (jj, ii) => D[((k * nc + c) * G.ny + jj) * G.nx + ii] * G.scale;
    return (at(j, i) * (1 - tx) + at(j, i + 1) * tx) * (1 - ty) + (at(j + 1, i) * (1 - tx) + at(j + 1, i + 1) * tx) * ty;
  }
  // our map identity (17 Dec 2026): the map panel sits inside the picture under the header strip; box = [x0, x1, y0, y1]
  // of the panel (fractions, y from the bottom). A tap outside the panel (header, key, bars) reads nothing.
  function picToMap(box, ext, fx, fy) {
    const [w, e, s, n] = ext;
    if (!box) return { lon: w + fx * (e - w), lat: n - fy * (n - s) };
    const mx = (fx - box[0]) / (box[1] - box[0]), my = (1 - fy - box[2]) / (box[3] - box[2]);
    if (mx < 0 || mx > 1 || my < 0 || my > 1) return null;
    return { lon: w + mx * (e - w), lat: s + my * (n - s) };
  }
  function ksaTapText() {
    const pt = ksaZoomSetup.pt; if (!pt) return;
    const g_ = picToMap(((M.st.ksa || {}).box || {})[M.ksaLayer || "krh7"], ksaZoomSetup.ext, pt[0], pt[1]);
    if (!g_) { $("ksaCoord").hidden = true; return; }
    const lon = g_.lon, lat = g_.lat;
    const K = M.st.ksa, kh = ksaCard.at ? ksaCard.at() : { k: +$("ksaDay").value || 0, h: 15 }, k = kh.k, G = K && K.vals;
    // the tap values are the day's 3 PM fields: shown only on 3 PM frames (hourly frames carry no values file)
    const v = (key) => G && kh.h === 15 ? kGridAt(G, KSAV.data, k, G.order.indexOf(key), lat, lon) : null;
    const rh7 = v("rh7"), rh5 = v("rh5"), t5 = v("t5");
    SND_AT.ksa = () => ({ d: K.days[k], h: kh.h }); sndTap("ksa", lat, lon);
    const pc = (x) => AR_DIG(Math.round(Math.max(0, Math.min(100, x)))) + "٪";
    const vals = rh7 == null ? "" : `<div>الرطوبة: <b>${pc(rh7)}</b> عند ٧٠٠، و<b>${pc(rh5)}</b> عند ٥٠٠</div>
      <div>الحرارة عند ٥٠٠: <b>${t5 < 0 ? "−" : ""}${AR_DIG(Math.abs(Math.round(t5)))}° م</b></div>`;
    const txt = `${lat.toFixed(4)}, ${lon.toFixed(4)}`, box = $("ksaCoord"); box.hidden = false;
    box.innerHTML = `<span><div>خط العرض <b>${AR_DIG(lat.toFixed(2))}</b> شمالًا، خط الطول <b>${AR_DIG(lon.toFixed(2))}</b> شرقًا</div>${vals}</span><button type="button">نسخ</button>`;
    box.querySelector("button").onclick = async (e2) => {
      try { await navigator.clipboard.writeText(txt); e2.target.textContent = "نُسخت"; } catch (_) { e2.target.textContent = "تعذّر النسخ"; }
      setTimeout(() => { e2.target.textContent = "نسخ"; }, 1500);
    };
  }
  const KSAV = { data: null, v: null };
  function ksaCard() {
    const st = M.st, K = st.ksa;
    $("ksaCard").hidden = !(K && K.days && K.days.length);
    if ($("ksaCard").hidden) return;
    let lay = M.ksaLayer || "krh7";
    // every 3 hours, day and night (Fahad, 28 Nov 2026: «حتى هذه انقلها بالساعات»): ECMWF frames <kind>h_KK_HH.webp
    // (ksa.hourly), only at the steps the run has (3-hourly to 6 days, then 3 AM, 9 AM, 3 PM, 9 PM)
    const KF = [];
    // hours that carry this layer only: the 2 m temperature (ICON) has hours of its own after day 6 (22 Dec 2026)
    (K.hrs || []).forEach((hs, k) => (hs || []).forEach((o) => { if (!o.t || o.t[lay] != null || o.t.krh7 != null) KF.push({ k, h: o.h, o }); }));
    M.ksaMode = KF.length ? "h" : "d";   // hourly only (Fahad, 28 Nov 2026); the 3 PM button is gone
    const hm = () => M.ksaMode === "h" && KF.length > 0;
    ksaCard.at = () => { if (hm()) { const f = KF[+$("ksaDay").value] || KF[0]; return { k: f.k, h: f.h }; } return { k: +$("ksaDay").value || 0, h: 15 }; };
    const place = (k, prevH) => {
      if (hm()) {
        $("ksaDay").max = KF.length - 1;
        let i = KF.findIndex((f) => f.k === k);
        if (i < 0) i = Math.max(0, KF.findIndex((f) => f.k >= k));
        else if (prevH != null) { const j = KF.findIndex((f) => f.k === k && f.h === prevH); if (j >= 0) i = j; }
        else if (K.days[k] === todayISO()) {
          const H = new Date(Date.now() + 3 * 3600e3).getUTCHours();
          while (KF[i + 1] && KF[i + 1].k === k && KF[i + 1].h <= H) i++;
        }
        $("ksaDay").value = i;
      } else { $("ksaDay").max = Math.max(0, K.days.length - 1); $("ksaDay").value = k; }
    };
    $("ksaMode").hidden = true;
    document.querySelectorAll("#ksaMode button").forEach((b) => {
      b.classList.toggle("on", b.dataset.m === M.ksaMode);
      b.onclick = () => {
        if (b.dataset.m === M.ksaMode) return;
        plStop();
        const cur = ksaCard.at();
        M.ksaMode = b.dataset.m;
        document.querySelectorAll("#ksaMode button").forEach((x) => x.classList.toggle("on", x === b));
        place(cur.k, cur.h); show();
      };
    });
    const show = () => {
      const at = ksaCard.at(), k = at.k, kk = String(k).padStart(2, "0"), fr = hm() ? KF[+$("ksaDay").value] || KF[0] : null;
      const hp = (n) => String(n).padStart(2, "0");
      const url = fr ? `${CL}fig/${lay}h_${kk}_${hp(fr.h)}.webp?v=${encodeURIComponent(st.updated)}` : `${CL}fig/${lay}_${kk}.png?v=${encodeURIComponent(st.updated)}`;
      $("ksaFig").src = url;
      if (fr && KF[+$("ksaDay").value + 1]) { const n = KF[+$("ksaDay").value + 1], im = new Image(); im.src = `${CL}fig/${lay}h_${hp(n.k)}_${hp(n.h)}.webp?v=${encodeURIComponent(st.updated)}`; }
      const d = K.days[k];
      $("ksaDayLabel").textContent = d ? dayLab(d) + (fr ? `، ${fr.h === 0 ? "" : "الساعة "}${HR_LAB[fr.h]}` : "، الساعة ٣ عصرًا") : "";
      $("ksaLegend").innerHTML = st.figs && st.figs[lay] && !CARDED(K) ? legendHTML(st.figs[lay]) : "";
      $("ksaLegend").hidden = CARDED(K);
      $("ksaHint").textContent = fixModel(KSA_HINT[lay], K).replace("الساعة ٣ عصرًا", "الساعة المعروضة") + (fr ? " كل ٣ ساعات من النموذج الأوروبي، وبعد اليوم السادس كل ٦ ساعات كما يصدرها النموذج؛ اضغط ▶ لتتحرك الخريطة. والمنخفضات وأخدود البحر الأحمر تحتها قراءة اليوم." : "") + " كبّر الخريطة أو صغّرها بالزرين واسحبها، والمس أي موضع لترى إحداثياته والرطوبة والحرارة فيه.";
      ksaTapText();
      const box = $("ksaLow");
      // the surface-wind tab moved to the Taif collision card (Fahad, 17 Nov 2026); the Red Sea trough and the
      // surface lows stay under every layer
      box.hidden = false;
      {
        const L = K.lows[k], R = (K.rst || [])[k];
        const rs = R == null ? "" : R ? `<div><b>أخدود البحر الأحمر</b> يمتد شمالًا حتى ${R.reach}.</div>`
          : `<div>لا يمتد أخدود البحر الأحمر شمالًا في هذا اليوم.</div>`;
        const hl = fr && fr.o.t && fr.o.t[lay] ? `<div><b>في هذه الساعة${d && d > todayISO() ? " (توقع)" : ""}: ${fr.o.t[lay]}.</b></div>` : "";
        box.innerHTML = hl + rs + (L == null ? "<div>تحديد المنخفضات غير متاح لهذا اليوم.</div>"
          : !L.length ? "<div>لا يوجد منخفض سطحي مغلق فوق البحر الأحمر أو اليابسة في هذا اليوم.</div>"
          : L.map((x) => `<div><b>${x.closed ? "منخفض سطحي" : "منخفض سطحي ضعيف"}</b> ${x.where} (${String(x.p).replace(/\d/g, (c) => "٠١٢٣٤٥٦٧٨٩"[c])} هكتوباسكال)</div>`).join(""));
      }
    };
    document.querySelectorAll("#ksaLayer button").forEach((b) => b.onclick = () => {
      document.querySelectorAll("#ksaLayer button").forEach((x) => x.classList.toggle("on", x === b));
      lay = M.ksaLayer = b.dataset.l; show();
    });
    ksaZoomSetup(K.extent || [33, 57.5, 14, 33.5]);
    if (!CARDED(K)) kmapNames($("ksaInner"), K.extent || [33, 57.5, 14, 33.5]);
    if (K.vals && KSAV.v !== st.updated) {
      KSAV.v = st.updated;
      fetch(`${CL}${K.vals.file}?v=${encodeURIComponent(st.updated)}`).then((r) => r.arrayBuffer())
        .then((b) => { KSAV.data = new Int16Array(b); ksaTapText(); }).catch(() => { KSAV.data = null; });
    }
    if (!ksaCard.done) { place(todayIdx(K.days)); ksaCard.done = true; }
    else $("ksaDay").max = hm() ? KF.length - 1 : Math.max(0, K.days.length - 1);
    $("ksaDay").oninput = show;
    $("ksaDay")._tOf = (i) => { if (hm()) { const f = KF[i]; return f && K.days[f.k] + "T" + String(f.h).padStart(2, "0"); } return K.days[i] && K.days[i] + "T15"; };
    show();
  }

  // the winds at 700 and 500 hPa over the Kingdom (Fahad, 18 Nov 2026): the speed map comes from the nightly run, the
  // arrows are drawn here from ksa_wind.bin (0.5 deg, u and v), one every ~34 screen pixels, so zooming in shows more
  const KW = { lay: "7", z: 0, pt: null, data: null };
  const KW_DIRS = ["شمالية", "شمالية شرقية", "شرقية", "جنوبية شرقية", "جنوبية", "جنوبية غربية", "غربية", "شمالية غربية"];
  function kwAt(k, lev, lat, lon) {
    const W = M.st.ksa.wind, D = KW.data; if (!D) return null;
    const fy = (W.lat0 - lat) / W.d, fx = (lon - W.lon0) / W.d;
    if (fy < 0 || fx < 0 || fy > W.ny - 1 || fx > W.nx - 1) return null;
    const j = Math.min(W.ny - 2, Math.floor(fy)), i = Math.min(W.nx - 2, Math.floor(fx)), ty = fy - j, tx = fx - i;
    const c0 = lev === "7" ? 0 : 2, at = (c, jj, ii) => D[((k * 4 + c) * W.ny + jj) * W.nx + ii] * W.scale;
    const bil = (c) => (at(c, j, i) * (1 - tx) + at(c, j, i + 1) * tx) * (1 - ty) + (at(c, j + 1, i) * (1 - tx) + at(c, j + 1, i + 1) * tx) * ty;
    return [bil(c0), bil(c0 + 1)];
  }
  function kwDraw() {
    const cv = $("kwArrows"), inner = $("kwInner"), K = M.st && M.st.ksa;
    if (!K || !K.wind || !KW.data) return;
    const Wd = inner.clientWidth, Hd = $("kwFig").clientHeight || inner.clientHeight; if (!Wd || !Hd) return;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    cv.width = Math.round(Wd * dpr); cv.height = Math.round(Hd * dpr); cv.style.height = Hd + "px";
    const c = cv.getContext("2d"); c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, Wd, Hd);
    if (K.baked) return;   // the arrows are drawn in the pictures (our identity, 17 Dec 2026)
    const [w, e, s, n] = K.extent || [33, 57.5, 14, 33.5], k = kwCard.at ? kwCard.at().k : +$("kwDay").value || 0, top = KW.lay === "7" ? 20 : 35;
    const S = 34;
    c.lineCap = "round"; c.lineJoin = "round";
    for (let y = S / 2; y < Hd; y += S) for (let x = S / 2; x < Wd; x += S) {
      if (CARDED(K) && ((x > Wd * 0.45 && y < Hd * 0.18) || (x < Wd * 0.45 && y > Hd * 0.86))) continue;   // title and legend boxes of the picture
      const lat = n - (y / Hd) * (n - s), lon = w + (x / Wd) * (e - w), uv = kwAt(k, KW.lay, lat, lon); if (!uv) continue;
      const sp = Math.hypot(uv[0], uv[1]); if (sp < 0.5) continue;
      const dx = uv[0] / Math.cos(lat * Math.PI / 180), dy = -uv[1], m = Math.hypot(dx, dy);
      const L = S * (0.38 + 0.42 * Math.min(1, sp / top)), ux = dx / m, uy = dy / m;
      const x0 = x - ux * L / 2, y0 = y - uy * L / 2, x1 = x + ux * L / 2, y1 = y + uy * L / 2, h = 5.5;
      const path = () => { c.beginPath(); c.moveTo(x0, y0); c.lineTo(x1, y1);
        c.moveTo(x1 - ux * h - uy * h * 0.6, y1 - uy * h + ux * h * 0.6); c.lineTo(x1, y1); c.lineTo(x1 - ux * h + uy * h * 0.6, y1 - uy * h - ux * h * 0.6); };
      path(); c.strokeStyle = "rgba(10,14,20,.75)"; c.lineWidth = 3.4; c.stroke();
      path(); c.strokeStyle = "#ffffff"; c.lineWidth = 1.5; c.stroke();
    }
  }
  function kwTapText() {
    if (!KW.pt) return;
    const K = M.st.ksa, [fx, fy] = KW.pt, at = kwCard.at ? kwCard.at() : { k: +$("kwDay").value || 0, h: 15 };
    const g_ = picToMap((K.box || {})["kw" + KW.lay], K.extent || [33, 57.5, 14, 33.5], fx, fy);
    if (!g_) { $("kwCoord").hidden = true; return; }
    const lon = g_.lon, lat = g_.lat, k = at.k;
    const r = (a) => AR_DIG(Math.round(a));
    SND_AT.kw = () => ({ d: K.days[k], h: at.h }); sndTap("kw", lat, lon);
    let wind = "";
    // the tap values are the day's 3 PM winds (ksa_wind.bin): read only on the 3 PM frame
    for (const lev of (at.h === 15 ? ["7", "5"] : [])) {
      const uv = kwAt(k, lev, lat, lon); if (!uv) continue;
      const sp = Math.hypot(uv[0], uv[1]), from = KW_DIRS[Math.round((((Math.atan2(-uv[0], -uv[1]) * 180 / Math.PI) + 360) % 360) / 45) % 8];
      wind += `<div>الرياح عند ${lev === "7" ? "٧٠٠" : "٥٠٠"}: <b>${sp < 1 ? "هادئة" : `${from} ${r(sp)} م/ث`}</b></div>`;
    }
    const txt = `${lat.toFixed(4)}, ${lon.toFixed(4)}`, box = $("kwCoord"); box.hidden = false;
    box.innerHTML = `<span><div>خط العرض <b>${AR_DIG(lat.toFixed(2))}</b> شمالًا، خط الطول <b>${AR_DIG(lon.toFixed(2))}</b> شرقًا</div>${wind}</span><button type="button">نسخ</button>`;
    box.querySelector("button").onclick = async (e2) => {
      try { await navigator.clipboard.writeText(txt); e2.target.textContent = "نُسخت"; } catch (_) { e2.target.textContent = "تعذّر النسخ"; }
      setTimeout(() => { e2.target.textContent = "نسخ"; }, 1500);
    };
  }
  function kwSetup() {
    if (kwSetup.done) return; kwSetup.done = true;
    const LV = [1, 1.5, 2, 3], sc = $("kwScroll"), inner = $("kwInner"), img = $("kwFig");
    const zoom = (d) => {
      const nz = Math.max(0, Math.min(LV.length - 1, KW.z + d)); if (nz === KW.z) return;
      const cx = (sc.scrollLeft + sc.clientWidth / 2) / sc.scrollWidth, cy = (sc.scrollTop + sc.clientHeight / 2) / sc.scrollHeight;
      if (KW.z === 0) sc.style.height = sc.clientHeight + "px";
      KW.z = nz; inner.style.width = LV[KW.z] * 100 + "%"; inner.dataset.z = KW.z;
      if (KW.z === 0) sc.style.height = "";
      const fx = KW.pt ? KW.pt[0] : cx, fy = KW.pt ? KW.pt[1] : cy;
      sc.scrollLeft = fx * sc.scrollWidth - sc.clientWidth / 2; sc.scrollTop = fy * sc.scrollHeight - sc.clientHeight / 2;
      $("kwIn").disabled = KW.z === LV.length - 1; $("kwOut").disabled = KW.z === 0;
      kwDraw();
    };
    $("kwIn").onclick = () => zoom(1); $("kwOut").onclick = () => zoom(-1);
    img.addEventListener("load", kwDraw);
    if (window.ResizeObserver) new ResizeObserver(() => kwDraw()).observe(inner);
    img.addEventListener("click", (ev) => {
      const r = img.getBoundingClientRect(), fx = (ev.clientX - r.left) / r.width, fy = (ev.clientY - r.top) / r.height;
      if (fx < 0 || fx > 1 || fy < 0 || fy > 1) return;
      KW.pt = [fx, fy];
      const pin = $("kwPin"); pin.hidden = false; pin.style.left = fx * 100 + "%"; pin.style.top = fy * 100 + "%";
      kwTapText();
    });
    document.querySelectorAll("#kwLayer button").forEach((b) => b.onclick = () => {
      document.querySelectorAll("#kwLayer button").forEach((x) => x.classList.toggle("on", x === b));
      KW.lay = b.dataset.l; kwShow();
    });
    $("kwDay").oninput = kwShow;
  }
  // the winds every 3 hours (Fahad 17 Dec 2026: «اعد حركة 3 ساعات لخرائط الرطوبة والرياح»): frames kw7h/kw5h_KK_HH.webp
  // at the hours of the humidity frames (K.hrs entries carrying t.kw7); the day's 3 PM picture when there are none
  const kwFrames = (K) => { const F = []; (K.hrs || []).forEach((hs, k) => (hs || []).forEach((o) => { if (o.t && o.t.kw7 != null) F.push({ k, h: o.h, o }); })); return F; };
  function kwShow() {
    const st = M.st, K = st.ksa, KF = kwFrames(K), i = +$("kwDay").value || 0, fr = KF.length ? KF[i] || KF[0] : null;
    const k = fr ? fr.k : i, kd = "kw" + KW.lay, hp = (n) => String(n).padStart(2, "0");
    $("kwFig").src = fr ? `${CL}fig/${kd}h_${hp(k)}_${hp(fr.h)}.webp?v=${encodeURIComponent(st.updated)}`
      : `${CL}fig/${kd}_${hp(k)}.png?v=${encodeURIComponent(st.updated)}`;
    if (fr && KF[i + 1]) { const n = KF[i + 1], im = new Image(); im.src = `${CL}fig/${kd}h_${hp(n.k)}_${hp(n.h)}.webp?v=${encodeURIComponent(st.updated)}`; }
    const d = K.days[k];
    $("kwDayLabel").textContent = d ? dayLab(d) + (fr ? `، ${fr.h === 0 ? "" : "الساعة "}${HR_LAB[fr.h]}` : "، الساعة ٣ عصرًا") : "";
    $("kwLegend").innerHTML = st.figs && st.figs[kd] && !CARDED(K) ? legendHTML(st.figs[kd]) : "";
    $("kwLegend").hidden = CARDED(K);
    $("kwHint").textContent = fixModel(KW.lay === "7"
      ? "الرياح عند ٧٠٠ هكتوباسكال (نحو ٣ كم فوق سطح البحر) من توقع جي إف إس. هذه الطبقة توجّه السحب الركامية وتنقل الرطوبة إلى المرتفعات."
      : "الرياح عند ٥٠٠ هكتوباسكال (نحو ٥٫٥ كم) من توقع جي إف إس. هذه الطبقة تُظهر مسار الأخاديد والمنخفضات العلوية وتوجّه السحب العميقة.", { model: K.wind_model || K.model })
      + (K.baked ? " الأسهم تشير إلى الجهة التي تهب نحوها الرياح، وطولها يزيد مع سرعتها، والألوان والخطوط سرعة الرياح كل ٥ م/ث، والأعمدة تحت الخريطة سرعتها فوق المدن." + (fr ? " الخريطة كل ٣ ساعات؛ اضغط ▶ لتتحرك." : "") + " كبّر الخريطة والمس أي موضع لترى إحداثياته، وفي الثالثة عصرًا اتجاه الرياح وسرعتها فيه."
        : " الأسهم تشير إلى الجهة التي تهب نحوها الرياح، وطولها يزيد مع سرعتها، والألوان والخطوط سرعة الرياح كل ٥ م/ث. كبّر الخريطة فتظهر أسهم أكثر في المنطقة التي تنظر إليها، والمس أي موضع لترى إحداثياته واتجاه الرياح وسرعتها فيه.");
    kwDraw(); kwTapText(); dvShow("kwCard");
  }
  // the temperature over the Kingdom in its own card (Fahad 17 Dec 2026: «أضف بجانب خريطة الحرارة على 500 الحرارة
  // السطحية وخذها من الأوروبي ايضا واعزلها في تبويب منفصل عن الرطوبة وكل 3 ساعات ايضا»): 2 m and 500 hPa, ECMWF,
  // frames kt2h/kt5h_KK_HH.webp at the run's steps (ksa.hrs), the day's 3 PM picture when a day has no frames
  const KT = { lay: "kt2", z: 0, pt: null };
  const KT_HINT = {
    kt2: "درجة الحرارة على ارتفاع مترين من سطح الأرض، من النموذج الألماني وحده، إلى نهاية مداه (سبعة أيام ونصف). الفيروزي بارد والمرجاني دافئ، والخطوط كل درجتين، والخط الأعرض الصفر. تابعها ليلًا لترى أبرد ساعات الفجر، والأعمدة تحت الخريطة حرارة المدن.",
    kt5: "درجة الحرارة عند ٥٠٠ هكتوباسكال (نحو ٥٫٥ كم)، من النموذج الأوروبي. البرودة في الأعلى (الفيروزي) مع دفء السطح تزيد عدم الاستقرار، والدفء (المرجاني) يكبح نمو السحب. الخطوط كل درجتين، والأعمدة تحت الخريطة الحرارة فوق المدن.",
  };
  const ktFrames = (K, lay) => { const F = []; (K.hrs || []).forEach((hs, k) => (hs || []).forEach((o) => { if (o.t && o.t[lay] != null) F.push({ k, h: o.h, o }); })); return F; };
  function ktSetup() {
    if (ktSetup.done) return; ktSetup.done = true;
    const LV = [1, 1.5, 2, 3], sc = $("ktScroll"), inner = $("ktInner"), img = $("ktFig");
    const zoom = (d) => {
      const nz = Math.max(0, Math.min(LV.length - 1, KT.z + d)); if (nz === KT.z) return;
      const cx = (sc.scrollLeft + sc.clientWidth / 2) / sc.scrollWidth, cy = (sc.scrollTop + sc.clientHeight / 2) / sc.scrollHeight;
      if (KT.z === 0) sc.style.height = sc.clientHeight + "px";
      KT.z = nz; inner.style.width = LV[KT.z] * 100 + "%"; inner.dataset.z = KT.z;
      if (KT.z === 0) sc.style.height = "";
      const fx = KT.pt ? KT.pt[0] : cx, fy = KT.pt ? KT.pt[1] : cy;
      sc.scrollLeft = fx * sc.scrollWidth - sc.clientWidth / 2; sc.scrollTop = fy * sc.scrollHeight - sc.clientHeight / 2;
      $("ktIn").disabled = KT.z === LV.length - 1; $("ktOut").disabled = KT.z === 0;
    };
    $("ktIn").onclick = () => zoom(1); $("ktOut").onclick = () => zoom(-1);
    img.addEventListener("click", (ev) => {
      const r = img.getBoundingClientRect(), fx = (ev.clientX - r.left) / r.width, fy = (ev.clientY - r.top) / r.height;
      if (fx < 0 || fx > 1 || fy < 0 || fy > 1) return;
      const K = M.st.ksa, g_ = picToMap((K.box || {})[KT.lay], K.extent || [33, 57.5, 14, 33.5], fx, fy), box = $("ktCoord");
      if (!g_) { box.hidden = true; $("ktPin").hidden = true; return; }
      KT.pt = [fx, fy];
      const pin = $("ktPin"); pin.hidden = false; pin.style.left = fx * 100 + "%"; pin.style.top = fy * 100 + "%";
      const at = ktCard.at(); SND_AT.kt = () => ({ d: K.days[at.k], h: at.h }); sndTap("kt", g_.lat, g_.lon);
      const txt = `${g_.lat.toFixed(4)}, ${g_.lon.toFixed(4)}`; box.hidden = false;
      box.innerHTML = `<span>خط العرض <b>${AR_DIG(g_.lat.toFixed(2))}</b> شمالًا، خط الطول <b>${AR_DIG(g_.lon.toFixed(2))}</b> شرقًا</span><button type="button">نسخ</button>`;
      box.querySelector("button").onclick = async (e2) => {
        try { await navigator.clipboard.writeText(txt); e2.target.textContent = "نُسخت"; } catch (_) { e2.target.textContent = "تعذّر النسخ"; }
        setTimeout(() => { e2.target.textContent = "نسخ"; }, 1500);
      };
    });
  }
  function ktCard() {
    const st = M.st, K = st.ksa;
    $("ktCard").hidden = !(K && K.days && K.days.length && K.baked);
    if ($("ktCard").hidden) return;
    ktSetup();
    let KF = ktFrames(K, KT.lay);
    ktCard.at = () => { if (KF.length) { const f = KF[+$("ktDay").value] || KF[0]; return { k: f.k, h: f.h }; } return { k: +$("ktDay").value || 0, h: 15 }; };
    const place = (k, h) => {
      if (KF.length) {
        $("ktDay").max = KF.length - 1;
        let i = KF.findIndex((f) => f.k === k && f.h === h);
        if (i < 0) {
          i = Math.max(0, KF.findIndex((f) => f.k >= k));
          if (h == null && K.days[k] === todayISO()) { const H = new Date(Date.now() + 3 * 3600e3).getUTCHours(); while (KF[i + 1] && KF[i + 1].k === k && KF[i + 1].h <= H) i++; }
        }
        $("ktDay").value = i;
      } else { $("ktDay").max = Math.max(0, K.days.length - 1); $("ktDay").value = k; }
    };
    const show = () => {
      const at = ktCard.at(), fr = KF.length ? KF[+$("ktDay").value] || KF[0] : null, hp = (n) => String(n).padStart(2, "0");
      $("ktFig").src = fr ? `${CL}fig/${KT.lay}h_${hp(at.k)}_${hp(fr.h)}.webp?v=${encodeURIComponent(st.updated)}`
        : `${CL}fig/${KT.lay}_${hp(at.k)}.png?v=${encodeURIComponent(st.updated)}`;
      if (fr && KF[+$("ktDay").value + 1]) { const n = KF[+$("ktDay").value + 1], im = new Image(); im.src = `${CL}fig/${KT.lay}h_${hp(n.k)}_${hp(n.h)}.webp?v=${encodeURIComponent(st.updated)}`; }
      const d = K.days[at.k];
      $("ktDayLabel").textContent = d ? dayLab(d) + (fr ? `، ${fr.h === 0 ? "" : "الساعة "}${HR_LAB[fr.h]}` : "، الساعة ٣ عصرًا") : "";
      const t = fr && fr.o.t && fr.o.t[KT.lay];
      $("ktNow").hidden = !t; $("ktNow").innerHTML = t ? `<div><b>في هذه الساعة${d && d > todayISO() ? " (توقع)" : ""}: ${t}.</b></div>` : "";
      $("ktHint").textContent = KT_HINT[KT.lay] + (fr ? " كل ٣ ساعات" + (KT.lay === "kt2" ? "" : "، وبعد اليوم السادس كل ٦ ساعات كما يصدرها النموذج") + "؛ اضغط ▶ لتتحرك الخريطة." : "") + " كبّر الخريطة والمس أي موضع لترى إحداثياته.";
      dvShow("ktCard");
    };
    document.querySelectorAll("#ktLayer button").forEach((b) => b.onclick = () => {
      if (b.dataset.l === KT.lay) return;
      plStop();
      const cur = ktCard.at();
      document.querySelectorAll("#ktLayer button").forEach((x) => x.classList.toggle("on", x === b));
      KT.lay = b.dataset.l; KF = ktFrames(K, KT.lay); place(cur.k, cur.h); show();
    });
    if (!ktCard.done) { place(todayIdx(K.days)); ktCard.done = true; }
    else $("ktDay").max = KF.length ? KF.length - 1 : Math.max(0, K.days.length - 1);
    $("ktDay").oninput = show;
    $("ktDay")._tOf = (i) => { if (KF.length) { const f = KF[i]; return f && K.days[f.k] + "T" + String(f.h).padStart(2, "0"); } return K.days[i] && K.days[i] + "T15"; };
    show();
  }
  async function kwCard() {
    const st = M.st, K = st.ksa;
    $("kwCard").hidden = !(K && K.wind && K.days && K.days.length);
    if ($("kwCard").hidden) return;
    kwSetup();
    if (!CARDED(K)) kmapNames($("kwInner"), K.extent || [33, 57.5, 14, 33.5]);
    const KF = kwFrames(K);
    kwCard.at = () => { if (KF.length) { const f = KF[+$("kwDay").value] || KF[0]; return { k: f.k, h: f.h }; } return { k: +$("kwDay").value || 0, h: 15 }; };
    $("kwDay").max = KF.length ? KF.length - 1 : Math.max(0, K.days.length - 1);
    $("kwDay")._tOf = (i) => { if (KF.length) { const f = KF[i]; return f && K.days[f.k] + "T" + String(f.h).padStart(2, "0"); } return K.days[i] && K.days[i] + "T15"; };
    if (!kwCard.done) {
      const t0 = todayIdx(K.days);
      if (KF.length) {   // today's frame nearest the hour now (Makkah)
        let i = Math.max(0, KF.findIndex((f) => f.k >= t0));
        if (K.days[t0] === todayISO()) { const H = new Date(Date.now() + 3 * 3600e3).getUTCHours(); while (KF[i + 1] && KF[i + 1].k === t0 && KF[i + 1].h <= H) i++; }
        $("kwDay").value = i;
      } else $("kwDay").value = t0;
      kwCard.done = true;
    }
    if (!KW.data || KW.v !== st.updated) {
      try {
        const r = await fetch(`${CL}${K.wind.file}?v=${encodeURIComponent(st.updated)}`);
        KW.data = new Int16Array(await r.arrayBuffer()); KW.v = st.updated;
      } catch (e) { KW.data = null; }
    }
    kwShow();
  }

  // where the afternoon winds collide around Taif (Fahad, 17 Nov 2026): the Al-Hada / Ash-Shafa edge or east and
  // north-east of Taif; 7 days before today, today and 7 after (taifconv.py on the nightly run)
  const TC_WHERE = { edge: "التصادم على حافة الهدا والشفا", east: "التصادم شرق الطائف وشماله الشرقي (السيل والهضبة)", weak: "التصادم ضعيف حول الطائف", eastdry: "التصادم شمال الطائف وشرقه، والطاقة أعلى على الحواف فتقوى السحب عليها مع تقدم النهار" };
  const TC_HINT_H = "الرملي فالمرجاني فالنبيذي تصادم الرياح السطحية فوق المملكة في الساعة المعروضة بتوقيت مكة، كل ٣ ساعات ليلًا ونهارًا لتظهر تصادمات الليل والفجر فوق البحر والسهول، والخط المتقطع محور منطقة التصادم، والخطوط الرمادية اتجاه الرياح، والأعمدة تحت الخريطة قوة التصادم قرب المدن. الرياح من النموذج الألماني وحده إلى نهاية مداه (نحو أسبوع)، وطاقة عدم الاستقرار من الأمريكي. اضغط ▶ لتتحرك الخريطة كل ٣ ساعات، أو حرّك المؤشر، وكبّر الخريطة والمس أي موضع لترى إحداثياته. والسطر الأول تحت الخريطة لتلك الساعة، وما بعده قراءة اليوم حول الطائف بين ١١ صباحًا و١ ظهرًا.";
  const TC_HINT = {
    line: "مؤشر واحد للمنطقة الغربية (الطائف ومكة وجدة والجموم والحرات وجنوب مكة والبحر الأحمر المجاور): أين أقوى تصادم للرياح السطحية بين ١١ صباحًا و١ ظهرًا. الموجب البرتقالي: التصادم على الطائف نفسه وهضبته وشماله الشرقي والحرات، فالسحب تنشأ فوق الهضبة ولا تنزل على الحافة. السالب الأزرق: التصادم على الحافة والجبال (الهدا والشفا وجبال جنوب مكة) وما تحتها من السهول (مكة والجموم). الفيروزي المموّج: التصادم فوق البحر نفسه، فالسحب بحرية تنشأ فوق البحر وقد تدخل على الساحل. النقطة الرمادية: لا تصادم يُذكر. الرقم فوق العمود قوة التصادم، والخط المتقطع اليوم وما بعده توقع من النموذج الأمريكي.",
    cape: "طاقة عدم الاستقرار السطحية في الساعة المختارة من النموذج الأمريكي، والخط المتقطع محور تصادم الرياح، والخطوط الباهتة اتجاه الرياح. التصادم فوق طاقة جيدة (٢٥٠ فأكثر) يعني سحبًا رعدية أقوى. انتقل بين الأيام بالسهمين، وكبّر الخريطة والمس أي موضع لترى إحداثياته وأقرب مكان له.",
    day: "الرملي فالمرجاني فالنبيذي تصادم الرياح السطحية فوق المملكة في الساعة المختارة (١١ صباحًا وقت نشوء السحب على الحافة غالبًا، ثم ينزاح التصادم مع العصر)، والخط المتقطع محور منطقة التصادم، والخطوط البيضاء اتجاه الرياح، والكنتور الرمادي ارتفاع ٩٠٠ و١٥٠٠ متر. انتقل بين الأيام بالسهمين: ٧ أيام مضت واليوم و٧ قادمة، من النموذج الأمريكي. كبّر الخريطة على أي منطقة لترى أماكن التصادم فيها، والمس أي موضع لترى إحداثياته. والسطر تحت الخريطة قراءة حول الطائف.",
  };

  // zoom and tap on the Taif collision maps (Fahad, 17 Nov 2026): as the Kingdom map, and the tap also names the
  // nearest known place (tc_places.json: towns and known sites of the map box from the OSM gazetteer, then villages)
  const DIR8 = ["شمال", "شمال شرق", "شرق", "جنوب شرق", "جنوب", "جنوب غرب", "غرب", "شمال غرب"];
  function tcWhere(lat, lon) {
    const P = tcZoomSetup.places; if (!P || !P.length) return "";
    const km = (p) => { const dy = (p[1] - lat) * 111.2, dx = (p[2] - lon) * 111.2 * Math.cos(lat * Math.PI / 180); return Math.hypot(dx, dy); };
    let best = null, bd = 1e9, near = null, nd = 1e9;
    P.forEach((p) => { const d = km(p); if (p[3] && d < bd) { bd = d; best = p; } if (d < nd) { nd = d; near = p; } });
    if (near && nd <= 3 && (!best || bd > 3)) return `قرب ${near[0]}`;
    if (!best || bd > 60) return "";   // the map is the whole Kingdom now; the places list covers the Taif area
    if (bd <= 3) return `في ${best[0]} أو قربها`;
    const ang = Math.atan2((lon - best[2]) * Math.cos(lat * Math.PI / 180), lat - best[1]) * 180 / Math.PI;
    const dir = DIR8[Math.round(((ang + 360) % 360) / 45) % 8];
    return `${num(Math.round(bd))} كم ${dir} ${best[0]}` + (near && near !== best && nd < bd / 2 && nd <= 8 ? `، قرب ${near[0]}` : "");
  }
  function tcZoomSetup(ext) {
    tcZoomSetup.ext = ext;
    if (tcZoomSetup.done) return;
    tcZoomSetup.done = true;
    getJSON("tc_places.json").then((p) => { tcZoomSetup.places = p; }).catch(() => {});
    const LV = [1, 1.5, 2, 3];
    let z = 0, pt = null;
    const sc = $("tcScroll"), inner = $("tcInner"), img = $("tcFig");
    const zoom = (d) => {
      const nz = Math.max(0, Math.min(LV.length - 1, z + d)); if (nz === z) return;
      const cx = (sc.scrollLeft + sc.clientWidth / 2) / sc.scrollWidth, cy = (sc.scrollTop + sc.clientHeight / 2) / sc.scrollHeight;
      if (z === 0) sc.style.height = sc.clientHeight + "px";
      z = nz; inner.style.width = LV[z] * 100 + "%"; inner.dataset.z = z;
      if (z === 0) sc.style.height = "";
      const fx = pt ? pt[0] : cx, fy = pt ? pt[1] : cy;
      sc.scrollLeft = fx * sc.scrollWidth - sc.clientWidth / 2; sc.scrollTop = fy * sc.scrollHeight - sc.clientHeight / 2;
      $("tcIn").disabled = z === LV.length - 1; $("tcOut").disabled = z === 0;
    };
    tcZoomSetup.reset = () => { while (z > 0) zoom(-1); };
    $("tcIn").onclick = () => zoom(1); $("tcOut").onclick = () => zoom(-1);
    img.addEventListener("click", (ev) => {
      if (tcZoomSetup.off) return;
      const r = img.getBoundingClientRect(), fx = (ev.clientX - r.left) / r.width, fy = (ev.clientY - r.top) / r.height;
      if (fx < 0 || fx > 1 || fy < 0 || fy > 1) return;
      pt = [fx, fy];
      const T_ = (M.st && M.st.taifc) || {}, g_ = picToMap((T_.box || {})[tcZoomSetup.kind || "tconv"], tcZoomSetup.ext, fx, fy);
      if (!g_) { $("tcCoord").hidden = true; return; }
      const lon = g_.lon, lat = g_.lat;
      const pin = $("tcPin"); pin.hidden = false; pin.style.left = fx * 100 + "%"; pin.style.top = fy * 100 + "%";
      const txt = `${lat.toFixed(4)}, ${lon.toFixed(4)}`, where = tcWhere(lat, lon);
      sndTap("tc", lat, lon);
      const box = $("tcCoord"); box.hidden = false;
      box.innerHTML = `<span>${where ? `<b>${where}</b><br>` : ""}خط العرض <b>${AR_DIG(lat.toFixed(2))}</b> شمالًا، خط الطول <b>${AR_DIG(lon.toFixed(2))}</b> شرقًا</span><button type="button">نسخ</button>`;
      box.querySelector("button").onclick = async (e2) => {
        try { await navigator.clipboard.writeText(txt); e2.target.textContent = "نُسخت"; } catch (_) { e2.target.textContent = "تعذّر النسخ"; }
        setTimeout(() => { e2.target.textContent = "نسخ"; }, 1500);
      };
    });
  }
  function tcCard() {
    const st = M.st, T = st.taifc;
    $("tcCard").hidden = !(T && T.rows && T.rows.length);
    if ($("tcCard").hidden) return;
    // third view (Fahad, 19 Nov 2026: «ضعه هنا بجانب الخط الزمني ويكون تبويب ثالث»): the Red Sea flow toward the
    // coasts (ECMWF, redsea.py), its own days (today and 7 after), maps fig/rsf_NN.png with names drawn in
    const RS = null;   // the Red Sea flow has its own card in the «الحمل الحراري» tab since 20 Nov 2026 (Fahad)
    document.querySelector('#tcLayer button[data-l="sea"]').hidden = !RS;
    let lay = M.tcLayer === "line" ? "line" : M.tcLayer === "sea" && RS ? "sea" : "day";   // CAPE view moved to the humidity tab
    let seaK = RS ? todayIdx(RS.days) : 0, dayK = null;
    // every 3 hours, day and night (Fahad, 27 Nov 2026, «نعم» to the collision map too): frames tconvh_KK_HH.webp of the
    // forecast days (taifconv.hourly); with «كل ٣ ساعات» the slider runs over every hour of every forecast day
    const TF = [];
    T.rows.forEach((r, k) => (r.hours || []).forEach((o) => TF.push({ k, h: o.h, o })));
    M.tcHour = TF.length ? "h" : "11";   // hourly only (Fahad, 28 Nov 2026); the fixed-hour buttons are gone
    const hmode = () => M.tcHour === "h" && TF.length > 0;
    const curDay = () => hmode() ? (TF[+$("tcDay").value] || TF[0]).k : (+$("tcDay").value || 0);
    const placeSlider = (k, prevH) => {
      if (hmode()) {
        $("tcDay").max = TF.length - 1;
        let i = TF.findIndex((f) => f.k === k);
        if (i < 0) i = Math.max(0, TF.findIndex((f) => f.k >= k));
        else if (prevH != null) { const j = TF.findIndex((f) => f.k === k && f.h === prevH); if (j >= 0) i = j; }
        else if (T.days[k] === todayISO()) {
          const H = new Date(Date.now() + 3 * 3600e3).getUTCHours();
          while (TF[i + 1] && TF[i + 1].k === k && TF[i + 1].h <= H) i++;
        }
        $("tcDay").value = i;
      } else { $("tcDay").max = Math.max(0, T.rows.length - 1); $("tcDay").value = k; }
    };
    const showSea = () => {
      const k = Math.min(+$("tcDay").value || 0, RS.rows.length - 1), r = RS.rows[k] || {};
      seaK = k;
      $("tcHour").hidden = true; $("tcTime").hidden = false; $("tcLegend").hidden = true;
      tcZoomSetup.off = true; $("tcZoom").hidden = true;
      if (tcZoomSetup.reset) tcZoomSetup.reset(); $("tcPin").hidden = true; $("tcCoord").hidden = true;
      const nm = $("tcInner").querySelector(".kmap-names"); if (nm) nm.hidden = true;
      $("tcFig").src = `${CL}fig/rsf_${String(k).padStart(2, "0")}.png?v=${encodeURIComponent(st.updated + ((st.rsflow && st.rsflow.ver) || ""))}`;
      $("tcDayLabel").textContent = r.d ? dayLab(r.d) : "";
      $("tcHint").textContent = `خريطة ساحلية، ${RS_SRC(r)}، متوسط ١٢ ظهرًا إلى ٦ مساءً: الأسهم المرجانية رياح جنوبية تصعد مع البحر، والفيروزية شمالية، والظل المرجاني طاقة عدم الاستقرار. الخط العنابي حيث تلتقيان فوق البحر، وما جنوبه يتغذى بهواء البحر الدافئ الرطب، والشريط أسفل الصورة يتتبع موضع الالتقاء يومًا بيوم على بوابات الساحل الثلاث. هي لتوقع السواحل وليست مؤشرًا للحمل فوق الجبال.`;
      $("tcNow").innerHTML = r.text ? `<div><b>${r.text[0]}${r.d && r.d > todayISO() ? " (توقع)" : ""}.</b></div>` + r.text.slice(1).map((x) => `<div>${x}.</div>`).join("") : "<div>لا تتوفر بيانات لهذا اليوم.</div>";
    };
    const setSlider = () => {   // the two views have their own days
      if (lay === "sea") { if (dayK === null) dayK = +$("tcDay").value || 0; $("tcDay").max = RS.rows.length - 1; $("tcDay").value = seaK; }
      else if (dayK !== null) { placeSlider(dayK); dayK = null; }
    };
    const show = () => {
      if (lay === "sea") { showSea(); return; }
      const hm = hmode() && lay === "day", fr = hmode() ? (TF[+$("tcDay").value] || TF[0]) : null;
      const k = fr ? fr.k : +$("tcDay").value || 0, kk = String(k).padStart(2, "0");
      const hh = M.tcHour || "11", fhh = hh === "h" ? "11" : hh;
      SND_AT.tc = () => lay === "line" ? null : { d: (T.rows[k] || {}).d, h: fr ? fr.h : +fhh }; sndRefresh("tc");
      const name = lay === "line" ? "tconv_line" : hm ? `tconvh_${kk}_${String(fr.h).padStart(2, "0")}` : `${lay === "cape" ? "tcape" : "tconv"}_${kk}_${fhh}`;
      $("tcHour").hidden = true;
      document.querySelectorAll("#tcHour button").forEach((x) => x.classList.toggle("on", x.dataset.h === hh));
      $("tcFig").src = `${CL}fig/${name}.${hm ? "webp" : "png"}?v=${encodeURIComponent(st.updated)}`;
      if (hm && TF[+$("tcDay").value + 1]) { const n = TF[+$("tcDay").value + 1], im = new Image(); im.src = `${CL}fig/tconvh_${String(n.k).padStart(2, "0")}_${String(n.h).padStart(2, "0")}.webp?v=${encodeURIComponent(st.updated)}`; }
      $("tcTime").hidden = lay === "line";
      tcZoomSetup.off = lay === "line"; $("tcZoom").hidden = lay === "line";
      if (lay === "line") { if (tcZoomSetup.reset) tcZoomSetup.reset(); $("tcPin").hidden = true; $("tcCoord").hidden = true; }
      const nm = $("tcInner").querySelector(".kmap-names"); if (nm) nm.hidden = lay === "line";   // names belong to the map only
      $("tcLegend").hidden = !(lay === "cape" && T.cape_legend) || CARDED(T);
      if (lay === "cape" && T.cape_legend) $("tcLegend").innerHTML = legendHTML(T.cape_legend);
      $("tcHint").textContent = hm ? TC_HINT_H : fixModel(TC_HINT[lay], T);
      const r = lay !== "line" ? T.rows[k] : T.rows[Math.max(0, T.days.indexOf(todayISO()))];
      $("tcDayLabel").textContent = r ? dayLab(r.d) + (hm ? `، ${fr.h === 0 ? "" : "الساعة "}${HR_LAB[fr.h]}` : "") : "";
      const hrLine = hm && fr.o.t ? `<div><b>في هذه الساعة${r && r.fc ? " (توقع)" : ""}: ${fr.o.t}.</b></div>` : "";
      if (!r || !r.where) { $("tcNow").innerHTML = "<div>لا تتوفر بيانات لهذا اليوم.</div>"; return; }
      const u = r.u850, wind = u <= T.u_east ? `شرقية ${num(-u, 1)} م/ث تُوقف هواء البحر عند الحافة`
        : u < 0 ? `شرقية ضعيفة ${num(-u, 1)} م/ث` : `غربية ${num(u, 1)} م/ث تدفع هواء البحر فوق الحافة`;
      if (lay === "line" && r.wz) {
        const W = { taif: "على الطائف وهضبته (موجب)", edge: "على الحافة والجبال وما تحتها (سالب)", sea: "فوق البحر الأحمر (بحري)", weak: "ضعيف في المنطقة الغربية" };
        const at = r.wat && r.wz !== "weak" ? tcWhere(r.wat[0], r.wat[1]) : "";
        $("tcNow").innerHTML = `<div><b>اليوم: التصادم ${W[r.wz]}${r.fc ? " (توقع)" : ""}${r.wz === "weak" ? "" : `، المؤشر ${num(r.wi, 1)}`}.</b></div>
        ${at ? `<div>أقوى نقطة: ${at}.</div>` : ""}<div>قوة التصادم: الطائف ${num(r.wt, 1)}، الحافة ${num(r.wg, 1)}، البحر ${num(r.ws, 1)}.</div>`;
        return;
      }
      $("tcNow").innerHTML = hrLine + `<div>الرياح فوق هضبة الطائف عند ٨٥٠: ${wind}. يصل هواء البحر عصرًا إلى خط طول ${num(r.front, 2)}.</div>
        <div>قوة التصادم بين ١١ صباحًا و١ ظهرًا: الحافة ${num(r.ce, 1)}، شرق الطائف ${num(r.cx, 1)}.</div>${r.cape_edge == null ? "" : `
        <div>طاقة عدم الاستقرار عند ١ ظهرًا: الحافة ${num(r.cape_edge)}، شرق الطائف ${num(r.cape_east)} جول/كجم.</div>`}${tcWest(r)}`;
    };
    // the rest of the western region (Fahad, 20 Nov 2026): a collision on the Red Sea in front of the coast (it serves
    // the outflows coming down from the mountains) or west of Makkah is named too; nothing when there is none
    const tcWest = (r) => {
      const MIN = 3, out = [];
      if (r.ws != null && r.ws >= MIN && r.wsat) {
        const C = [["جدة", 21.54, 39.17], ["رابغ", 22.8, 39.03], ["ثول", 22.28, 39.1], ["الليث", 20.15, 40.27], ["القنفذة", 19.13, 41.08]];
        const near = C.map((c) => [c[0], Math.hypot(c[1] - r.wsat[0], (c[2] - r.wsat[1]) * Math.cos(r.wsat[0] * Math.PI / 180))]).sort((a, b) => a[1] - b[1])[0][0];
        out.push(`<div>وعلى البحر الأحمر قبالة ${near}: تصادم بقوة ${num(r.ws, 1)} أمام الساحل، يخدم التخريجات النازلة من الجبال ويغذي السحب قرب الساحل.</div>`);
      }
      if (r.wm != null && r.wm >= MIN && r.wmat) {
        const at = tcWhere(r.wmat[0], r.wmat[1]);
        out.push(`<div>وغرب مكة${at ? " (" + at + ")" : ""}: تصادم بقوة ${num(r.wm, 1)} على السهول بين مكة وجدة.</div>`);
      }
      return out.join("");
    };
    document.querySelectorAll("#tcLayer button").forEach((b) => b.onclick = () => {
      document.querySelectorAll("#tcLayer button").forEach((x) => x.classList.toggle("on", x === b));
      lay = M.tcLayer = b.dataset.l; setSlider(); show();
    });
    // the hour of the map: 11 AM by default, when convective cells start on the rim (Fahad, 17 Nov 2026)
    document.querySelectorAll("#tcHour button").forEach((b) => b.onclick = () => {
      if (b.dataset.h === M.tcHour) return;
      plStop();
      const k = curDay(), was = hmode();
      M.tcHour = b.dataset.h;
      if (was !== hmode()) placeSlider(k);
      show();
    });
    tcZoomSetup(T.extent || [37.8, 41.8, 20.2, 23.3]);
    if (!CARDED(T)) kmapNames($("tcInner"), T.extent || [33, 57.5, 14, 33.5]);
    if (!tcCard.done) { placeSlider(todayIdx(T.days)); tcCard.done = true; if (lay === "sea") setSlider(); }
    else $("tcDay").max = hmode() ? TF.length - 1 : Math.max(0, T.rows.length - 1);
    $("tcDay").oninput = show;
    $("tcDay")._tOf = (i) => { if (lay === "sea") return null; if (hmode()) { const f = TF[i]; return f && T.days[f.k] + "T" + String(f.h).padStart(2, "0"); } return T.days[i] && T.days[i] + "T11"; };
    document.querySelectorAll("#tcLayer button").forEach((x) => x.classList.toggle("on", x.dataset.l === lay));
    show();
  }

  // the inland penetration of the Red Sea energy (Fahad, 19 Nov 2026: «توغل التدفق للحمل الحراري cape في قسم الرطوبة
  // بدلا عن تبويب عدم الاستقرار»): ECMWF maps fig/rsc_NN.png (redsea.py), today and 7 after, Dr. Khalid's colours
  // the Red Sea flow toward the coasts in the «الحمل الحراري» tab (Fahad, 19 Nov 2026 night: «اجعل لها تبويب خاص الحمل
  // الحراري بعد الرطوبة»), maps fig/rsf_NN.png from redsea.py, today and 7 after
  // hour by hour (Fahad, 27 Nov 2026: «خرائط الحمل الحراري أبيها بالساعات تتحرك وليست بالايام.. أمامنا موجات ليلية»):
  // frames fig/<base>_KK_HH.webp every 3 hours of the Makkah day (redsea.hourly, GFS instant fields); one slider runs
  // over every hour of every day, so the row's ‹ ▶ › buttons (addPlayers) play the hours. Only the shown frame and the next one are fetched (never all frames
  // at once). Hourly only since 28 Nov 2026 (Fahad); the daily map shows only when a night has no frames.
  const HR_LAB = { 0: "منتصف الليل", 3: "٣ فجرًا", 6: "٦ صباحًا", 9: "٩ صباحًا", 12: "١٢ ظهرًا", 15: "٣ عصرًا", 18: "٦ مساءً", 21: "٩ ليلًا" };
  function convTimeline(pre, base, R, rows, ver, render) {
    const p2 = (n) => String(n).padStart(2, "0"), fig = $(pre + "Fig"), sl = $(pre + "Day");
    const frames = [];
    rows.forEach((r, k) => (r.hours || []).forEach((o) => frames.push({ k, h: o.h, o })));
    const S = convTimeline[pre] || (convTimeline[pre] = { mode: frames.length ? "h" : "d" });
    if (!frames.length) S.mode = "d";
    sl._tOf = (i) => { const f = S.mode === "h" ? frames[i] : null, r = rows[f ? f.k : i]; return r && r.d && r.d + "T" + (f ? p2(f.h) : "15"); };
    const hurl = (f) => `${CL}fig/${base}_${p2(f.k)}_${p2(f.h)}.webp?v=${ver}`;
    const durl = (k) => `${CL}fig/${base}_${p2(k)}.png?v=${ver}`;
    const nowH = () => new Date(Date.now() + 3 * 3600e3).getUTCHours();
    const startFrame = () => {
      const t = todayIdx(R.days), h = nowH();
      let i = frames.findIndex((f) => f.k === t);
      if (i < 0) return 0;
      while (frames[i + 1] && frames[i + 1].k === t && frames[i + 1].h <= h) i++;
      return i;
    };
    const show = () => {
      const i = +sl.value || 0;
      if (S.mode === "h") {
        const f = frames[i] || frames[0], r = rows[f.k] || {};
        fig.src = hurl(f);
        if (frames[i + 1]) { const n = new Image(); n.src = hurl(frames[i + 1]); }
        $(pre + "DayLabel").textContent = r.d ? `${dayLab(r.d)}، ${f.h === 0 ? "" : "الساعة "}${HR_LAB[f.h]}` : "";
        render(f.k, r, f.o);
        SND_AT[pre] = () => ({ d: r.d, h: f.h });
      } else {
        const r = rows[i] || {};
        fig.src = durl(i);
        $(pre + "DayLabel").textContent = r.d ? dayLab(r.d) : "";
        render(i, r, null);
        SND_AT[pre] = () => ({ d: r.d, h: 15 });
      }
      sndRefresh(pre);
    };
    const setMode = (m, keep) => {
      plStop();
      const cur = +sl.value || 0;
      let k = S.mode === "h" ? (frames[cur] || {}).k : cur;
      if (!keep) k = todayIdx(R.days);
      S.mode = m;
      if (m === "h") {
        sl.max = Math.max(0, frames.length - 1);
        const h = keep && frames[cur] ? frames[cur].h : null;
        let i = keep ? frames.findIndex((f) => f.k === k && (h == null || f.h === h)) : startFrame();
        if (i < 0) i = Math.max(0, frames.findIndex((f) => f.k === k));
        sl.value = i;
      } else { sl.max = Math.max(0, rows.length - 1); sl.value = k || 0; }
      document.querySelectorAll(`#${pre}Mode button`).forEach((x) => x.classList.toggle("on", x.dataset.m === m));
      show();
    };
    if (!S.init) {
      S.init = true;
      if (pre === "rs") fig.addEventListener("click", (ev) => {
        const b = fig.getBoundingClientRect(), fx = (ev.clientX - b.left) / b.width, fy = (ev.clientY - b.top) / b.height;
        if (fx < 0 || fx > 1 || fy < 0 || fy > 1) return;
        const [w, e, s2, n] = R.extent || [30, 52, 11, 31];
        sndTap("rs", n - fy * (n - s2), w + fx * (e - w));
      });
      $(pre + "Mode").hidden = true;   // hourly only (Fahad, 28 Nov 2026: «الخرائط بالساعات فلا نحتاج البقية»); daily only without frames
      document.querySelectorAll(`#${pre}Mode button`).forEach((x) => x.onclick = () => { if (x.dataset.m !== S.mode) setMode(x.dataset.m, true); });
      sl.oninput = show;
      setMode(S.mode, false);
    } else show();
  }
  // the Red Sea flow toward the coasts in the «الحمل الحراري» tab (Fahad, 19 Nov 2026 night: «اجعل لها تبويب خاص الحمل
  // الحراري بعد الرطوبة»), maps fig/rsf_NN.png from redsea.py, every 3 hours since 27 Nov 2026 (convTimeline)
  // the upper jet and where it lifts the air, «الرياح» tab (Fahad, 5 Dec 2026: «الرفع أمام اللون الأخضر مباشرة»),
  // frames fig/jet_KK_HH.webp from jetmap.py every 3 hours, played like the Red Sea flow map (convTimeline)
  function jetCard() {
    const st = M.st, R = st.jet, rows = R && R.rows ? R.rows : [];
    $("jetCard").hidden = !rows.some((r) => (r.hours || []).length);
    if ($("jetCard").hidden) return;
    const ver = encodeURIComponent((st.maps_updated || st.updated) + (R.cycle || ""));
    for (const [id, k] of [["jetLegend", "jet"], ["jetdLegend", "jetd"]]) {
      const lg = st.figs && st.figs[k] && !ID_PICS;   // our identity: the picture carries its own key (17 Dec 2026)
      $(id).hidden = !lg;
      if (lg) $(id).innerHTML = legendHTML(lg);
    }
    const nm = (xs) => xs.map((x) => x[0]).join(" و");
    convTimeline("jet", "jet", R, rows, ver, (k, r, o) => {
      const fut = r.d && r.d > todayISO() ? " (توقع)" : "";
      if (!o) { $("jetNow").innerHTML = "<div>لا تتوفر بيانات لهذا الوقت.</div>"; return; }
      const up = o.up || [], dn = o.dn || [];
      const line = up.length ? `رفع علوي فوق ${nm(up)}` : "لا رفع علوي واضح فوق المملكة";
      $("jetNow").innerHTML = `<div><b>في هذه الساعة${fut}: ${line}.</b></div>`
        + (dn.length ? `<div>هبوط علوي فوق ${nm(dn)}.</div>` : "")
        + (o.v ? `<div>أقوى التيار قرب الجزيرة نحو ${num(o.v)} م/ث.</div>` : "");
    });
  }
  function rsCard() {
    const st = M.st, R = st.rsflow, rows = R && R.rows ? R.rows : [];
    $("rsCard").hidden = !rows.length;
    if ($("rsCard").hidden) return;
    const ver = encodeURIComponent(st.updated + ((st.rsflow && st.rsflow.ver) || ""));
    // the colour key under the map (Fahad, 4 Dec 2026: off the picture), once the new maps carry it
    $("rsLegend").hidden = !(st.figs && st.figs.rsf);
    if (st.figs && st.figs.rsf) $("rsLegend").innerHTML = legendHTML(st.figs.rsf);
    convTimeline("rs", "rsf", R, rows, ver, (k, r, o) => {
      const fut = r.d && r.d > todayISO() ? " (توقع)" : "";
      if (o) {
        $("rsHint").textContent = `خريطة ساحلية، ${RS_SRC(r)}، في الساعة المعروضة بتوقيت مكة، كل ٣ ساعات ليلًا ونهارًا لتظهر الخلايا الليلية فوق البحر: الأسهم المرجانية رياح جنوبية تصعد مع البحر، والفيروزية شمالية، والظل المرجاني طاقة عدم الاستقرار في تلك الساعة. الخط العنابي حيث تلتقيان فوق البحر، والشريط أسفل الصورة يتتبع موضع الالتقاء يومًا بيوم على بوابات الساحل الثلاث: الجنوبية من جازان إلى الليث، والوسطى من الليث إلى رابغ، والشمالية من رابغ إلى حقل. اضغط ▶ لتتحرك الخريطة كل ٣ ساعات، أو حرّك المؤشر. وحكم اليوم تحت الخريطة محسوب على ساعات العصر.`;
        const line = o.z >= 27 ? "الجنوبية تعم البحر كله" : o.z <= 15 ? "الشمالية تعم البحر حتى جنوبه" : `تلتقي الجنوبية بالشمالية فوق البحر عند محاذاة ${o.at}`;
        $("rsNow").innerHTML = `<div><b>في هذه الساعة${fut}: ${line}، ${(o.sc || 0) >= 50 ? `وطاقة جنوب البحر وأوسطه نحو ${num(Math.round(o.sc / 10) * 10)} جول/كجم` : "ولا طاقة تُذكر فوق جنوب البحر وأوسطه"}.</b></div>`
          ;   // the day's verdict is in the box under the map (16 Dec 2026)
        return;
      }
      $("rsHint").textContent = `خريطة ساحلية، ${RS_SRC(r)}، متوسط ١٢ ظهرًا إلى ٦ مساءً: الأسهم المرجانية رياح جنوبية تصعد مع البحر، والفيروزية شمالية، والظل المرجاني طاقة عدم الاستقرار. الخط العنابي حيث تلتقيان فوق البحر، وما جنوبه يتغذى بهواء البحر الدافئ الرطب، والشريط أسفل الصورة يتتبع موضع الالتقاء يومًا بيوم على بوابات الساحل الثلاث. هي لتوقع السواحل وليست مؤشرًا للحمل فوق الجبال.`;
      $("rsNow").innerHTML = r.text ? `<div><b>${r.text[0]}${fut}.</b></div>` + r.text.slice(1).map((x) => `<div>${x}.</div>`).join("")
        : "<div>لا تتوفر بيانات لهذا اليوم.</div>";
    });
  }
  // the atmospheric river from the Arabian Sea, ECMWF only (Fahad, 22 Nov 2026: «النهر المتدفق بلون مميز يتحرك بتقدم
  // الأيام بدون أسهم»): one picture per day (riv_KK.png), the day's line and the first arrival; only the shown day and
  // the next one are fetched (never all frames at once)
  // Arabian Sea tropical systems (Fahad, 2 Dec 2026: «هذا احد اهم المؤثرات ع طقس الجزيرة.. مثله مثل الاخاديد»):
  // tropic.py reads GFS and ECMWF each alone every cycle; the card shows the tracks map, one line per model and a table
  function tropCard() {
    const st = M.st || {}, T = st.tc;
    const ok = !!(T && T.models && (T.models.gfs || T.models.ecmwf));
    $("tropCard").hidden = !ok;
    const tab = document.querySelector('#mjoTabs [data-s="trop"]'); if (tab) tab.hidden = !ok;
    if (!ok) return;
    if (T.fig) $("tropFig").src = `${CL}fig/tc_00.png?v=${encodeURIComponent(T.updated || st.updated)}`;
    $("tropFig").parentElement.hidden = !T.fig;
    const any = ["gfs", "ecmwf"].some((m) => T.models[m] && (T.models[m].systems || []).some((s) => s.tropical));
    $("tropChip").textContent = T.alert ? T.alert.replace(/\.?$/, ".") : any ? "حالة مدارية في التوقع، بعيدة عن الجزيرة حتى الآن" : "لا حالة مدارية في بحر العرب خلال ١٥ يومًا";
    $("tropChip").className = "osc-chip " + (T.alert || any ? "on" : "off");
    const L = T.lines || {};
    $("tropNow").innerHTML = ["gfs", "ecmwf"].filter((m) => L[m]).map((m) => `<div>${L[m]}</div>`).join("") + (T.joint ? `<div><b>${T.joint}</b></div>` : "");
    const NAME = { gfs: "الأمريكي", ecmwf: "الأوروبي" };
    const CLS = ["منطقة ضغط منخفض", "منخفض مداري", "منخفض مداري عميق", "عاصفة مدارية", "عاصفة مدارية شديدة", "إعصار", "إعصار شديد جدًا", "إعصار فائق"];
    const dd = (t) => fmtDayD.format(dOf(new Date(Date.parse(t + ":00:00Z") + 3 * 3600e3).toISOString().slice(0, 10)));
    const rows = [];
    for (const m of ["gfs", "ecmwf"]) {
      for (const s of ((T.models[m] || {}).systems || []).filter((x) => x.tropical).slice(0, 2)) {
        const nr = ["oman", "yemen", "jazan"].map((k) => s.near[k] ? `${s.near[k].name} ${num(s.near[k].km)} كم` : "").filter(Boolean).join("، ");
        const wet = (s.ksa || []).map((x) => x.name + (x.heavy ? " (قد تكون غزيرة)" : "")).join("، ") || "لا تصل رطوبتها مع رفع";
        rows.push(`<tr><td>${NAME[m]}</td><td>${dd(s.start)}</td><td>${CLS[s.peak.cls]}، ${num(Math.round(s.peak.p))} هكتوباسكال، ${num(s.peak.kt)} عقدة، ${dd(s.peak.t)}</td><td>${nr}</td><td>${wet}</td></tr>`);
      }
    }
    $("tropTblWrap").hidden = !rows.length;
    $("tropTbl").innerHTML = rows.length ? `<thead><tr><th>النموذج</th><th>التكوّن</th><th>الذروة</th><th>أقرب اقتراب</th><th>الأمطار في السعودية</th></tr></thead><tbody>${rows.join("")}</tbody>` : "";
  }

  // the explanation under the map names the shown model (the page's text is written for the German one)
  const RIV_H0 = {};
  function rivHintOf(id) {
    const t = RIV_H0[id] || (RIV_H0[id] = $(id).textContent);
    if (!RIV_EC()) return t;
    return t.replace("من النموذج الألماني وحده", "من النموذج الأوروبي وحده")
      .replace("إلى نهاية مداه (نحو أسبوع)", "إلى آخر يوم في خرائط الألماني لتُقارن الأيام نفسها" + (id === "rstHint" ? "، وبعد اليوم السادس كل ٦ ساعات كما يصدرها النموذج" : ""))
      .replace(/المعادلة نفسها دُرّبت على مكونات النموذج الأوروبي، وتُطبَّق.*?القادمة\./, "والمعادلة مدرَّبة على مكونات هذا النموذج نفسه.");
  }
  function rivCard() {
    const st = M.st, R = RIV(), rows = R && R.rows ? R.rows : [];
    $("rivCard").hidden = !rows.some((r) => r.g);
    if ($("rivCard").hidden) return;
    // the standardized anomaly view (Fahad, 11 Dec 2026, Dr. Khalid's method): riz_KK.png + the gate in sigmas
    // two views (Fahad 16 Dec 2026): the whole globe along the equator, and the Kingdom (the old regional frame,
    // rsa_KK.png); the anomaly view was removed
    const hasZ = !!R.sa;
    $("rivMode").hidden = !hasZ;
    const zm = () => hasZ && (rivCard.mode || "r") === "k";
    const hasG = () => !!(R.globe && R.globe.t && R.globe.t.length > 1 && window.SWRF_GLOBE && SWRF_GLOBE.ok);   // the turning globe (Fahad, 30 Dec 2026)
    $("rivMode").querySelector('[data-m="r"]').textContent = hasG() ? "الكرة الأرضية" : "النهر الجوي على خط الاستواء";
    const url = (k) => `${CL}fig/${RIV_PRE()}${zm() ? "rsa" : "riv"}_${String(k).padStart(2, "0")}.png?v=${encodeURIComponent(st.updated + (R.ver || ""))}`;   // ver: a hand redraw
    const AR = (t) => String(t).replace(/\d/g, (c) => "٠١٢٣٤٥٦٧٨٩"[c]).replace(".", "٫");
    const zLine = (r) => {
      const z = r.gz && r.gz.hj;
      if (z == null) return "";
      const a = AR(Math.abs(z).toFixed(1));
      const w = z >= 1 ? `فوق معتاده بانحراف ${a}، وهذه أيام أمطرت فيها الحجاز في ٣٦٪ من الحالات في الاختبار`
        : z >= 0.5 ? `فوق معتاده قليلًا (${a})` : z > -0.5 ? "قريب من معتاده لهذا الوقت من السنة"
        : `دون معتاده بانحراف ${a}`;
      return `<div>النهر عند ساحل جدة ومكة ${w}.</div>`;
    };
    const show = () => {
      const k = +$("rivDay").value || 0, r = rows[k] || {};
      $("rivHintZ").hidden = !zm(); $("rivHint").hidden = zm();
      // a day whose Kingdom picture is missing (its ECMWF read failed) falls back to the equator map
      const glb = hasG() && !zm();
      $("rivFig").hidden = glb; $("rivFig").style.display = glb ? "none" : "block"; $("rivCard").classList.toggle("gl-on", glb);
      if (GL.riv && !glb) GL.riv.hide(true);
      $("rivFig").onerror = zm() ? () => { $("rivFig").onerror = null; $("rivFig").src = url(k).replace("rsa_", "riv_"); } : null;
      if (glb) glRiver(R, st, r);
      else {
        $("rivFig").src = url(k);
        if (rows[k + 1]) { const n = new Image(); n.src = url(k + 1); }
      }
      $("rivDayLabel").textContent = r.d ? dayLab(r.d) : "";
      txRivAt(r.d);
      const fut = r.d && r.d > todayISO() ? " (توقع)" : "";
      $("rivNow").hidden = true;   // the verdict box under the map carries the day's line (16 Dec 2026)
      $("rivNow").innerHTML = (r.text ? `<div><b>${r.text}${fut}.</b></div>` : "<div>لا تتوفر بيانات لهذا اليوم.</div>")
        + ""
        + (R.first_text ? `<div>${R.first_text}.</div>` : "");
    };
    if (!rivCard.done) {
      rivCard.done = true;
      $("rivMode").addEventListener("click", (e) => {
        const b = e.target.closest("button[data-m]"); if (!b) return;
        rivCard.mode = b.dataset.m;
        $("rivMode").querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
        rivCard.show();
      });
      $("rivDay").max = Math.max(0, rows.length - 1); $("rivDay").value = todayIdx(R.days);
    }
    $("rivDay").max = Math.max(0, rows.length - 1);
    $("rivDay").oninput = show;
    $("rivDay")._tOf = (i) => rows[i] && rows[i].d && rows[i].d + "T15";
    rivCard.show = show;
    $("rivHint").textContent = rivHintOf("rivHint");
    show();
  }
  // the thunderstorm outlook along the river (Fahad, 25 Nov 2026, after Dr. Khalid's "Atmospheric River Tracking -
  // Thunderstorm Outlook": «ضيفها لتبويب الجوي لكن باستخدام الأوروبي»): rst_KK.png per day, the chance around the core
  function rstCard() {
    const st = M.st, R = RIV(), rows = R && R.rows ? R.rows : [];
    const n = rows.filter((r) => r.storm !== undefined).length ? rows.findLastIndex((r) => r.storm) + 1 : 0;
    $("rstCard").hidden = !n;
    if (!n) return;
    const AR = (t) => String(t).replace(/\d/g, (c) => "٠١٢٣٤٥٦٧٨٩"[c]).replace(".", "٫");
    const hp = (v) => String(v).padStart(2, "0");
    // every 3 hours since 28 Nov 2026 (Fahad: «العواصف الرعدية على مسار النهر خليها كل ٣ ساعات، مثل الرياح والرطوبة»):
    // rsth_KK_HH.webp at the IFS steps, one slider over all of them; the day pictures stay for older data
    const SF = [];
    (R.storm_hrs || []).forEach((hs, k) => (hs || []).forEach((x) => SF.push({ k, h: x.h, s: x.s, z: x.z })));
    const hm = SF.length > 0;
    const v = encodeURIComponent(st.updated + (R.ver || ""));
    const url = (i) => hm ? `${CL}fig/${RIV_PRE()}rsth_${hp(SF[i].k)}_${hp(SF[i].h)}.webp?v=${v}` : `${CL}fig/${RIV_PRE()}rst_${hp(i)}.png?v=${v}`;
    // the storms move on a light map the page draws itself (stormmove.js; Fahad, 30 Dec 2026); the pictures stay for data without it
    const mvIx = (i) => { const f = hm ? SF[i] : null; return f && rows[f.k] && R.move && R.move.t ? R.move.t.indexOf(`${rows[f.k].d}T${hp(f.h)}`) : -1; };
    const hasM = () => !!(window.SWRF_STORM && mvIx(0) >= 0 && R.move.t.length > 1 && GL.rstBad !== R.move);
    const mvDay = (t) => { const q = new Date(Math.round(t / 108e5) * 108e5); return `${fmtDay.format(dOf(q.toISOString().slice(0, 10))).replace("،", "")}، ${HR_LAB[q.getUTCHours()]}`; };
    const moving = (i) => {
      if (!GL.rst) GL.rst = SWRF_STORM.make($("rstMove"), { label: "حركة العواصف الرعدية ومسار مركزها",
        tap: glTap($("rstCard"), (la, lo) => { const v = GL.rst.value(la, lo); return v == null ? "" : `احتمال العاصفة ${v < 1 ? "دون ١" : num(v)}٪`; }) });
      $("rstCard")._globe = GL.rst; GL.rst.hide(false);
      const at = R.move;
      GL.rst.load(at, `${CL}fig/${at.f}?v=${v}`, { model: RIV_MODEL(), day: mvDay, fail: () => { GL.rstBad = at; rstCard(); } })
        .then((ok) => { if (ok && RIV() === R) say(); });
      const j = mvIx(i); if (j >= 0) GL.rst.to(SWRF_STORM.ms(at.t[j]));
    };
    const say = () => { const j = mvIx(+$("rstDay").value || 0); $("rstNow").innerHTML = j >= 0 && GL.rst.on() ? `<div><b>${GL.rst.say(j)}.</b></div>` : ""; };
    const show = () => {
      const mv = hasM();
      $("rstCard").classList.toggle("gl-on", mv); $("rstFig").hidden = mv; $("rstFig").style.display = mv ? "none" : "block";
      if (GL.rst && !mv) GL.rst.hide(true);
      const i = +$("rstDay").value || 0, f = hm ? SF[i] || SF[0] : null, k = f ? f.k : i, r = rows[k] || {};
      if (mv) moving(i); else $("rstFig").src = url(i);
      if (!mv && i + 1 < (hm ? SF.length : n)) { const im = new Image(); im.src = url(i + 1); }
      $("rstDayLabel").textContent = r.d ? dayLab(r.d) + (f ? `، ${f.h === 0 ? "" : "الساعة "}${HR_LAB[f.h]}` : "") : "";
      // the three Hijaz coast stretches of the panel (28 Nov 2026; the Arabian Sea core line was removed, Fahad)
      if (mv) { say(); return; }
      const z = f ? f.z : r.hijaz, s = f ? f.s : r.storm, c = r.core;
      const SECT = ["البوابة الشمالية (من رابغ إلى حقل)", "البوابة الوسطى (من الليث إلى رابغ)", "البوابة الجنوبية (من جازان إلى الليث)"];
      $("rstNow").innerHTML = z ? `<div><b>أعلى احتمال لعاصفة شديدة${f ? " في هذه الساعة" : ""}: ${z.map((v, i) => `${SECT[i]} ${(v || 0) < 1 ? "دون ١٪" : AR(v) + "٪"}`).join("، ")}.</b></div>`
        : s ? `<div><b>حول قلب النهر: أعلى احتمال لعاصفة شديدة ${AR(s[0])}٪، ومتوسطه ${AR(s[1])}٪.</b></div>`
        : (c ? "<div>قلب النهر خارج منطقة الحساب في هذا الوقت.</div>" : "<div>لا نهر واضحًا في هذا اليوم.</div>");
    };
    if (!rstCard.done) {
      rstCard.done = true;
      const k0 = Math.min(n - 1, todayIdx(R.days));
      if (hm) {
        $("rstDay").max = SF.length - 1;
        let i = Math.max(0, SF.findIndex((f) => f.k >= k0));
        if (R.days[k0] === todayISO()) {
          const H = new Date(Date.now() + 3 * 3600e3).getUTCHours();
          while (SF[i + 1] && SF[i + 1].k === SF[i].k && SF[i + 1].h <= H) i++;
        }
        $("rstDay").value = i;
        RIV_H0.rstHint = (RIV_H0.rstHint || $("rstHint").textContent).replace("لكل يوم كامل بتوقيت جرينتش إلى ١٤ يومًا",
          "كل ٣ ساعات (وبعد اليوم السادس كل ٦ ساعات كما يصدرها النموذج) إلى ١٤ يومًا، بمكونات العاصفة في تلك الساعة ومطر ١٢ ساعة قبلها و١٢ بعدها؛ اضغط ▶ لتتحرك الخريطة، والمس أي موضع لترى خطي الطول والعرض")
          .replace("مطر ٢٠ ملم فأكثر خلال ٢٥ كم في اليوم", "مطر ٢٠ ملم فأكثر خلال ٢٥ كم في ٢٤ ساعة");
      } else { $("rstDay").max = n - 1; $("rstDay").value = k0; }
    }
    $("rstDay").max = hm ? SF.length - 1 : n - 1;
    $("rstDay").oninput = show;
    $("rstDay")._tOf = (i) => { const f = hm ? SF[i] : null, r = rows[f ? f.k : i]; return r && r.d && r.d + "T" + (f ? hp(f.h) : "15"); };
    $("rstHint").textContent = hasM() ? rivHintOf("rstHint").replace("الخطوط الزرقاء حدود النهر الجوي.", "الفيروزي الخفيف هو النهر الجوي، والخط الداكن مسار مركز العواصف الرئيسية، ونقاطه مواضعه السابقة. والحركة بين ساعة وأخرى من ساعات النموذج تقدير منا.")
      .replace(/واللوحة تحت الخريطة تتبع ساحل الحجاز.*?ساحل الحجاز\. (?=دُرّب)/, "") : rivHintOf("rstHint");
    show();
  }
  // which ingredients of rain meet over each region, day by day (Fahad, 1 Jan 2027; rainmix.js draws it)
  const MIX_ENV = (d) => {        // the fifth one, the same for the whole Kingdom: the core of the warm event at 160 E or beyond
    const W = ((M.st.lowwarm || {}).pool || {}).wce, r = W && (W.rows || []).find((x) => x.d === d); if (!r) return null;
    return r.core == null ? { on: false, t: "البيئة المدارية: لا قلب واضح للحدث الدافئ في هذا اليوم" }
      : r.core >= 160 ? { on: true, t: "البيئة المدارية محفزة: قلب الحدث الدافئ عند ١٦٠ شرقًا أو أبعد" } : { on: false, t: "البيئة المدارية غير محفزة: قلب الحدث الدافئ قبل ١٦٠ شرقًا" };
  };
  function mixCard() {
    const A = M.st && M.st.mix_ec, card = $("mixCard");
    card.hidden = !(window.SWRF_MIX && window.SWRF_AIR && A && A.days && A.days.length && GL.mixBad !== A);
    if (card.hidden) return;
    if (!GL.mix) GL.mix = SWRF_MIX.make($("mixMove"), { label: "عناصر المطر المجتمعة على كل منطقة", tap: glTap(card, (la, lo) => GL.mix.value(la, lo)) });
    card._globe = GL.mix; card.classList.add("gl-on");
    const sl = $("mixDay"), dOfT = (t) => new Date(t).toISOString().slice(0, 10);
    const near = (t) => dOfT(Math.round((t - 15 * 36e5) / 864e5) * 864e5);
    sl.max = A.days.length - 1;
    if (mixCard.run !== A.days[0].d + A.days.length) { mixCard.run = A.days[0].d + A.days.length; sl.value = Math.max(0, A.days.findIndex((x) => x.d >= todayISO())); }
    const show = () => {
      const d = A.days[Math.min(sl.max, +sl.value || 0)].d, e = MIX_ENV(d);
      GL.mix.to(SWRF_MIX.ms(d)); $("mixDayLabel").textContent = dayLab(d);
      $("mixNow").innerHTML = e ? `<div class="mix-env"><i class="${e.on ? "on" : ""}"></i>${e.t}.</div>` : "";
    };
    sl.oninput = show; sl._tOf = (i) => A.days[i] && A.days[i].d + "T15";
    GL.mix.load(A, { model: "النموذج الأوروبي", day: (t) => fmtDay.format(dOf(near(t))).replace("،", ""), env: (t) => MIX_ENV(near(t)), fail: () => { GL.mixBad = A; mixCard(); } });
    show();
  }
  // «لوحة الحكم» (Fahad, 2 Jan 2027): one verdict for each region and day, with its hour, its reason and how often days like
  // it did rain (server/climate/verdict.py); nothing is decided here, the page only writes it
  const VD_COL = { sure: "#e0523f", watch: "#eec27f" }, VD_W = ["رفع", "رطوبة عميقة", "نهر جوي", "أخدود"];
  function vdCard() {
    const A = M.st && M.st.vd_ec, card = $("vdCard"), T = todayISO();
    const days = ((A && A.days) || []).filter((x) => x.d >= T);
    // an old run says nothing about today: the card waits for the next one
    card.hidden = !(window.SWRF_AIR && window.SWRF_MIX && days.length && vdCard.bad !== A);
    if (card.hidden) return;
    const ofs = (d) => Math.round((Date.parse(d) - Date.parse(T)) / 864e5), pick = (x, s) => Object.keys(x.r).filter((n) => x.r[n].s === s).sort((a, b) => x.r[b].p - x.r[a].p);
    const top = (x) => pick(x, "sure").length ? "sure" : pick(x, "watch").length ? "watch" : "no";
    const WD = new Intl.DateTimeFormat("ar-SA-u-ca-gregory-nu-arab", { timeZone: "UTC", weekday: "long" });
    const name = (d) => ofs(d) === 0 ? "اليوم" : ofs(d) === 1 ? "غدًا" : WD.format(dOf(d));
    const hr = (h) => `من ${HR_LAB[h[0] % 24]} إلى ${HR_LAB[h[1] % 24]}`;
    const tenth = (p) => Math.min(9, Math.max(1, Math.floor(p / 10))), ten = (p) => `${num(tenth(p))} من ١٠`;      // never rounded up
    const SHORT = { "المدينة المنورة": "المدينة", "مكة المكرمة": "مكة والطائف", "ساحل المدينة المنورة": "ساحل ينبع", "ساحل مكة المكرمة": "ساحل جدة" }, nm = (n) => SHORT[n] || n;
    if (!days.some((x) => x.d === vdCard.d)) vdCard.d = (days.find((x) => top(x) === "sure") || days.find((x) => top(x) === "watch") || days[0]).d;
    const show = () => {
      const x = days.find((q) => q.d === vdCard.d), S = pick(x, "sure"), W = pick(x, "watch"), N = pick(x, "no");
      $("vdDays").innerHTML = days.map((q) => `<button type="button" role="tab" aria-selected="${q === x}" class="${q === x ? "on" : ""}" data-d="${q.d}"><b>${name(q.d)}</b><i class="${top(q)}"></i></button>`).join("");
      $("vdDays").querySelectorAll("button").forEach((b) => { b.onclick = () => { vdCard.d = b.dataset.d; show(); }; });
      const on = name(x.d) === "اليوم" || name(x.d) === "غدًا" ? name(x.d) : "يوم " + name(x.d);
      $("vdAns").textContent = S.length ? `مطر مؤكد ${on} على ${arList(S.map(nm))}${W.length ? `، وأقوى المتابعة على ${arList(W.slice(0, 2).map(nm))}` : ""}.`
        : W.length && x.r[W[0]].p < 30 ? `لا مطر مؤكدًا ${on}، بل فرص ضعيفة، أقواها على ${arList(W.slice(0, 2).map(nm))}.`
        : W.length ? `لا مطر مؤكدًا ${on}، والمتابعة على ${arList(W.slice(0, 4).map(nm))}${W.length > 4 ? " وغيرها" : ""}.` : `المطر مستبعد ${on} على كل المناطق.`;
      const row = (n) => {
        const r = x.r[n], has = VD_W.filter((_, k) => r.on[k]), no = VD_W.filter((_, k) => !r.on[k]);
        const why = !has.length ? "العناصر كلها دون حدودها، وبعضها قريب منها" : `${has.length === 1 ? "فيها" : "يجتمع فيها"} ${has.join(" و")}${no.length ? `، وينقصها ${no.join(" و")}` : ""}`;
        const ch = r.pv == null ? "" : r.p - r.pv >= 20 ? " وارتفعت الثقة عن أمس." : r.pv - r.p >= 20 ? " وتراجعت الثقة عن أمس." : "";
        return `<div class="vd-row ${r.s}"><div class="vd-r1"><b>${nm(n)}</b>${r.h ? `<em>${hr(r.h)}</em>` : ""}<span>${ten(r.p)}</span></div><p>${why}.${ch}</p></div>`;
      };
      const weak = W.filter((n) => x.r[n].p < 30), far = x.lead > 3 && W.length ? `<p class="vd-far">لا نؤكد حالة قبل ثلاثة أيام منها، والساعة تتحدد عندها.</p>` : "";
      $("vdList").innerHTML = (S.length ? `<h4><i class="sure"></i>مؤكد</h4>${S.map(row).join("")}` : "") + (W.length ? `<h4><i class="watch"></i>متابعة</h4>${far}${W.filter((n) => x.r[n].p >= 30).map(row).join("")}${weak.length ? `<div class="vd-row"><p>${weak.length === W.length ? "" : "و"}فرص أضعف من ٣ من ١٠ على ${arList(weak.map(nm))}.</p></div>` : ""}` : "")
        + (N.length ? `<h4><i class="no"></i>مستبعد</h4><p class="vd-no">${arList(N.map(nm))}.</p>` : "");
      vdMap(x, nm, ten);
    };
    $("vdHint").textContent = VD_HINT;
    show();
  }
  // the three coasts' names stand over the sea with a line to their strip; the interior of Makkah moves off its coast
  const VD_AT = { "ساحل تبوك": ["", 25.75, 35.75, 26.6, 36.4], "ساحل المدينة المنورة": ["", 23.75, 36.55, 24.3, 38], "ساحل مكة المكرمة": ["", 21.6, 36.95, 21.6, 39.1], "مكة المكرمة": ["", 22.1, 41.5], "الباحة": ["", 19.55, 37.9, 20.15, 41.35] };
  const VD_H = (h) => `${num(h % 12 || 12)}${h % 24 < 12 ? "ص" : "م"}`;
  const VD_HINT = "الحكم من عناصر المطر في النموذج الأوروبي: الرفع، والرطوبة، والنهر الجوي، والأخدود، مع رفع الجو الأعلى ورطوبته، لا من مطر النموذج نفسه. ويتجدد مع كل تحديث له صباحًا ومساءً. والمطر هنا ١ ملم فأكثر على عُشر المنطقة أو أكثر، و«٨ من ١٠» تعني أن المطر نزل في ٨ من كل ١٠ حالات تشبه هذه. مؤكد: ٨ من ١٠ فأكثر، قبل الحالة بثلاثة أيام أو أقل، وبعد أن أيّده تشغيل اليوم السابق. ومستبعد: أقل من ١ من ١٠. اختُبر كل موسم من الموسمين الماضيين، نوفمبر إلى مارس، بحكم ضُبط على الموسم الآخر: صدق «مؤكد» في ٦٩٪ من حالاته في موسم ٢٠٢٤–٢٠٢٥ القليل المطر، و٩٢٪ في موسم ٢٠٢٥–٢٠٢٦، ونزل المطر في نحو ٣٢٪ من حالات المتابعة، وفي ١٪ من حالات الاستبعاد. والمؤكد يلتقط نحو ربع حالات المطر، وأكثر الباقي يقع في المتابعة. والساعات تسع ساعات تضم في المتوسط ٦٠٪ من مطر اليوم، ولا تُكتب قبل الحالة بأكثر من ثلاثة أيام لأن دقتها تضعف. وقد يقع مطر محلي محدود على جبل أو ساحل في منطقة مستبعدة.";
  async function vdMap(x, nm, ten) {
    let B, Z; try { [B, Z] = await Promise.all([SWRF_AIR.base(), vdMap.z || (vdMap.z = fetch("vd-base.json?v=1").then((r) => { if (!r.ok) throw new Error("vd-base"); return r.json(); }).catch((e) => { vdMap.z = null; throw e; }))]); } catch (e) { $("vdMap").hidden = true; return; }
    if (vdCard.d !== x.d) return;
    const [W, N, kx, ky] = B.geo, F = { ...B.fill, ...Z }, P = { ...SWRF_MIX.NAME, ...VD_AT };
    const lab = Object.keys(x.r).filter((n) => P[n]).map((n) => {
      const [, la, lo, la2, lo2] = P[n], r = x.r[n], X = (lo - W) * kx, Y = (N - la) * ky, w = r.s === "no" ? 0 : 1, t = nm(n);
      const ln = la2 ? `<line x1="${X + (w ? 40 : 28)}" y1="${Y}" x2="${(lo2 - W) * kx}" y2="${(N - la2) * ky}" stroke="#3f4f5c" stroke-width="1.2"/>` : "";
      const bw = Math.max(t.length * 12 + 18, r.h ? 84 : 72);
      return ln + (w ? `<rect x="${X - bw / 2}" y="${Y - 25}" width="${bw}" height="50" rx="10" fill="#fcfbf8" fill-opacity=".95"/><text x="${X}" y="${Y - 4}" font-size="21" font-weight="700" fill="#13293d">${t}</text><text x="${X}" y="${Y + 18}" font-size="17" font-weight="700" fill="${r.s === "sure" ? "#b8321f" : "#8a5a12"}">${r.h ? VD_H(r.h[0]) + "–" + VD_H(r.h[1]) : ten(r.p)}</text>`
        : `<text x="${X}" y="${Y + 6}" font-size="17" fill="#6d767e">${t}</text>`);
    }).join("");
    const fill = Object.keys(x.r).filter((n) => F[n] && x.r[n].s !== "no").map((n) => `<path d="${F[n]}" fill="${VD_COL[x.r[n].s]}" fill-opacity="${x.r[n].s === "sure" ? .86 : Math.min(.95, .22 + x.r[n].p / 90).toFixed(2)}" fill-rule="evenodd"/>`).join("");
    $("vdMap").hidden = false;
    $("vdMap").innerHTML = `<svg viewBox="0 0 ${B.w} ${B.h}" role="img" aria-label="${$("vdAns").textContent}"><defs><clipPath id="vdLand"><path d="${B.land}" clip-rule="evenodd"/></clipPath></defs>
      <rect width="${B.w}" height="${B.h}" fill="#fcfbf8"/><path d="${B.land}" fill="#efe9dc" fill-rule="evenodd"/><g clip-path="url(#vdLand)"><image href="${B.relief.src}" width="${B.w}" height="${B.h}" preserveAspectRatio="none" opacity=".2" style="mix-blend-mode:multiply"/></g>
      ${fill}<path d="${B.bord}" fill="none" stroke="#9a9282" stroke-opacity=".6"/><path d="${B.land}" fill="none" stroke="#8b9698"/><path d="${B.reg}" fill="none" stroke="#3f4f5c" stroke-opacity=".6" stroke-width="1.3"/>
      <g text-anchor="middle" direction="rtl" font-family="IBM Plex Sans Arabic,Tahoma,sans-serif">${lab}</g></svg>`;
  }
  // the trough meeting the moisture, 15 days of ECMWF (Fahad, 2 Jan 2027; meetmap.js draws it from ecmeet.webp); without the
  // block or the file the card is not shown
  function meetCard() {
    const A = M.st && M.st.meet_ec, card = $("meetCard");
    card.hidden = !(window.SWRF_MEET && A && A.t && A.t.length > 1 && GL.meetBad !== A);
    if (card.hidden) return;
    const day = (t) => { const q = new Date(Math.round(t / 108e5) * 108e5); return `${fmtDay.format(dOf(q.toISOString().slice(0, 10))).replace("،", "")}، ${HR_LAB[q.getUTCHours()]}`; };
    if (!GL.meet) GL.meet = SWRF_MEET.make($("meetMove"), { label: "محور الأخدود ورطوبة الهواء والرياح التي تسوقها",
      tap: glTap(card, (la, lo) => { const v = GL.meet.value(la, lo); if (v && v.g != null) return `ماء الهواء ${num(v.q)} ملم، و${v.g >= 1 ? "الهواء يتقارب ويصعد" : v.g <= -1 ? "الهواء يتشتت ويهبط" : "لا تقارب واضحًا ولا تشتت"}`; return v ? `ماء الهواء ${num(v.q)} ملم، و${Math.hypot(v.u, v.v) < 3 ? "الرياح خفيفة" : v.v > 3 ? "الرياح جنوبية" : v.v < -3 ? "الرياح شمالية" : v.u > 0 ? "الرياح غربية" : "الرياح شرقية"}` : ""; }) });
    card._globe = GL.meet; card.classList.add("gl-on");
    const sl = $("meetDay"), T = A.t.map(SWRF_MEET.ms);
    const show = () => {
      const i = Math.min(sl.max, +sl.value || 0), t = A.t[i], h = +t.slice(11), lead = (T[i] - T[0]) / 864e5;
      // the trough nearest to the Kingdom at this hour, by where its axis crosses 27 N
      const x = A.ax[i].map((a) => a[1] - 4 * a[2]).filter((q) => q > 20 && q < 60).sort((a, b) => Math.abs(a - 43) - Math.abs(b - 43))[0];
      const at = x == null ? "لا أخدود واضحًا قرب المملكة" : x < 36 ? "الأخدود غرب المملكة" : x <= 50 ? "الأخدود فوق المملكة" : "الأخدود شرق المملكة";
      const cv = A.c && M.meetLayer === "conv", cs = cv ? A.c.sh[i] : 0, cr = cv ? A.c.rg[i] : [];
      const r = A.rg[i], s = A.sh[i], on = cv ? (cs >= 5 ? `، ويتقارب الهواء فوق رطوبة كافية على ${num(cs)}٪ منها${cr.length ? "، أوسعها " + arList(cr.slice(0, 4)) : ""}` : "، ولا تقارب يُذكر فوق رطوبة كافية") : s >= 5 ? `، وأمامه رطوبة ورياح جنوبية على ${num(s)}٪ منها${r.length ? "، أوسعها " + arList(r.slice(0, 4)) : ""}` : x == null ? "" : "، ولا يلتقي فوقها برطوبة تُذكر";
      GL.meet.to(T[i]); $("meetNow").innerHTML = `<div><b>${at}${on}.</b>${lead > 7 ? " هذه إشارة مبكرة قد يتغير موضعها وموعدها." : lead > 5 ? " والموضع تقريبي لبعد اليوم." : ""}</div>`;
      $("meetDayLabel").textContent = dayLab(t.slice(0, 10)) + `، ${h === 0 ? "" : "الساعة "}${HR_LAB[h]}`;
    };
    const seg = $("meetLayer"), bs = seg.querySelectorAll("button");
    seg.hidden = !A.c; if (!A.c) M.meetLayer = "wind";
    const layer = (l) => { M.meetLayer = l; bs.forEach((b) => b.classList.toggle("on", b.dataset.l === l)); GL.meet.mode(l).then((ok) => { if (!ok && M.meetLayer === "conv") { seg.hidden = true; layer("wind"); } }); show(); };
    bs.forEach((b) => { b.onclick = () => layer(b.dataset.l); });
    sl.max = A.t.length - 1;
    if (meetCard.run !== A.t[0]) {        // a new run: the frame of this hour
      meetCard.run = A.t[0];
      const now = new Date(Date.now() + 3 * 3600e3).toISOString().slice(0, 13);
      sl.value = Math.max(0, A.t.findLastIndex((t) => t <= now));
    }
    sl.oninput = show; sl._tOf = (i) => A.t[i];
    const ver = "?v=" + encodeURIComponent(M.st.updated + (A.ver || ""));
    GL.meet.load(A, `${CL}fig/${A.f}${ver}`, { model: "النموذج الأوروبي", day, conv: A.c && `${CL}fig/${A.c.f}${ver}`, fail: () => { GL.meetBad = A; meetCard(); } });
    layer(M.meetLayer || "wind");
  }
  // the rising and sinking air (Fahad, 1 Jan 2027: «اعتمد هذا»): the page draws it itself (airmove.js) from ecair.webp;
  // without the block or the file the card is not shown
  function airCard() {
    const A = M.st && M.st.air_ec, card = $("airCard");
    card.hidden = !(window.SWRF_AIR && A && A.t && A.t.length > 1 && GL.airBad !== A);
    if (card.hidden) return;
    const day = (t) => { const q = new Date(Math.round(t / 108e5) * 108e5); return `${fmtDay.format(dOf(q.toISOString().slice(0, 10))).replace("،", "")}، ${HR_LAB[q.getUTCHours()]}`; };
    if (!GL.air) GL.air = SWRF_AIR.make($("airMove"), { label: "حركة الهواء: أين يتجمع ويصعد وأين يتفرق ويهبط",
      tap: glTap(card, (la, lo) => { const v = GL.air.value(la, lo); return v == null ? "" : v >= 1 ? "الهواء يصعد" : v <= -1 ? "الهواء يهبط" : "لا صعود واضح ولا هبوط"; }) });
    card._globe = GL.air; card.classList.add("gl-on");
    const sl = $("airDay"), i0 = () => Math.min(sl.max, +sl.value || 0);
    const say = () => { $("airNow").innerHTML = GL.air.on() ? `<div><b>${GL.air.say(i0())}.</b></div>` : ""; };
    const show = () => {
      const i = i0(), t = A.t[i], h = +t.slice(11);
      GL.air.to(SWRF_AIR.ms(t)); say();
      $("airDayLabel").textContent = dayLab(t.slice(0, 10)) + `، ${h === 0 ? "" : "الساعة "}${HR_LAB[h]}`;
    };
    sl.max = A.t.length - 1;
    if (airCard.run !== A.t[0]) {        // a new run: the frame of this hour
      airCard.run = A.t[0];
      const now = new Date(Date.now() + 3 * 3600e3).toISOString().slice(0, 13);
      sl.value = Math.max(0, A.t.findLastIndex((t) => t <= now));
    }
    sl.oninput = show; sl._tOf = (i) => A.t[i];
    GL.air.load(A, `${CL}fig/${A.f}?v=${encodeURIComponent(M.st.updated + (A.ver || ""))}`, { model: "النموذج الأوروبي", day, fail: () => { GL.airBad = A; airCard(); } })
      .then((ok) => { if (ok) say(); });
    show();
  }
  function tpCard() {
    const st = M.st, R = st.rsflow, rows = R && R.rows ? R.rows : [];
    $("tpCard").hidden = !rows.some((r) => r.inland_share != null);
    if ($("tpCard").hidden) return;
    const ext = R.in_extent || [32.5, 51.5, 14, 32.5];
    const LV = { none: "الطاقة محصورة على البحر والساحل ولم تدخل الداخل", start: "بداية دخول لطاقة البحر نحو الداخل",
      clear: "توغّل واضح لطاقة البحر داخل الجزيرة، ومعه تزيد فرصة مطر واسع في الداخل" };
    const ver = encodeURIComponent(st.updated + ((st.rsflow && st.rsflow.ver) || ""));
    const H0 = tpCard.h0 || (tpCard.h0 = $("tpHint").textContent);
    // the dark map (Fahad, 3 Dec 2026): the verdict above the map and the colour key under it, as on the other maps
    const dkTp = !!(st.figs && st.figs.rsc);
    $("tpLegend").hidden = !dkTp;
    if (dkTp) $("tpLegend").innerHTML = legendHTML(st.figs.rsc);
    $("tpNow").classList.toggle("mapv-box", dkTp);
    // a zero share in words, not «٠٪» (4 Dec 2026: «تغطي ٠٪» and «نحو ٠ جول/كجم» read as a missing number)
    const insTxt = (v) => (v || 0) >= 0.5 ? `الطاقة المتصلة بالبحر تغطي ${num(v, 1)}٪ من نجد والقصيم والوسطى`
      : "لا تتصل طاقة البحر بنجد والقصيم والوسطى";
    const show = () => convTimeline("tp", "rsc", R, rows, ver, (k, r, o) => {
      const fut = r.d && r.d > todayISO() ? " (توقع)" : "";
      const mdl = r.src === "gfs" ? "من النموذج الأمريكي" : "من النموذج الأوروبي";
      // the faint winds came from ICON 19-22 Dec 2026 only
      const wnd = (t) => r.wind === "icon" ? t.replace("الخطوط الباهتة الرياح القريبة من السطح", "الخطوط الباهتة الرياح القريبة من السطح من النموذج الألماني") : t;
      if (o) {
        $("tpHint").textContent = wnd(H0).replace("من النموذج الأوروبي، أعلى قيمها بين ١٢ ظهرًا و٦ مساءً", "من النموذج الأمريكي في الساعة المعروضة بتوقيت مكة، كل ٣ ساعات ليلًا ونهارًا")
          + " اضغط ▶ لتتحرك الخريطة كل ٣ ساعات، أو حرّك المؤشر. وحكم اليوم محسوب على ساعات العصر.";
        $("tpNow").innerHTML = `<div><b>في هذه الساعة${fut}: ${insTxt(o.ins)}.</b></div>`;   // the day's verdict: the box under the map
        return;
      }
      $("tpHint").textContent = wnd(H0).replace("من النموذج الأوروبي", mdl);
      $("tpNow").innerHTML = r.inland_share == null ? "<div>لا تتوفر خريطة لهذا اليوم.</div>"
        : `<div><b>${LV[r.inland] || ""}${fut}.</b></div><div>${insTxt(r.inland_share)}.</div>`;
    });
    if (!tpCard.done) {
      tpCard.done = true;
      const LVZ = [1, 1.5, 2, 3], sc = $("tpScroll"), inner = $("tpInner"), img = $("tpFig");
      let z = 0, pt = null;
      const zoom = (d) => {
        const nz = Math.max(0, Math.min(LVZ.length - 1, z + d)); if (nz === z) return;
        const cx = (sc.scrollLeft + sc.clientWidth / 2) / sc.scrollWidth, cy = (sc.scrollTop + sc.clientHeight / 2) / sc.scrollHeight;
        if (z === 0) sc.style.height = sc.clientHeight + "px";
        z = nz; inner.style.width = LVZ[z] * 100 + "%"; inner.dataset.z = z;
        if (z === 0) sc.style.height = "";
        const fx = pt ? pt[0] : cx, fy = pt ? pt[1] : cy;
        sc.scrollLeft = fx * sc.scrollWidth - sc.clientWidth / 2; sc.scrollTop = fy * sc.scrollHeight - sc.clientHeight / 2;
        $("tpIn").disabled = z === LVZ.length - 1; $("tpOut").disabled = z === 0;
      };
      $("tpIn").onclick = () => zoom(1); $("tpOut").onclick = () => zoom(-1);
      img.addEventListener("click", (ev) => {
        const r = img.getBoundingClientRect(), fx = (ev.clientX - r.left) / r.width, fy = (ev.clientY - r.top) / r.height;
        if (fx < 0 || fx > 1 || fy < 0 || fy > 1) return;
        pt = [fx, fy];
        const [w, e, s, n] = ext, lon = w + fx * (e - w), lat = n - fy * (n - s);
        sndTap("tp", lat, lon);
        const pin = $("tpPin"); pin.hidden = false; pin.style.left = fx * 100 + "%"; pin.style.top = fy * 100 + "%";
        const txt = `${lat.toFixed(4)}, ${lon.toFixed(4)}`, box = $("tpCoord"); box.hidden = false;
        box.innerHTML = `<span>خط العرض <b>${AR_DIG(lat.toFixed(2))}</b> شمالًا، خط الطول <b>${AR_DIG(lon.toFixed(2))}</b> شرقًا</span><button type="button">نسخ</button>`;
        box.querySelector("button").onclick = async (e2) => {
          try { await navigator.clipboard.writeText(txt); e2.target.textContent = "نُسخت"; } catch (_) { e2.target.textContent = "تعذّر النسخ"; }
          setTimeout(() => { e2.target.textContent = "نسخ"; }, 1500);
        };
      });
    }
    show();
  }

  // "after 3 days" with the Arabic number agreement
  function after(k) { return k === 1 ? "بعد يوم" : k === 2 ? "بعد يومين" : k <= 10 ? `بعد ${num(k)} أيام` : `بعد ${num(k)} يومًا`; }

  // the upper (200 hPa) warm/cold event map was removed on 25 Nov 2026 (Fahad, after Dr. Khalid: «نحتاج فقط السطحية»);
  // the low-level event and its convective energy are two tabs, each with its own map
  const LW_HINT = "الحدث الدافئ والبارد قرب الأرض: حرارة الهواء ورطوبته معًا عند ٢ متر و٨٠٠ هكتوباسكال مقارنة بمعدل التاريخ (٢٠٢١-٢٠٢٥)، الثالثة عصرًا. الأحمر بيئة تهيئ للحمل العميق، والأزرق حدث بارد يكبته، والخطوط البيضاء الرياح عند ٨٠٠ هكتوباسكال. اختُبر على ٣٨٢ يومًا حول مكة وتهامة والطائف: في الحدث البارد (١ سالب أو أقل) لم يبلغ المطر ٢٠ ملم في أي يوم، فهو يلغي المطر في التقرير، أما الدافئ فمعزز يرفع الثقة مع المكونات الأخرى ولا يصنع مطرًا وحده. المس أي موضع لترى خط العرض وخط الطول.";
  const LWD_HINT = "تغير مؤشر الحدث الدافئ والبارد قرب الأرض خلال ٢٤ ساعة حتى الثالثة عصرًا. المرجاني اشتداد الحدث الدافئ أو ضعف البارد، والفيروزي العكس.";
  const LWE_HINT = "طاقة الحمل في الحدث: مؤشر الحدث الدافئ والبارد قرب الأرض مضروبًا في جذر طاقة عدم الاستقرار (من ١٨٠ هكتوباسكال فوق الأرض إلى سطحها)، الثالثة عصرًا. الأحمر الداكن حدث دافئ معه طاقة عالية، أي هواء مهيأ للحمل العميق، والأزرق حدث بارد يكبت الحمل مهما كانت الطاقة. في اختبارنا لم تُضف الطاقة إلى المؤشر وحده إلا قليلًا، فهي تبيّن أين تتركز الطاقة داخل الحدث الدافئ. المس أي موضع لترى خط العرض وخط الطول.";
  // the index of a page day in the low-level event's own list of days
  const lwIdx = (st, k) => { const lw = st.lowwarm; const i = lw && lw.days ? lw.days.indexOf((st.days || [])[k]) : -1; return String(Math.max(0, i)).padStart(2, "0"); };
  // the dark regional maps (Fahad, 3 Dec 2026): on once the server draws them (its colour keys come with them)
  const darkMaps = (st) => !!(st && st.figs && st.figs.lw);
  // the verdict line above a map: a coloured dot (blue supports rain, orange holds it back, grey neutral) and a sentence
  function mapVerdict(id, tone, text, sub) {
    const el = $(id);
    if (!el) return;
    if (DV_MAPV.has(id)) { el.hidden = true; return; }   // the verdict box under the map says it (16 Dec 2026)
    el.hidden = !text;
    if (text) el.innerHTML = `<i class="${tone || "mid"}"></i><span>${text}${sub ? `<small>${sub}</small>` : ""}</span>`;
  }
  const arList = (a) => a.length <= 1 ? a.join("") : a.slice(0, -1).join("، ") + " و" + a[a.length - 1];
  // the low-level event over the Kingdom's regions on a day: warm (1 or more) and cold (-1 or less)
  function lwVerdict(st, k, lay) {
    const lw = st.lowwarm, R = lw && lw.regions;
    const i = lw && lw.days ? lw.days.indexOf((st.days || [])[k]) : -1;
    if (!R || i < 0) return mapVerdict("lwV", "", "");
    const val = (n) => lay === "lwd" ? (i > 0 && R[n][i - 1] != null ? R[n][i] - R[n][i - 1] : null) : R[n][i];
    const names = Object.keys(R).filter((n) => val(n) != null);
    const lim = lay === "lwd" ? 0.8 : 1;
    const up = names.filter((n) => val(n) >= lim).sort((a, b) => val(b) - val(a));
    const dn = names.filter((n) => val(n) <= -lim).sort((a, b) => val(a) - val(b));
    const cut = (a) => a.length > 4 ? arList(a.slice(0, 3).concat([`${num(a.length - 3)} مناطق أخرى`])) : arList(a);
    if (lay === "lwd") {
      if (!up.length && !dn.length) return mapVerdict("lwV", "mid", "لا تغير يذكر فوق المملكة خلال ٢٤ ساعة");
      return mapVerdict("lwV", up.length >= dn.length ? "dry" : "wet",
        up.length ? `يشتد الدفء فوق ${cut(up)}` : `يزداد البرود فوق ${cut(dn)}`,
        up.length && dn.length ? `ويزداد البرود فوق ${cut(dn)}` : "");
    }
    if (!up.length && !dn.length) return mapVerdict("lwV", "mid", "محايد فوق المملكة: لا حدث دافئ ولا بارد");
    if (up.length) return mapVerdict("lwV", "dry", `حدث دافئ فوق ${cut(up)}`, dn.length ? `وحدث بارد فوق ${cut(dn)}` : "");
    return mapVerdict("lwV", "wet", `حدث بارد فوق ${cut(dn)}`, "");
  }
  // a card taken off the page (data-sec="off") loads no picture: since 30 Dec 2026 the nightly run does not draw them
  const offCard = (id) => $(id).dataset.sec === "off";
  function mjoShow() {
    const st = M.st, k = M.day, lay = M.layer;
    const lw = st.lowwarm && st.lowwarm.days && st.lowwarm.days.length ? st.lowwarm : null;
    $("lwCard").hidden = !lw;
    if (!lw || offCard("lwCard")) return;
    const url = `${CL}fig/${lay}_${lwIdx(st, k)}.png?v=${encodeURIComponent(st.updated)}`;
    $("mjoFig").src = url; $("mjoFigLink").href = url;
    $("mjoHint").textContent = lay === "lwd" ? LWD_HINT : LW_HINT;
    const dk = darkMaps(st);
    $("mjoFigWrap").classList.toggle("dk", dk); $("mjoFigWrap").classList.toggle("lw-mid", !dk);
    lwVerdict(st, k, lay);
    $("lwLegend").hidden = !(dk && st.figs[lay]);
    if (dk && st.figs[lay]) $("lwLegend").innerHTML = legendHTML(st.figs[lay]);
    // the 800 hPa streamlines on their own see-through picture, shown on request (Fahad, 3 Dec 2026)
    $("lwTools").hidden = !dk;
    const fl = $("lwFlowImg"), on = dk && !!M.lwFlow;
    $("lwFlow").setAttribute("aria-pressed", on ? "true" : "false");
    $("lwFlow").textContent = on ? "إخفاء خطوط الرياح" : "إظهار خطوط الرياح";
    $("lwFlow").onclick = () => { M.lwFlow = !M.lwFlow; mjoShow(); };
    fl.hidden = !on;
    if (on) fl.src = `${CL}fig/lwf_${lwIdx(st, k)}.png?v=${encodeURIComponent(st.updated)}`;
    const d = st.days[k];
    $("mjoDayLabel").textContent = d ? dayLab(d) : "";
  }


  // the warm pool around the globe (Fahad, 11 Dec 2026, after Dr. Khalid's two SCORPION maps: the warm/cold event index
  // at 2 m / 800 hPa over 45 N-45 S with the MJO sectors, its change, and the equatorial Indian Ocean wind at 800 hPa).
  // Maps fig/lwG_KK (index), wce_KK (core), lwc_KK (energy) and the turning globe of the core (fig/wcg.webp, globe.js); the tested reading st.lowwarm.pool.read
  const POOL_HINT = {
    lwG: "مؤشر الحدث الدافئ والبارد: التقاء الهواء عند ٨٠٠ مضروبًا في دفء الهواء ورطوبته قرب الأرض. المرجاني حيث يلتقي الهواء الدافئ الرطب ويصعد فتتكون السحب العميقة، والفيروزي حيث يهبط فيكبتها. حين يقوى المرجاني في القطاعين الغربيين (المحيط الهادئ والأمريكتين) يكون الأسبوع بعد ٣ إلى ٥ أيام أكثر مطرًا عندنا (٥١٪ مقابل ٢٦٪ في اختبار خمسة مواسم).",
    wce: "الحدث حول قلب التذبذب: الدائرة البيضاء مركز القلب، والخط النبيذي المتقطع طاقة الحمل المقترنة بالحدث، والأسهم رياح ٨٠٠، والمرجاني حدث دافئ والفيروزي بارد. وعلى اليمين المؤشر على خط الاستواء لأيام التوقع، والخط الكحلي مسار القلب: يبقى القلب في غلافه حتى يصير غلاف آخر أقوى منه بمرتين. القلب فوق المحيط الهندي والقارة البحرية والتذبذب كابح: الأسبوع بعد ٣ إلى ٧ أيام ممطر عندنا في ٢٣٪ إلى ٢٦٪ من المرات فقط، وحين يعبر شرق ١٤٠ شرقًا ترتفع إلى ٣١٪ إلى ٣٩٪، ومع تذبذب داعم إلى ٥٣٪ إلى ٥٨٪.",
    gl: "قلب الحدث الدافئ على الكرة الأرضية كما في مقاطعنا: المرجاني حدث دافئ يصعد فيه الهواء وتنشط السحب الماطرة، والفيروزي بارد يكبتها. الدائرة المرجانية مركز القلب، والنقاط خلفها مواضعه في الأيام السابقة، والخط الأبيض المتقطع خط الطول ١٦٠ شرقًا: عبوره شرقًا إشارة بداية أثر القلب على المملكة. وحين يختفي القلب من موضع ويظهر في آخر فقد انتقل إلى غلاف أقوى، وقد يخلو يوم من قلب واضح. اضغط ▶ لتتبعه الكرة يومًا بعد يوم، واسحبها بإصبعك لتديرها، والمس أي موضع لترى خطي الطول والعرض وقيمة المؤشر فيه. من النموذج الأمريكي.",
    lwc: "طاقة الحمل تحت الحدث: المرجاني طاقة تتحول إلى سحب عميقة، والفيروزي طاقة مكبوتة.",
  };
  const P = { layer: "lwG" };
  const lonLab = (i) => { const l = ((i % 360) + 360) % 360; return l === 0 || l === 180 ? `${num(l)}°` : l < 180 ? `${num(l)} شرقًا` : `${num(360 - l)} غربًا`; };
  const latLab = (j) => j === 0 ? "خط الاستواء" : j > 0 ? `${num(j)} شمالًا` : `${num(-j)} جنوبًا`;
  const sgn = (x, d = 1) => (x < 0 ? "−" : "+") + AR_DIG(Math.abs(x).toFixed(d));
  // the equatorial Indian Ocean wind (Fahad 14 Dec 2026): 850 hPa, up to four months of analyses + the run's days,
  // window chips (month / 3 / 4 months), a day slider that reads the chosen day, and a plain note under it
  const UW = { win: 120, sel: null };
  const MON_EN = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  // one strip drawer for both oceans: o = {box, p (id prefix), S (window/selection), all [[d, v]...], d0, title, note, lim}
  function windStrip(o) {
    const all = o.all || [], UW = o.S, d0 = o.d0, p = o.p;
    if (all.length < 5) return;
    const box = $(o.box);
    const iT = Math.max(0, all.findIndex((x) => x[0] >= d0));
    const nPast = all.filter((x) => x[0] <= d0).length;
    const wins = [30, 90, 120].filter((w, i) => i === 0 || nPast > [30, 90, 120][i - 1] + 5);
    if (!wins.includes(UW.win)) UW.win = wins[wins.length - 1];
    const s0 = Math.max(0, iT - UW.win + 1), u = all.slice(s0);
    if (UW.sel == null || UW.sel >= all.length || UW.sel < s0) UW.sel = iT;
    const W = 420, H = 176, L = 30, R = 8, T = 30, B = 26;
    const vs = u.map((x) => x[1]), lo = Math.floor(Math.min(-o.lim, ...vs)), hi = Math.ceil(Math.max(o.lim, ...vs));
    const X = (i) => L + i / (u.length - 1) * (W - L - R), Y = (v) => T + (hi - v) / (hi - lo) * (H - T - B), y0 = Y(0);
    const it = iT - s0;
    let g = `<svg viewBox="0 0 ${W} ${H}" direction="ltr" font-family="Inter, -apple-system, Segoe UI, sans-serif" style="background:#f6f4ef;border-radius:14px;touch-action:none" id="${p}Svg">`;
    g += `<text x="${L}" y="14" font-size="10.5" fill="#13293d" font-weight="600">${o.title}</text>`;
    for (const v of [lo, 0, hi]) g += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="#13293d" stroke-opacity="${v === 0 ? .3 : .07}"/><text x="${L - 4}" y="${Y(v) + 3}" text-anchor="end" font-size="9" fill="#8d96a0">${v < 0 ? "−" + -v : v}</text>`;
    // red above zero (westerly), blue below (easterly); the run's days lighter
    const area = (a, b2, pos, op) => {
      if (b2 <= a) return "";
      let pts = `${X(a).toFixed(1)},${y0} `;
      for (let i = a; i <= b2; i++) pts += `${X(i).toFixed(1)},${Y(pos ? Math.max(0, u[i][1]) : Math.min(0, u[i][1])).toFixed(1)} `;
      return `<polygon points="${pts}${X(b2).toFixed(1)},${y0}" fill="${pos ? "#e05a47" : "#1f7a80"}" fill-opacity="${op}"/>`;
    };
    g += area(0, Math.min(it, u.length - 1), true, .9) + area(0, Math.min(it, u.length - 1), false, .9);
    g += area(it, u.length - 1, true, .4) + area(it, u.length - 1, false, .4);
    g += `<text x="${L + 3}" y="${T + 9}" font-size="8.5" fill="#e05a47">WESTERLY</text><text x="${L + 3}" y="${H - B - 4}" font-size="8.5" fill="#1f7a80">EASTERLY</text>`;
    // month ticks
    let lastM = -1;
    u.forEach((x, i) => { const d = new Date(x[0] + "T12:00:00"); if (d.getDate() === 1 || (i === 0 && d.getDate() < 25)) { if (d.getMonth() !== lastM) { lastM = d.getMonth(); g += `<line x1="${X(i)}" x2="${X(i)}" y1="${H - B}" y2="${H - B + 3}" stroke="#8d96a0"/><text x="${X(i)}" y="${H - 9}" text-anchor="${i === 0 ? "start" : "middle"}" font-size="9" fill="#8d96a0">${MON_EN[d.getMonth()]}</text>`; } } });
    g += `<line x1="${X(it)}" x2="${X(it)}" y1="${T}" y2="${H - B}" stroke="#13293d" stroke-opacity=".35" stroke-dasharray="3 3"/><text x="${X(it)}" y="${T - 2}" text-anchor="middle" font-size="8.5" fill="#cfd5dc">TODAY</text>`;
    const is = UW.sel - s0;
    g += `<line x1="${X(is)}" x2="${X(is)}" y1="${T}" y2="${H - B}" stroke="#13293d" stroke-width="1.6"/><circle cx="${X(is)}" cy="${Y(u[is][1])}" r="3.5" fill="#13293d"/>`;
    g += "</svg>";
    const chips = wins.map((w) => `<button type="button" data-w="${w}" class="${w === UW.win ? "on" : ""}">${w === 30 ? "شهر" : w === 90 ? "٣ أشهر" : "٤ أشهر"}</button>`).join("");
    const x = all[UW.sel], v = x[1];
    const word = v >= 0.5 ? `غربية ${num(v, 1)} م/ث` : v <= -0.5 ? `شرقية ${num(-v, 1)} م/ث` : `قريبة من السكون (${num(v, 1)} م/ث)`;
    const read = `${dayLab(x[0])}${x[0] > d0 ? " (توقع)" : ""}، الرياح ${word}`;
    box.innerHTML = `<div class="seg" id="${p}Win">${chips}</div>${g}`
      + `<div class="mjo-time"><input type="range" id="${p}Day" min="${s0}" max="${all.length - 1}" value="${UW.sel}" dir="ltr" aria-label="يوم الرياح"></div>`
      + `<p class="pool-stats" id="${p}Read">${read}</p>`
      + (o.verdict ? `<p class="pool-stats">${o.verdict}</p>` : "")
      + `<p class="pool-stats" style="opacity:.8">${o.note}</p>`;
    box.querySelectorAll(`#${p}Win button`).forEach((b2) => b2.onclick = () => { UW.win = +b2.dataset.w; windStrip(o); });
    const keep = (i) => {     // redraw the chart and the line, keep the slider under the finger
      UW.sel = i; const sl = $(p + "Day"); sl.remove(); windStrip(o); const nw = $(p + "Day"); nw.replaceWith(sl); sl.value = i;
    };
    $(p + "Day").oninput = (e) => keep(+e.target.value);
    $(p + "Day")._tOf = (i) => all[i] && all[i][0] + "T12";
    const svg = $(p + "Svg");
    svg.onpointerdown = (ev) => { const r = svg.getBoundingClientRect(), px = (ev.clientX - r.left) / r.width * W; keep(s0 + Math.max(0, Math.min(u.length - 1, Math.round((px - L) / (W - L - R) * (u.length - 1))))); };
  }  const PW = { win: 120, sel: null };
  function poolWind(pool, d0) {
    const lev = pool.u_lev || 800;
    windStrip({ box: "poolWind", p: "uw", S: UW, all: pool.u, d0, lim: 3,
      title: `Equatorial Indian Ocean zonal wind, ${lev} hPa (m/s, 10S-10N, 50-100E)`,
      note: `الرياح الاستوائية عند ${num(lev)} فوق المحيط الهندي بين خطي عرض ١٠ جنوبًا و١٠ شمالًا. المرجاني فوق الصفر رياح غربية، والفيروزي تحته رياح شرقية، والجزء الفاتح بعد «اليوم» توقع النموذج. حين تنشط الرياح الغربية يكون الحمل الحراري متركزًا فوق المحيط الهندي وشرقه بعيدًا عنا، وحين تنهار وتتحول شرقية يعود النشاط نحو الجزيرة العربية وتزيد فرص المطر عندنا بعد نحو ٣ إلى ٧ أيام. هذا المخطط يقول متى ينتهي الكبح. حرّك المؤشر لترى اتجاه الرياح في أي يوم.` });
    const pac = pool.pac;
    $("pacWind").hidden = !(pac && pac.u && pac.u.length > 5);
    if ($("pacWind").hidden) return;
    // the tested wheel's phase today, so the two readings are told as one story (Fahad 11 Dec 2026 rule)
    const wh = pool.wheel, ob = wh && wh.obs && wh.obs[wh.obs.length - 1], ph = ob && ob.amp >= 1 ? ob.phase : null;
    const PV = {
      rise: "الآن: الرياح الغربية تتكوّن فوق الهادئ، فالقلب يعبر إليه، والدعم يقترب ولم يصل بعد.",
      fall: "الآن: ذروة الرياح الغربية فوق الهادئ تنهار، فالقلب يغادره نحو نصف الكرة الغربي وأفريقيا، وهذا يسبق عادة عودة الدعم إلينا.",
      east: "الآن: الرياح فوق الهادئ شرقية، فالقلب بعيد عنه (في المحيط الهندي أو القارة البحرية)، والدعم ليس قريبًا من هذه الجهة.",
      weak: "الآن: الرياح فوق الهادئ قريبة من المعتاد، فلا إشارة واضحة منه.",
    };
    let v = PV[pac.cls] || "";
    if (ph) {
      const agree = { rise: [5, 6, 7], fall: [7, 8, 1], east: [2, 3, 4, 5], weak: [] }[pac.cls] || [];
      v += agree.includes(ph) ? ` ويتفق ذلك مع عجلة المراحل الثماني (الطور ${num(ph)}).`
        : pac.cls !== "weak" ? ` أما عجلة المراحل الثماني فتضع القلب في الطور ${num(ph)}، والحكم للعجلة المختبرة.` : "";
    }
    windStrip({ box: "pacWind", p: "pcw", S: PW, all: pac.u, d0, lim: 2, verdict: v,
      title: `Equatorial Pacific wind ${pac.lev} hPa, sub-seasonal (m/s, 145E-100W)`,
      note: "الرياح الاستوائية عند ٨٥٠ فوق المحيط الهادئ بين خطي عرض ١٠ جنوبًا و١٠ شمالًا، بعد تصفيتها لتبقى تذبذبات ما دون الموسم وحدها (بين ١٠ و١٠٠ يوم). الأحمر فوق الصفر رياح غربية، والأزرق تحته شرقية. ذروة الغربيات تعني أن قلب التذبذب عبر إلى الهادئ، وانهيارها يعني أنه غادره نحو نصف الكرة الغربي ثم أفريقيا، وهذا يسبق عادة عودة الدعم إلى الجزيرة العربية. هذا المخطط يقول متى يقترب الدعم، ومخطط الهندي فوقه يقول متى ينتهي الكبح." });
  }

  // ---------- the turning globes (globe.js; Fahad, 30 Dec 2026) ----------
  const GL = { pool: null, riv: null, rst: null, air: null, mix: null };
  const nearLon = (d) => ((d + 540) % 360 + 360) % 360 - 180;
  const glUTC = (t) => Date.parse(t + ":00:00Z");
  const glDay = (t) => { const d = new Date(t + 3 * 3600e3).toISOString().slice(0, 10); return fmtDay.format(dOf(d)).replace("،", "") + (d > todayISO() ? "، توقع" : ""); };
  // a tap on a globe: the same coordinates line as on the flat maps
  function glTap(card, read) {
    return (la, lo) => {
      let box = card.querySelector(".geo-coord");
      if (!box) { box = document.createElement("div"); box.className = "ksa-coord geo-coord"; card.insertBefore(box, card.querySelector(".mjo-time")); }
      const v = read(la, lo);
      box.hidden = false;
      box.innerHTML = `<span>خط العرض <b>${num(Math.abs(la), 1)}</b> ${la >= 0 ? "شمالًا" : "جنوبًا"}، خط الطول <b>${num(Math.abs(lo), 1)}</b> ${lo >= 0 ? "شرقًا" : "غربًا"}${v ? " · " + v : ""}</span>`;
    };
  }
  // continents, seas and oceans only, no country or city names on the globes (Fahad, 30 Dec 2026)
  const PLACES_G = ({ lab }, big) => {
    (big || []).forEach(([n, y, x, z]) => lab(n, y, x, z || 28, "#d5dedd", 600));
  };
  // the core of the warm event, day by day: its centre glides from one day to the next, and fades from one envelope to
  // the other when the core changes place (a jump of 45 degrees or more) or when a day has none
  function glCore(pool, st, d) {
    const GB = pool.globe, W = pool.wce, by = new Map();
    (W.hist || []).forEach(([q, l]) => by.set(q, l)); W.rows.forEach((r) => by.set(r.d, r.core));
    const day0 = glUTC(GB.t[0].slice(0, 10) + "T12"), D = 864e5;
    const lonOf = (n) => { const l = by.get(new Date(day0 + n * D).toISOString().slice(0, 10)); return l == null ? null : l; };
    const nT = GB.t.length;
    // the camera follows the core's path smoothed over a few days, never its single-day jumps
    const pts = []; let u = null;
    for (let n = -3; n < nT; n++) { const l = lonOf(n); if (l == null) continue; u = u == null ? l : u + nearLon(l - u); pts.push([n, u]); }
    const cam = (t) => { const x = (t - day0) / D; let a = 0, b = 0; for (const [n, l] of pts) { const w = Math.exp(-((n - x) ** 2) / (2 * 1.7 * 1.7)); a += w * l; b += w; } return b > 1e-9 ? a / b : 160; };
    const at = (t) => {
      const x = (t - day0) / D, k = Math.floor(x + 1e-6), f = Math.max(0, x - k), A = lonOf(k), B = f > 1e-3 ? lonOf(k + 1) : A;
      if (A != null && B != null && Math.abs(nearLon(B - A)) < 45) return [A + nearLon(B - A) * f, 1];
      if (f < .5) return A == null ? null : [A, 1 - 2 * f];
      return B == null ? null : [B, 2 * f - 1];
    };
    const lt = (l) => { l = Math.round(((l % 360) + 360) % 360); return l > 180 ? `${num(360 - l)} غربًا` : `${num(l)} شرقًا`; };
    if (!GL.pool) GL.pool = SWRF_GLOBE.make($("poolGlobe"), {
      label: "كرة أرضية تتبع قلب الحدث الدافئ", back: "عد إلى القلب",
      stops: [[-30, "#13495a", .82], [-19, "#1f7a80", .82], [-9.6, "#86c6c0", .68], [-2.4, "#d3ebe7", .12], [0, "#f6f4ef", 0], [2.4, "#fbe6cf", .12], [9.6, "#f4a261", .68], [19, "#e05a47", .82], [30, "#8f1d3a", .82]],
      key: { lo: -30, hi: 30, marks: [[-30, "حدث بارد يكبت السحب", "left"], [30, "حدث دافئ ينشط السحب", "right"]] },
      tap: glTap($("poolCard"), (la, lo) => { const v = GL.pool.value(la, lo); return v == null ? "" : `المؤشر ${v < 0 ? "−" : "+"}${num(Math.abs(v))}`; }) });
    $("poolCard")._globe = GL.pool;
    GL.pool.hide(false);
    GL.pool.load(GB, `${CL}fig/${GB.f}?v=${encodeURIComponent(st.updated)}`, { cam, model: "النموذج الأمريكي",
      draw(o) {
        const { C, K, t, pj, line, lab, ease } = o;
        line((q) => [-52 + q * 104, 160], 80, "#ffffff", 5.5, [16, 10], 1);
        lab("خط ١٦٠ شرقًا", 44, 160, 32, K.teal, 700, "right", -12, -8, .12);
        PLACES_G(o, [["المحيط الهندي", -22, 78], ["آسيا", 45, 95], ["أستراليا", -25, 134], ["المحيط الهادئ", 25, 190], ["أفريقيا", 4, 20], ["أمريكا الجنوبية", -14, 302]]);
        const x = (t - day0) / 864e5, c = at(t);
        for (let n = Math.ceil(x) - 1; n >= x - 6; n--) { const l = lonOf(n); if (l == null) continue; const p = pj(0, l); if (p[2] < .05) continue; C.globalAlpha = .75 * (1 - (x - n) / 6.5); C.fillStyle = K.card; C.beginPath(); C.arc(p[0], p[1], 6, 0, 7); C.fill(); C.globalAlpha = 1; }
        if (c) {
          const p = pj(0, c[0]), w = c[1] * ease((p[2] - .02) / .12);
          if (w > 0) {
            C.globalAlpha = w; C.fillStyle = K.coral; C.beginPath(); C.arc(p[0], p[1], 20, 0, 7); C.fill(); C.lineWidth = 6; C.strokeStyle = "#fff"; C.stroke();
            C.lineWidth = 3.5; C.strokeStyle = K.card; C.beginPath(); C.arc(p[0], p[1], 24, 0, 7); C.stroke(); C.globalAlpha = 1;
            o.halo("قلب الحدث الدافئ", Math.max(150, Math.min(SWRF_GLOBE.W - 150, p[0])), p[1] + 68, 34, K.coral, 700, "center", w);
          }
        }
        const n = lonOf(Math.round(x));
        return { day: glDay(t), name: n == null ? "" : "موقع القلب", val: n == null ? "لا قلب واضح" : lt(n), col: n == null ? K.mut : K.coral };
      } });
    GL.pool.to(glUTC(d + "T12"), true);
  }
  // the river around the globe every 6 hours, seen from the Indian Ocean and turning toward Arabia as the days go
  function glRiver(R, st, r) {
    const GB = R.globe, a = glUTC(GB.t[0]), b = glUTC(GB.t[GB.t.length - 1]), rows = R.rows;
    const word = (v) => v >= 480 ? "قوي جدًا" : v >= 370 ? "قوي" : v >= 260 ? "متوسط" : v >= 150 ? "ضعيف" : "بلا نهر";
    if (!GL.riv) GL.riv = SWRF_GLOBE.make($("rivGlobe"), {
      label: "كرة أرضية تعرض النهر الجوي", back: "عد إلى الجزيرة العربية",
      stops: [[0, "#cfe7e3", 0], [105, "#cfe7e3", 0], [150, "#a9d6d1", .62], [260, "#5fb0ac", .84], [370, "#2f8f8f", .9], [480, "#f4a261", .92], [560, "#e05a47", .94], [670, "#8f1d3a", .95], [1020, "#5a1030", .96]],
      key: { lo: 105, hi: 760, marks: [[150, "ضعيف"], [260, "متوسط"], [370, "قوي"], [480, "قوي جدًا"], [670, "نادر"]] },
      tap: glTap($("rivCard"), (la, lo) => { const v = GL.riv.value(la, lo); return v == null ? "" : `شدة النهر ${num(v)} (${word(v)})`; }) });
    $("rivCard")._globe = GL.riv;
    GL.riv.hide(false);
    GL.riv.load(GB, `${CL}fig/${GB.f}?v=${encodeURIComponent(st.updated + (R.ver || ""))}`, { cam: (t) => 80 - 32 * SWRF_GLOBE.ease((t - a) / Math.max(1, b - a)), model: RIV_MODEL(),
      draw(o) {
        PLACES_G(o, [["بحر العرب", 13.5, 63, 30], ["المحيط الهندي", -14, 76], ["خليج البنغال", 13, 88.5], ["أفريقيا", 4, 22], ["آسيا", 45, 88], ["البحر المتوسط", 35, 19]]);
        // the hour of the nearest frame, Makkah time, and the river entering the Arabian Sea on that day
        const h = Math.round((o.t - glUTC("2026-01-01T00")) / 216e5) * 216e5 + glUTC("2026-01-01T00"), q = new Date(h + 3 * 3600e3), dd = q.toISOString().slice(0, 10);
        const w = rows.find((x) => x.d === dd) || rows[rows.length - 1], v = w && w.g ? w.g.as : null;
        const col = v == null ? null : v >= 480 ? o.K.coral : v >= 260 ? "#eca67c" : o.K.teal;
        return { day: `${fmtDay.format(dOf(dd)).replace("،", "")}، ${HR_LAB[q.getUTCHours()]}`, name: v == null ? "" : "دخوله بحر العرب", val: v == null ? "" : word(v), col };
      } });
    const t = r && r.d ? glUTC(r.d + "T" + String(r.utc == null ? 12 : r.utc).padStart(2, "0")) : b;
    GL.riv.to(Math.max(a, Math.min(b, t)), true);
  }

  function poolCard() {
    const st = M.st || {}, lw = st.lowwarm, pool = lw && lw.pool;
    const have = !!(pool && pool.rows && pool.rows.length && st.figs && st.figs.lwG);
    $("poolCard").hidden = !have;
    if (!have) return;
    const days = st.days || [];
    if (!poolCard.init) {
      poolCard.init = true;
      document.querySelectorAll("#poolLayer button").forEach((b) => b.onclick = () => {
        document.querySelectorAll("#poolLayer button").forEach((x) => x.classList.toggle("on", x === b));
        P.layer = b.dataset.l; show();
      });
      $("poolDay").value = todayIdx(days);
      $("poolDay").oninput = () => show();
    }
    $("poolDay")._tOf = (i) => days[i] && days[i] + "T12";
    const GB = pool.globe, hasG = !!(GB && GB.t && GB.t.length > 1 && pool.wce && window.SWRF_GLOBE && SWRF_GLOBE.ok);
    $("poolGl").hidden = !hasG;
    if (!hasG && P.layer === "gl") { P.layer = "wce"; document.querySelectorAll("#poolLayer button").forEach((x) => x.classList.toggle("on", x.dataset.l === "wce")); }
    $("poolDay").max = Math.max(0, days.length - 1);
    function show() {
      const k = +$("poolDay").value || 0, d = days[k], lay = P.layer;
      const i = pool.rows.findIndex((r) => r.d === d), row = pool.rows[i];
      const glb = lay === "gl";
      $("poolFigLink").hidden = glb; $("poolCard").classList.toggle("gl-on", glb);
      $("poolSwipe").textContent = glb ? "اسحب الكرة بإصبعك لتديرها، واضغط ▶ لتتحرك مع الأيام." : "اضغط الخريطة لتفتح بملء الشاشة مع زر التشغيل، وأدر الهاتف أفقيًا لرؤية أوضح.";
      if (glb) glCore(pool, st, d);
      else {
        if (GL.pool) GL.pool.hide(true);
        const url = `${CL}fig/${lay}_${String(Math.max(0, i)).padStart(2, "0")}.png?v=${encodeURIComponent(st.updated)}`;
        $("poolFig").src = url; $("poolFigLink").href = url;
      }
      $("poolLegend").hidden = true;   // the picture carries its own colour bar, like Dr. Khalid's maps (11 Dec 2026)
      $("poolDayLabel").textContent = d ? dayLab(d) : "";
      $("poolHint").textContent = POOL_HINT[lay];
      const c = row && row.cls, fut = i > 0, w = row && row.wcls;
      const cf = row && row.conf ? ` (ثقة ${row.conf[0]})` : "";
      const subs = [];
      if (row && row.we != null) subs.push(`الغرب ناقص الشرق ${sgn(row.we, 1)}`);
      if (row && c) subs.push((c === "cool" ? "الحوض يبرد خلال الأسبوع" : c === "warm" ? "الحوض يتدفأ خلال الأسبوع" : "الحوض بلا تغير واضح") + cf);
      if (row && row.move) subs.push("وينتقل الدفء من الشرقي الثاني إلى الغربي الأول");
      if (row) row._sub = subs.join("، ") + (fut ? " (توقع)" : "");
      if (!row || w == null) mapVerdict("poolV", "", "");
      else if (w === "sup") mapVerdict("poolV", "wet", "الحدث الدافئ في القطاعين الغربيين أقوى: داعم بعد ٣ إلى ٥ أيام", row._sub);
      else if (w === "supr") mapVerdict("poolV", "dry", "الحدث الدافئ متركز في الشرقيين (الهندي والحوض): كابح للأيام الخمسة القادمة", row._sub);
      else mapVerdict("poolV", "mid", "الحدث متوازن بين الشرق والغرب: إشارة محايدة", row._sub);
      const S = row && row.cst, Q = row && row.sec;
      $("poolStats").textContent = S ? `يغطي الحدث الدافئ ${num(S.cov)}٪ من الحزام بين ٤٥ شمالًا و٤٥ جنوبًا. `
        + `أقوى حدث دافئ ${sgn(S.max[0])} عند ${lonLab(S.max[1])} و${latLab(S.max[2])}، وأقوى حدث بارد ${sgn(S.min[0])} عند ${lonLab(S.min[1])} و${latLab(S.min[2])}. `
        + (Q ? `على خط الاستواء: الشرقي الأول ${sgn(Q.E1, 1)}، الشرقي الثاني ${sgn(Q.E2, 1)}، الغربي الأول ${sgn(Q.W1, 1)}، الغربي الثاني ${sgn(Q.W2, 1)}.` : "") : "";
      // the core and the countries under the warm event with heavy rain or floods (Fahad 16 Dec 2026)
      const we_ = pool.wce || {}, ct = [we_.core_read, we_.countries_read].filter(Boolean).map((x) => x.replace(/^و/, ""));
      $("poolCtry").hidden = !ct.length;
      if (ct.length) $("poolCtry").textContent = ct.join(" ");
      poolWind(pool, days[todayIdx(days)] || d);
      $("poolRead").hidden = true;   // the window card at the top of the tab answers (Fahad 12 Dec 2026: «لا نريد تفاصيل أخرى»)
      if (pool.read) $("poolRead").textContent = "قراءة الليلة: " + pool.read;
    }
    show();
    poolWheel(pool.wheel);
  }

  // the eight-phase wheel from the doctor's own index (Fahad 11 Dec 2026): EOFs of the 15 S-15 N 800 hPa velocity
  // potential; supportive phases 6/7/8 for the week starting ~3 days later (tested 45-54 % wet vs 33 %)
  function poolWheel(W) {
    const ok = !!(W && W.obs && W.obs.length);
    $("poolWheelBox").hidden = true;   // the wheel is now the tab's phase chart (11 Dec 2026)
    if (!ok) return;
    $("poolWheel").innerHTML = OSC.phaseChart({ rmm_obs: W.obs, rmm_fc: (W.fc || []).slice(0, 15), tv: true, supArc: [[45,180]], supP: [6, 7, 8] });
    const o = W.obs[W.obs.length - 1], c = $("poolWheelChip"), sup = o.amp >= 1 && [6, 7, 8].includes(o.phase);
    c.textContent = `الطور ${num(o.phase)} · السعة ${num(o.amp, 2)} · ${o.amp < 1 ? "ضعيف" : sup ? "داعم" : [2, 3, 4].includes(o.phase) ? "كابح" : "انتقالي"}`;
    c.className = "osc-chip " + (sup ? "on" : "off");
    $("poolWheelRead").textContent = W.read || "";
  }

  // the convective energy of the event, its own tab (Fahad, 25 Nov 2026); maps fig/lwe_KK.png from that night on
  function lweCard() {
    const st = M.st, days = st.days || [];
    const lw = st.lowwarm && st.lowwarm.days && st.lowwarm.days.length ? st.lowwarm : null;
    const have = !!(lw && (lw.energy || (st.fig_count && st.fig_count.lwe)));
    $("lweCard").hidden = !have;
    if (!have || offCard("lweCard")) return;
    $("lweHint").textContent = LWE_HINT;
    const show = () => {
      const k = +$("lweDay").value || 0;
      const url = `${CL}fig/lwe_${lwIdx(st, k)}.png?v=${encodeURIComponent(st.updated)}`;
      $("lweFig").src = url; $("lweFigLink").href = url;
      const dk = darkMaps(st);
      $("lweFigWrap").classList.toggle("dk", dk); $("lweFigWrap").classList.toggle("lw-mid", !dk);
      $("lweLegend").hidden = !(dk && st.figs.lwe);
      if (dk && st.figs.lwe) $("lweLegend").innerHTML = legendHTML(st.figs.lwe);
      $("lweDayLabel").textContent = days[k] ? dayLab(days[k]) : "";
    };
    $("lweDay").max = Math.max(0, days.length - 1);
    if (!lweCard.init) { lweCard.init = true; $("lweDay").value = todayIdx(days); }
    $("lweDay").oninput = show;
    show();
  }

  // Rossby waves at 500 hPa: daily figure, and the troughs near the Kingdom
  function legendHTML(lg) {
    const grad = lg.stops.map((x) => `${x.c} ${(x.p * 100).toFixed(1)}%`).join(", ");
    // the map legends in English with plain digits, read left to right (Fahad, 29 Nov 2026: «أريد بيانات الخرائط كلها
    // باللغة الانجليزية»)
    const ticks = lg.ticks.map((v) => `<span style="left:${((v - lg.vmin) / (lg.vmax - lg.vmin) * 100).toFixed(1)}%">${v < 0 ? "−" + -v : v}</span>`).join("");
    return `<div dir="ltr"><div class="legend-title"><span>${lg.label}</span><span>${lg.unit}</span></div>
      <div class="legend-bar" style="background:linear-gradient(to right, ${grad})"></div><div class="legend-ticks">${ticks}</div>`
      + (lg.lo || lg.hi ? `<div class="legend-ends"><span>${lg.lo || ""}</span><span>${lg.hi || ""}</span></div>` : "") + `</div>`;
  }

  // 19 Nov 2026 (Fahad: the site was very slow): the page fetched every frame of every map at once (about 44 MB when
  // the oscillation tab opened); now only the day shown and its neighbours, and only once the card is on screen
  const NEAR = new Set();
  function nearby(urls, el) {
    const go = () => (el && !el.offsetParent) || urls.forEach((u) => { if (NEAR.has(u)) return; NEAR.add(u); const im = new Image(); im.src = u; });
    (window.requestIdleCallback || ((f) => setTimeout(f, 300)))(go);
  }
  // the trough (and ridge) nearest the Kingdom on the day shown, from the same rows as the list under the map
  function waveVerdict(r) {
    if (!r) return mapVerdict("waveV", "", "");
    const t = r.trough, g = r.ridge;
    const ridgeNear = g && g.lat >= 15 && g.lat <= 33 && g.lon >= 34 && g.lon <= 56;
    if (!t) return mapVerdict("waveV", ridgeNear ? "dry" : "mid", ridgeNear ? "مرتفع موجي فوق المملكة يكبت الأمطار" : "لا أخدود مؤثر قرب المملكة");
    const v = Math.abs(t.v), kind = v >= 60 ? "عميق" : v >= 30 ? "متوسط" : "ضعيف";
    mapVerdict("waveV", "wet", `أخدود ${kind} فوق ${t.area} بعمق ${num(v)} م`,
      ridgeNear ? `ومرتفع موجي فوق المملكة بارتفاع ${num(Math.abs(g.v))} م` : "");
  }
  // the hour shown, in words: the trough next to the Kingdom and the ridge over it
  const waveKind = (v) => v >= 60 ? "عميق" : v >= 30 ? "متوسط" : "ضعيف";
  const waveRidgeNear = (g) => g && g.lat >= 15 && g.lat <= 33 && g.lon >= 34 && g.lon <= 56;
  function waveSay(o) {
    const t = o.trough, g = waveRidgeNear(o.ridge) ? o.ridge : null;
    const T = t ? `أخدود ${waveKind(Math.abs(t.v))} فوق ${t.area} بعمق ${num(Math.abs(t.v))} م` : "";
    const G = g ? `مرتفع موجي فوق المملكة بارتفاع ${num(Math.abs(g.v))} م` : "";
    return T && G ? `${T}، و${G}` : T || G || "لا أخدود مؤثر قرب المملكة";
  }
  function waveCard() {
    const st = M.st, rows = st.waves || [];
    const dk = darkMaps(st);
    $("waveWrap").classList.toggle("dk", dk);
    $("waveLegend").hidden = !(dk && st.figs.wave) || ID_PICS;
    if ($("waveKey")) $("waveKey").hidden = ID_PICS;   // the picture carries its own key; the old blue/red lines no longer match its colours (20 Dec 2026)
    if (dk && st.figs.wave && !ID_PICS) $("waveLegend").innerHTML = legendHTML(st.figs.wave);
    if (!rows.length) { $("waveList").innerHTML = `<p class="muted">غير متاح اليوم.</p>`; return; }
    // every 3 hours of the Makkah day (Fahad, 27 Dec 2026: «موجات روسبي في الطبقة الوسطى اجعلها كل 3 ساعات»): frames
    // waveh_KK_HH.webp (waves.hourly), the slider runs over every hour; the daily pictures only when a run has no frames
    const p2 = (n) => String(n).padStart(2, "0"), ver = encodeURIComponent(st.updated);
    const WF = [];
    rows.forEach((r, k) => (r.hours || []).forEach((o) => WF.push({ k, h: o.h, o })));
    const hm = WF.length > 0, N = hm ? WF.length : rows.length;
    const wurl = (i) => hm ? `${CL}fig/waveh_${p2(WF[i].k)}_${p2(WF[i].h)}.webp?v=${ver}` : `${CL}fig/wave_${p2(i)}.png?v=${ver}`;
    const show = (i) => {
      i = Math.max(0, Math.min(N - 1, i));
      const url = wurl(i), fr = hm ? WF[i] : null, r = rows[fr ? fr.k : i];
      const [a, b] = document.querySelectorAll("#waveWrap img");
      const front = a.classList.contains("on") ? a : b.classList.contains("on") ? b : null, back = front === a ? b : a;
      a.classList.remove("nxt"); b.classList.remove("nxt");
      if (front && front.dataset.u === url) back.onload = null;   // back on the shown frame: one still on its way must not take its place
      else {
        back.classList.add("nxt");
        back.onload = () => {
          back.classList.add("on"); if (front) front.classList.remove("on");
          if (back.naturalWidth) $("waveWrap").style.setProperty("--ar", `${back.naturalWidth} / ${back.naturalHeight}`);
          const wr = $("waveWrap");
          if (!wr.dataset.s && wr.scrollWidth > wr.clientWidth) { wr.scrollLeft = (wr.scrollWidth * 0.44) - wr.clientWidth / 2; wr.dataset.s = 1; }
        };
        back.dataset.u = url; back.src = url;
      }
      $("waveLink").href = url;
      waveVerdict(r);
      nearby([i - 1, i + 1].filter((j) => j >= 0 && j < N).map(wurl), $("waveWrap"));
      const d = r && r.d;
      $("waveDayLabel").textContent = d ? dayLab(d) + (fr ? `، ${fr.h === 0 ? "" : "الساعة "}${HR_LAB[fr.h]}` : "") : "";
      $("waveNow").innerHTML = fr ? `<div><b>في هذه الساعة${d > todayISO() ? " (توقع)" : ""}: ${waveSay(fr.o)}.</b></div>` : "";
    };
    $("waveDay").max = N - 1;
    if (!waveCard.done) {
      const t = todayIdx(rows.map((r) => r.d));
      let i = t;
      if (hm) {
        const H = new Date(Date.now() + 3 * 3600e3).getUTCHours();
        i = Math.max(0, WF.findIndex((f) => f.k >= t));
        if (rows[t].d === todayISO()) while (WF[i + 1] && WF[i + 1].k === t && WF[i + 1].h <= H) i++;
      }
      $("waveDay").value = i; waveCard.done = true;
    }
    $("waveDay").oninput = (e) => show(+e.target.value);
    $("waveDay")._tOf = (i) => hm ? WF[i] && rows[WF[i].k].d + "T" + p2(WF[i].h) : rows[i] && rows[i].d && rows[i].d + "T12";
    show(+$("waveDay").value || 0);
    // consecutive days over the same area are one trough: one row with its days and its deepest day (2 Dec 2026)
    const spells = [];
    rows.filter((r) => r.d >= todayISO()).slice(0, 8).forEach((r) => {
      const last = spells[spells.length - 1];
      if (!r.trough) { if (last) last.open = false; return; }
      if (last && last.open && last.area === r.trough.area) { last.b = r.d; if (Math.abs(r.trough.v) > last.v) { last.v = Math.abs(r.trough.v); last.dv = r.d; } }
      else spells.push({ area: r.trough.area, a: r.d, b: r.d, v: Math.abs(r.trough.v), dv: r.d, open: true });
    });
    const items = spells.map((t) => t.a === t.b
      ? `<div class="wave-row"><span>${fmtDayD.format(dOf(t.a))}</span><span>أخدود فوق ${t.area} بعمق <b>${num(t.v)}</b> م</span></div>`
      : `<div class="wave-row"><span>${(t.a.slice(0, 7) === t.b.slice(0, 7) ? fmtDM : fmtDMo).format(dOf(t.a))} إلى ${fmtDMo.format(dOf(t.b))}</span><span>أخدود فوق ${t.area}، أعمقه <b>${num(t.v)}</b> م ${fmtDayD.format(dOf(t.dv))}</span></div>`);
    $("waveList").innerHTML = items.length ? `<h4 class="sub">الأخاديد القريبة من المملكة</h4>` + items.join("")
      : `<p class="muted">لا أخاديد واضحة قرب المملكة في الأيام السبعة القادمة.</p>`;
  }

  // the MJO component of the 800 hPa height and of the rain (Dr Khalid's method), and its line over the Kingdom
  // tropical convection with the MJO centre line (convmap.py, Fahad 19 Nov 2026)
  // phase x months benefit table per region (Fahad, 2 Dec 2026: «ملخص للأطوار والشهور ونسب الاستفادة»; study: 25 wet
  // seasons 2001-2026, CHIRPS daily share with 5 mm or more, active MJO (JMA amplitude >= 1), % of the usual for the months;
  // whole year added 2 Dec 2026 (Fahad: the southwest and Makkah answer even in summer): May+Oct and Jun-Sep use the share
  // with 1 mm or more (summer rain is light and rare), null = too rare to read (rest of the Kingdom in summer: ~1 % of days)
  const PH_SUM = {"الجنوب الغربي": [[221, 105, 228, 208, 140, 104], [113, 63, 12, 107, 105, 83], [44, 187, 96, 34, 88, 92], [46, 33, 32, 41, 73, 65], [46, 81, 35, 53, 85, 91], [39, 66, 47, 40, 75, 100], [83, 143, 105, 100, 96, 81], [230, 90, 185, 253, 144, 127]], "منطقة مكة": [[156, 66, 157, 196, 130, 87], [89, 118, 11, 88, 99, 113], [27, 40, 31, 22, 64, 103], [38, 17, 77, 38, 49, 61], [46, 65, 11, 40, 34, 94], [125, 168, 116, 105, 78, 83], [104, 80, 125, 150, 99, 70], [212, 207, 277, 215, 174, 182]], "بقية المملكة": [[185, 133, 128, 226, 133, null], [118, 96, 57, 144, 150, null], [47, 77, 47, 32, 85, null], [40, 60, 48, 27, 32, null], [46, 77, 22, 36, 45, null], [93, 90, 125, 82, 83, null], [103, 120, 110, 106, 122, null], [186, 175, 244, 162, 164, null]]};
  function phSum() {
    const seg = $("phSumSeg"), box = $("phSumTbl");
    if (!seg || !box) return;
    const regs = Object.keys(PH_SUM);
    let cur = M.phSumReg || regs[0];
    const draw = () => {
      seg.innerHTML = regs.map((r) => `<button type="button" class="${r === cur ? "on" : ""}" data-r="${r}">${r}</button>`).join("");
      seg.querySelectorAll("button").forEach((b) => b.onclick = () => { cur = M.phSumReg = b.dataset.r; draw(); });
      const cls = (v) => v >= 130 ? "hi" : v <= 70 ? "lo" : "mid";
      box.innerHTML = `<table><thead><tr><th>الطور</th><th>الموسم</th><th>نوفمبر وديسمبر</th><th>يناير وفبراير</th><th>مارس وأبريل</th><th>مايو وأكتوبر</th><th>يونيو إلى سبتمبر</th></tr></thead><tbody>` +
        PH_SUM[cur].map((row, i) => `<tr><th>${num(i + 1)}</th>${row.map((v) => v == null ? `<td class="lo">—</td>` : `<td class="${cls(v)}">${num(v)}٪</td>`).join("")}</tr>`).join("") + "</tbody></table>";
    };
    draw();
  }

  // easier reading on a phone (Fahad, 2 Dec 2026, «الكل»): (1) a long explanation under a map shows its first two lines,
  // the rest opens with «كيف تقرأ الخريطة؟»; (2) a tap on a still picture opens it full screen, wide enough to read
  // its small text, and it moves with a finger or pinches larger
  const FOLD_MIN = 170;
  function foldHints() {
    document.querySelectorAll("#p-mjo p.hint").forEach((p) => {
      if (p.id === "tbNow" || p.id === "mjoUpdated") return;
      let b = p.nextElementSibling && p.nextElementSibling.classList.contains("fold-btn") ? p.nextElementSibling : null;
      const long = p.textContent.length > FOLD_MIN;
      if (!b && long) {
        b = document.createElement("button");
        b.type = "button"; b.className = "fold-btn";
        const card = p.closest("[data-sec]");
        b.dataset.t = card && card.querySelector("img, svg, canvas") ? "كيف تقرأ الخريطة؟" : "الشرح كاملًا";
        b.textContent = b.dataset.t;
        b.onclick = () => { const o = p.classList.toggle("open"); b.textContent = o ? "إخفاء الشرح" : b.dataset.t; };
        p.after(b);
      }
      p.classList.toggle("fold", long);
      if (b) b.hidden = !long || p.hidden;   // a hidden hint (one of two swapped by a layer button) keeps its button hidden
    });
  }
  let foldT = 0;
  new MutationObserver(() => { clearTimeout(foldT); foldT = setTimeout(foldHints, 120); })
    .observe(document.getElementById("p-mjo"), { childList: true, subtree: true, characterData: true });

  // full-screen view; when the picture's card has a day slider, the view carries the card's own ‹ ▶ › and its layer
  // buttons, and follows every frame (Fahad, 11 Dec 2026: «ادخل على الصورة وتتكبر ... واستطيع تشغيل زر التشغيل»)
  const ZM = { obs: [] };
  function zoomClose() {
    const z = document.getElementById("zoomBox"); if (!z) return;
    plStop(); ZM.obs.forEach((o) => o.disconnect()); ZM.obs = [];
    z.hidden = true; document.body.classList.remove("zoom-on");
  }
  function zoomOpen(src, img) {
    let z = document.getElementById("zoomBox");
    if (!z) {
      z = document.createElement("div");
      z.id = "zoomBox"; z.dir = "ltr";
      z.innerHTML = `<button type="button" class="zoom-x" aria-label="إغلاق">✕</button><div class="zoom-sc"><img alt=""></div><div class="zoom-bar" hidden><div class="seg zoom-seg" dir="rtl"></div><div class="zoom-row"><div class="pl-btns"><button class="icon-btn" aria-label="السابق">‹</button><button class="icon-btn play" aria-label="تشغيل">▶</button><button class="icon-btn" aria-label="التالي">›</button></div><span class="zoom-day" dir="rtl"></span></div></div>`;
      document.body.appendChild(z);
      z.querySelector(".zoom-x").onclick = zoomClose;
    }
    ZM.obs.forEach((o) => o.disconnect()); ZM.obs = [];
    const im = z.querySelector("img"), sc = z.querySelector(".zoom-sc"), bar = z.querySelector(".zoom-bar");
    const card = img && img.closest(".card"), row = card && card.querySelector(".mjo-time");
    const pb = row && row.querySelector(".pl-btns");
    const cb = pb ? [pb.querySelector('[aria-label="السابق"]'), pb.querySelector(".play"), pb.querySelector('[aria-label="التالي"]')] : [];
    bar.hidden = !(cb.length === 3 && cb.every(Boolean));
    z.classList.toggle("has-bar", !bar.hidden);
    let first = true;
    const fit = !!(img && img.dataset.fit);   // a whole-globe map: the whole picture on the screen at once (Fahad, 11 Dec 2026)
    im.classList.toggle("fit", fit);
    if (fit) im.style.width = "";
    im.onload = () => {
      if (!first || fit) return;   // a new frame keeps the place the reader scrolled to
      first = false;
      // about two and a half phone widths, never beyond the picture's own pixels, and never shorter than the screen allows
      const w = Math.min(im.naturalWidth, innerWidth >= 1000 ? innerWidth - 40 : Math.round(innerWidth * 2.5));
      im.style.width = w + "px";
      sc.scrollLeft = 0; sc.scrollTop = 0;   // from the start of the time axis
    };
    if (!bar.hidden) {
      const zb = bar.querySelectorAll(".pl-btns button"), day = bar.querySelector(".zoom-day");
      zb.forEach((b, i) => b.onclick = () => cb[i].click());
      const lab = row.querySelector("span");
      const sync = () => {
        zb[1].textContent = cb[1].textContent; zb[1].setAttribute("aria-label", cb[1].getAttribute("aria-label"));
        day.textContent = lab ? lab.textContent : "";
        const s = img.src; if (s && im.src !== s) im.src = s;
        seg.querySelectorAll("button").forEach((b, i) => b.classList.toggle("on", segs[i].classList.contains("on")));
      };
      const seg = bar.querySelector(".zoom-seg"), cs = card.querySelector(".seg"), segs = cs ? [...cs.querySelectorAll("button")] : [];
      seg.hidden = !segs.length;
      seg.innerHTML = segs.map((b) => `<button type="button">${b.textContent}</button>`).join("");
      seg.querySelectorAll("button").forEach((b, i) => b.onclick = () => { segs[i].click(); sync(); });
      for (const [el, o] of [[img, { attributes: true, attributeFilter: ["src"] }], [cb[1], { childList: true, characterData: true, subtree: true }], [lab || img, { childList: true, characterData: true, subtree: true }]]) {
        const ob = new MutationObserver(sync); ob.observe(el, o); ZM.obs.push(ob);
      }
      sync();
    }
    im.src = src;
    z.hidden = false; document.body.classList.add("zoom-on");
  }
  document.getElementById("p-mjo").addEventListener("click", (e) => {
    const a = e.target.closest("a[target=_blank]");
    const img = a && a.querySelector("img");
    if (!img || !img.src) return;
    e.preventDefault();
    zoomOpen(img.currentSrc || img.src, img);
  });

  function firCard() {
    const st = M.st || {}, F = st.fir;
    const ok = !!(F && F.mjo && F.mjo.track && F.mjo.track.length);
    $("firCard").hidden = !ok;
    if (!ok) return;
    $("firMjo").innerHTML = OSC.firChart(F.mjo);
    $("firOlr").innerHTML = F.olr && F.olr.track ? OSC.firChart(F.olr) : "";
    const SEC = { E1: "القطاع الشرقي الأول (الطوران ٣ و٤)", E2: "القطاع الشرقي الثاني (الطوران ٥ و٦)", W1: "القطاع الغربي الأول (الطوران ٧ و٨)", W2: "القطاع الغربي الثاني (الطوران ١ و٢)" };
    const dd = (d) => fmtDayD.format(dOf(d));
    const lonT = (l) => l <= 180 ? `${num(Math.round(l))} شرقًا` : `${num(Math.round(360 - l))} غربًا`;
    const line = (x, nm) => `<div><b>${nm}:</b> ${SEC[x.sector]} منذ ${dd(x.since)}، والنشاط عند نحو ${lonT(x.lon)}، بقوة ${x.amp >= x.median ? "فوق" : "دون"} المعتاد.</div>`;
    $("firNow").innerHTML = line(F.mjo, "موجة التذبذب") + (F.olr && F.olr.sector ? line(F.olr, "السحب") : "") + `<div>آخر يوم محسوب: ${dd(F.mjo.edge)}.</div>`;
    const sup = F.mjo.sector[0] === "W", hs = F.mjo.half_since || F.mjo.since;
    $("firWin").textContent = sup ? `موجة التذبذب في القطاعين الغربيين الداعمين للمملكة منذ ${dd(hs)}. أي أخدود يمر خلاله فرصته أعلى من المعتاد.` : `موجة التذبذب في القطاعين الشرقيين الكابحين منذ ${dd(hs)}.`;
    $("firWin").className = "osc-chip " + (sup ? "on" : "off"); $("firWin").hidden = false;
  }


  // «النوافذ الأسبوعية» (weekly.py; Fahad, 9 Dec 2026): weeks 2-4 of the GEFS 35-day run x the MJO projection
  function wkCard() {
    const W = (M.st || {}).weekly;
    const ok = !!(W && W.weeks && W.weeks.length);
    $("wkCard").hidden = !ok;
    if (!ok) return;
    const fD = new Intl.DateTimeFormat(LOC, { timeZone: "UTC", day: "numeric", month: "long" });
    const dd = (s) => fD.format(dOf(s));
    const NAME = { 2: "الأسبوع الثاني", 3: "الأسبوع الثالث", 4: "الأسبوع الرابع" };
    const MJ = { sup: "داعم", supr: "كابح", mid: "انتقالي", weak: "ضعيف لا يرجّح" };
    const bar = (l, v) => v == null ? "" : `<span>${l}</span><div class="bar"><b style="width:${Math.max(0, Math.min(100, v))}%"></b><i style="inset-inline-start:33.3%"></i></div><span>${num(v)}٪</span>`;
    $("wkRows").innerHTML = W.weeks.map((x) => {
      const lg = (x.log || []).map((y) => num(y.p) + "٪").concat([`<b>${num(x.p)}٪</b>`]).join(" ← ");
      const stab = x.log && x.log.length ? (x.steady ? "ثابت بين التشغيلات" : "متذبذب بين التشغيلات، فالثقة أقل") : "";
      return `<div class="wk-row"><h4><span>${NAME[x.w]} <span class="d">${dd(x.a)} – ${dd(x.b)}</span></span><span class="wk-tag ${x.cls}">${x.word}${x.weak ? "، إشارة ضعيفة" : ""}</span></h4>`
        + `<div>فرصة أسبوع أكثر مطرًا من المعتاد: <b>${num(x.p)}٪</b> <span class="d" style="color:var(--muted)">(المعتاد ٣٣٪)</span></div>`
        + `<div class="wk-m">${bar("أعضاء ممطرة", x.rain)}${bar("أعضاء رطبة", x.pw)}</div>`
        + `<div class="wk-log">التذبذب في هذا الأسبوع: ${MJ[x.mjo] || "غير متاح"}${lg && x.log && x.log.length ? `. الفرصة في آخر التشغيلات: ${lg}، ${stab}` : ""}.</div></div>`;
    }).join("");
    const r = dOf(W.run);
    $("wkNow").textContent = `تشغيل صباح ${fmtDayD.format(r)}. الخط الأبيض في الشريط حد الثلث، أي ما يعطيه المناخ المعتاد.`;
    const best = W.weeks.reduce((a, b) => (b.p > a.p ? b : a));
    const chip = best.p >= 45 ? `أقرب نافذة أكثر مطرًا من المعتاد: ${NAME[best.w]} (${dd(best.a)} – ${dd(best.b)}) بفرصة ${num(best.p)}٪.`
      : W.weeks.every((x) => x.p <= 25) ? "لا نافذة ممطرة في الأسابيع الثاني إلى الرابع: كلها أقل من المعتاد." : "لا نافذة واضحة في الأسابيع الثاني إلى الرابع: الفرص قريبة من المعتاد.";
    $("wkChip").textContent = chip; $("wkChip").className = "osc-chip " + (best.p >= 45 ? "on" : "off"); $("wkChip").hidden = false;
  }

  function olrCard() {
    const st = M.st || {};
    const ok = !!st.olr;
    $("olrCard").hidden = !ok;
    if (!ok || offCard("olrCard")) return;
    const days = st.olr.days || [st.olr.t1];
    const mk = (t) => new Date(Date.parse(t) + 3 * 3600e3).toISOString().slice(0, 10);   // Makkah date of the window end
    const show = () => {
      const k = Math.min(+$("olrDay").value || 0, days.length - 1);
      const url = `${CL}fig/olr_${String(k).padStart(2, "0")}.png?v=${encodeURIComponent(st.updated)}`;
      $("olrFig").src = url; $("olrLink").href = url;
      $("olrDayLabel").textContent = (k === 0 ? "آخر ٢٤ ساعة، " : "متوقع، ") + dayLab(mk(days[k]));
    };
    $("olrTime").hidden = days.length < 2;
    $("olrDay").max = days.length - 1;
    $("olrDay").oninput = show;
    $("olrDay")._tOf = (i) => days[i] && mk(days[i]) + "T12";
    show();
  }

  function mjofCard() {
    const st = M.st, m = st.mjof;
    $("mjofCard").hidden = !m;
    if (!m || offCard("mjofCard")) return;
    // the verdict over the Kingdom on the day shown: the component's mean over the Kingdom against its usual size
    // (z_ref, the spread of the past days), and the rain linked to it
    const mjofVerdict = (k) => {
      const i = m.days.indexOf((st.days || [])[k]);
      if (i < 0) return mapVerdict("mjofV", "", "");
      if ((M.mjofLayer || "mjoz") === "mjop") {
        const r = m.r_ksa && m.r_ksa[i];
        if (r == null) return mapVerdict("mjofV", "", "");
        // against its usual size over the Kingdom (the spread of the past days), like the component above
        const past = m.r_ksa.slice(0, Math.max(1, m.days.indexOf(m.t0))).filter((v) => v != null);
        const mu = past.reduce((a, b) => a + b, 0) / past.length;
        const rref = Math.max(0.05, Math.sqrt(past.reduce((a, b) => a + (b - mu) ** 2, 0) / past.length));
        const q = r / rref;
        return mapVerdict("mjofV", q >= 0.3 ? "rain" : q <= -0.3 ? "dry" : "mid",
          q >= 1 ? "فوق المملكة: زيادة واضحة في الأمطار بسبب التذبذب" : q >= 0.3 ? "فوق المملكة: زيادة طفيفة في الأمطار بسبب التذبذب"
            : q <= -1 ? "فوق المملكة: نقص واضح في الأمطار بسبب التذبذب" : q <= -0.3 ? "فوق المملكة: نقص طفيف في الأمطار بسبب التذبذب"
              : "فوق المملكة: لا أثر يذكر للتذبذب في الأمطار");
      }
      const z = m.z_ksa[i], ref = m.z_ref || 6;
      if (z == null) return mapVerdict("mjofV", "", "");
      const q = z / ref;
      mapVerdict("mjofV", q <= -0.3 ? "wet" : q >= 0.3 ? "dry" : "mid",
        q <= -1 ? "فوق المملكة: داعم قوي للأمطار" : q <= -0.3 ? "فوق المملكة: داعم ضعيف للأمطار"
          : q >= 1 ? "فوق المملكة: كابح قوي للأمطار" : q >= 0.3 ? "فوق المملكة: كابح ضعيف للأمطار" : "فوق المملكة: محايد");
    };
    const days = st.days || [];
    let lay = M.mjofLayer || "mjoz";
    const show = () => {
      const k = +$("mjofDay").value || 0, kk = String(k).padStart(2, "0");
      const url = `${CL}fig/${lay}_${kk}.png?v=${encodeURIComponent(st.updated)}`;
      $("mjofFig").src = url; $("mjofLink").href = url;
      $("mjofWrap").classList.toggle("dk", darkMaps(st));
      mjofVerdict(k);
      const d = days[k];
      $("mjofDayLabel").textContent = d ? dayLab(d) : "";
      if (st.figs && st.figs[lay]) $("mjofLegend").innerHTML = legendHTML(st.figs[lay]);
    };
    document.querySelectorAll("#mjofLayer button").forEach((b) => b.onclick = () => {
      document.querySelectorAll("#mjofLayer button").forEach((x) => x.classList.toggle("on", x === b));
      lay = M.mjofLayer = b.dataset.l; show();
    });
    $("mjofDay").max = Math.max(0, days.length - 1);
    if (!mjofCard.done) { $("mjofDay").value = todayIdx(days); mjofCard.done = true; }
    $("mjofDay").oninput = show;
    $("mjofDay")._tOf = (i) => days[i] && days[i] + "T12";
    show();
    // the line: last 60 days and the forecast; bars: share of the Kingdom with 5 mm or more (GFS first day)
    const n = m.days.length, from = Math.max(0, n - 76);
    const D = m.days.slice(from), Z = m.z_ksa.slice(from), C = m.cover.slice(from);
    const W = 340, H = 150, L = 34, R = 6, T = 10, B = 22, iw = W - L - R, ih = H - T - B;
    const zr = Math.max(10, ...Z.map((v) => Math.abs(v))), x = (i) => L + (i + 0.5) * iw / D.length;
    const yz = (v) => T + ih / 2 - (v / zr) * ih / 2;
    const cmax = Math.max(0.2, ...C.filter((v) => v != null));
    const today = D.indexOf(days[0]);
    let g = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="مكوّن التذبذب فوق المملكة ومساحة الأمطار">`;
    C.forEach((c, i) => { if (c != null && c > 0) { const h = (c / cmax) * ih; g += `<rect x="${x(i) - 1.6}" y="${T + ih - h}" width="3.2" height="${h}" fill="var(--sea)" opacity=".35"/>`; } });
    g += `<line x1="${L}" x2="${W - R}" y1="${yz(0)}" y2="${yz(0)}" stroke="currentColor" opacity=".3"/>`;
    if (today >= 0) g += `<line x1="${x(today)}" x2="${x(today)}" y1="${T}" y2="${T + ih}" stroke="currentColor" stroke-dasharray="3 3" opacity=".5"/>`;
    g += `<polyline fill="none" stroke="#2950d6" stroke-width="1.8" points="${Z.map((v, i) => `${x(i).toFixed(1)},${yz(v).toFixed(1)}`).join(" ")}"/>`;
    [zr, 0, -zr].forEach((v) => { g += `<text x="${L - 4}" y="${yz(v) + 3}" font-size="9" text-anchor="end" fill="currentColor" opacity=".7">${v < 0 ? "−" + num(Math.round(-v)) : num(Math.round(v))}</text>`; });
    D.forEach((d, i) => { if (+d.slice(8) === 1 || i === today) g += `<text x="${x(i)}" y="${H - 6}" font-size="9" text-anchor="middle" fill="currentColor" opacity=".7">${num(+d.slice(8))}/${num(+d.slice(5, 7))}</text>`; });
    $("mjofChart").innerHTML = g + "</svg>";
  }

  // the tropical belt, as the reference engine draws it: four maps on one frame (warm/cold event, the MJO component,
  // the Kelvin and the Rossby families of the 200 hPa velocity potential) with the same marker lines through them
  function lonTxt(x) {
    x = ((Math.round(x) % 360) + 360) % 360;
    return x === 0 || x === 180 ? `${num(x)}°` : x < 180 ? `${num(x)}° شرقًا` : `${num(360 - x)}° غربًا`;
  }
  // the Kelvin and Rossby maps as in Dr Khalid's charts: a week of analyses and the forecast, one frame a day,
  // each new frame faded in over the last so the waves move on smoothly
  // two cards since 29 Dec 2026 (Fahad: «افصل كل واحدة لحالها، بحيث أن خريطة روسبي تتحرك لوحدها وكلفن لوحدها»): their
  // sliders carry data-own, so the tab's shared time neither moves them nor follows them
  function twCard() { twOne("twCard", "twDay", "twr"); twOne("keCard", "keDay", "twk"); }
  function twOne(card, sl, kind) {
    const st = M.st, t = st.twf, r = $(sl);
    $(card).hidden = !t;
    if (!t) return;
    const n = t.days.length;
    const url = (k) => `${CL}fig/${kind}_${String(k).padStart(2, "0")}.png?v=${encodeURIComponent(st.updated)}`;
    const show = () => {
      const k = +r.value || 0, d = t.days[k], sg = $(card).querySelector(".tw-stage");
      const [a, b] = sg.querySelectorAll("img"), front = a.classList.contains("on") ? a : b.classList.contains("on") ? b : null;
      const back = front === a ? b : a, u = url(k);
      if (!front || front.dataset.u !== u) {
        back.onload = () => { if (back.naturalWidth) sg.style.aspectRatio = `${back.naturalWidth} / ${back.naturalHeight}`; back.classList.add("on"); if (front) front.classList.remove("on"); };  // the stage takes the picture's own shape, so no empty strip at the side
        back.dataset.u = u; back.src = u;
      }
      nearby([k - 1, k + 1].filter((i) => i >= 0 && i < n).map(url), $(card));
      const dd = d ? dayDiff(d) : 0;
      const lab = k <= t.t0 ? "تحليل" : dd === 0 ? "اليوم" : "توقع";   // t0 is the evening analysis of yesterday
      $(sl + "Label").textContent = d ? `${lab}: ${fmtDayD.format(dOf(d))}` : "";
    };
    r.max = n - 1;
    if (!r._set) { const ti = t.days.indexOf(todayISO()); r.value = ti >= 0 ? ti : t.t0; r._set = true; }
    r.oninput = show;
    r._tOf = (i) => t.days[i] && t.days[i] + "T12";
    show();
  }
  function beltCard() {
    const st = M.st, days = st.days || [];
    // hidden on 14 Nov 2026 at Fahad's request: the maps are rebuilt one by one with him
    const have = false && !!(st.figs && st.figs.kel && st.marks);
    $("beltCard").hidden = !have;
    if (!have) return;
    // one chart of the four maps stacked, with their colour bars and the marker key inside (since 15 Nov 2026);
    // the separate maps for older data
    const stack = !!st.belt_stack;
    const panels = stack ? [["belt", "اللوحة الاستوائية الشاملة: أربع خرائط بإطار واحد"]] : [["wc", "مؤشر الحدث الدافئ والبارد (جهد السرعة عند ٢٠٠ هكتوباسكال)"],
      ["mjoz", "مكوّن التذبذب عند ٨٠٠ هكتوباسكال"],
      ["kel", "موجات كلفن المتجهة شرقًا: جهد السرعة عند ٢٠٠ هكتوباسكال"],
      ["ros", "عائلة روسبي المتجهة غربًا: جهد السرعة عند ٢٠٠ هكتوباسكال"]];
    // the four maps scroll together, so the longitudes stay under each other; a button fits them to the width
    $("beltPanels").innerHTML = `<div class="seg" id="beltZoom"><button data-z="wide" class="${M.beltFit ? "" : "on"}">مكبّرة (اسحب يمينًا ويسارًا)</button><button data-z="fit" class="${M.beltFit ? "on" : ""}">العالم كله</button></div>
      <div class="figwrap belt-scroll${M.beltFit ? " fit" : ""}" dir="ltr">` +
      panels.map(([k, t], i) => `<div class="belt-panel${stack ? " stack" : ""}">${stack ? "" : `<h4 dir="rtl">${num(i + 1)}. ${t}</h4>`}<a id="belt_${k}_a" target="_blank" rel="noopener"><img id="belt_${k}" alt="${t}"></a></div>`).join("") +
      `</div>` + (stack ? "" : panels.map(([k, t], i) => st.figs[k] ? `<div class="legend mjo-legend"><b>${num(i + 1)}.</b> ${legendHTML(st.figs[k])}</div>` : "").join(""));
    document.querySelectorAll("#beltZoom button").forEach((b) => b.onclick = () => {
      M.beltFit = b.dataset.z === "fit";
      document.querySelectorAll("#beltZoom button").forEach((x) => x.classList.toggle("on", x === b));
      document.querySelector(".belt-scroll").classList.toggle("fit", M.beltFit);
    });
    const show = () => {
      const k = +$("beltDay").value || 0, kk = String(k).padStart(2, "0");
      panels.forEach(([p]) => {
        const url = `${CL}fig/${p}_${kk}.png?v=${encodeURIComponent(st.updated)}`;
        $(`belt_${p}`).src = url; $(`belt_${p}_a`).href = url;
      });
      const d = days[k];
      $("beltDayLabel").textContent = d ? dayLab(d) : "";
      const m = st.marks[k] || {};
      const chip = (c, t, x) => x == null ? "" : `<span><i style="background:${c}"></i>${t} ${lonTxt(x)}</span>`;
      $("beltMarks").innerHTML = chip("#d9775a", "مركز التذبذب", m.core) + chip("#a3202a", "الحدث الدافئ", m.warm) + chip("#2b4a7f", "الحدث البارد", m.cold);
    };
    $("beltDay").max = Math.max(0, days.length - 1);
    $("beltDay").oninput = show;
    $("beltDay")._tOf = (i) => days[i] && days[i] + "T12";
    show();
    twChart();
  }

  // the Kelvin and Rossby families over the Kingdom: the last 60 days and the forecast; bars: the rain spread
  function twChart() {
    const st = M.st, t = st.tw, m = st.mjof;
    if (!t) { $("twChart").innerHTML = ""; return; }
    const days = st.days || [], n = t.days.length, from = Math.max(0, n - 76);
    const D = t.days.slice(from), K = t.kel_ksa.slice(from), R = t.ros_ksa.slice(from);
    const cov = {}; if (m) m.days.forEach((d, i) => { if (m.cover[i] != null) cov[d] = m.cover[i]; });
    const W = 340, H = 160, L = 26, Rm = 6, T = 22, B = 22, iw = W - L - Rm, ih = H - T - B;
    const vr = Math.max(3, ...K.map(Math.abs), ...R.map(Math.abs)), x = (i) => L + (i + 0.5) * iw / D.length;
    const y = (v) => T + ih / 2 - (v / vr) * ih / 2;
    const cs = D.map((d) => cov[d]), cmax = Math.max(0.2, ...cs.filter((v) => v != null));
    const today = D.indexOf(days[0]);
    let g = `<svg viewBox="0 0 ${W} ${H}" style="direction:ltr" role="img" aria-label="موجات كلفن وروسبي فوق المملكة">`;
    cs.forEach((c, i) => { if (c != null && c > 0) { const h = (c / cmax) * ih; g += `<rect x="${x(i) - 1.6}" y="${T + ih - h}" width="3.2" height="${h}" fill="var(--sea)" opacity=".3"/>`; } });
    g += `<line x1="${L}" x2="${W - Rm}" y1="${y(0)}" y2="${y(0)}" stroke="currentColor" opacity=".3"/>`;
    if (today >= 0) g += `<line x1="${x(today)}" x2="${x(today)}" y1="${T}" y2="${T + ih}" stroke="currentColor" stroke-dasharray="3 3" opacity=".5"/>`;
    const line = (A, c) => `<polyline fill="none" stroke="${c}" stroke-width="1.8" points="${A.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ")}"/>`;
    g += line(K, "#e05a47") + line(R, "#1f7a80");
    [vr, 0, -vr].forEach((v) => { g += `<text x="${L - 4}" y="${y(v) + 3}" font-size="9" text-anchor="end" fill="currentColor" opacity=".7">${v < 0 ? "−" + num(Math.round(-v)) : num(Math.round(v))}</text>`; });
    D.forEach((d, i) => { if (+d.slice(8) === 1 || i === today) g += `<text x="${x(i)}" y="${H - 6}" font-size="9" text-anchor="middle" fill="currentColor" opacity=".7">${num(+d.slice(8))}/${num(+d.slice(5, 7))}</text>`; });
    g += `<rect x="${W - 18}" y="5" width="12" height="3" fill="#1f7a80"/><text x="${W - 22}" y="10" font-size="9" text-anchor="end" fill="currentColor">روسبي</text>`;
    g += `<rect x="${W - 70}" y="5" width="12" height="3" fill="#e05a47"/><text x="${W - 74}" y="10" font-size="9" text-anchor="end" fill="currentColor">كلفن</text>`;
    g += `<text x="${L}" y="10" font-size="9" text-anchor="start" fill="currentColor" opacity=".7">فوق المملكة، السالب داعم</text>`;
    $("twChart").innerHTML = g + "</svg>";
  }




  function pwModelHints() {
    const w = (ec) => ec ? "من توقع النموذج الأوروبي" : "من توقع جي إف إس";
    document.querySelectorAll(".pw-src").forEach((x) => {
      x.textContent = w(x.dataset.f === "map" ? M.st && M.st.pw_model === "ecmwf" : M.st && !!M.st.pw_ec);
    });
  }

  function mjoPwTable() {
    pwModelHints();
    // ECMWF when the night's run had it (Fahad, 20 Nov 2026), 16 days; the report keeps reading GFS (st.pw)
    // by region since 25 Nov 2026 (Fahad: «قسمها الى مناطق افضل»): st.pw_reg = the thirteen regions, Makkah and Madinah
    // split into coast and inland (server pwreg.py); an older mjo.json without it keeps the five boxes
    const st = M.st, rg = st.pw_reg && st.pw_reg.rows && st.pw_reg.rows.length ? st.pw_reg : null;
    const rows = (rg ? rg.rows : (st.pw_ec || st.pw || [])).filter((r) => r.d >= todayISO()).slice(0, 16);
    if (!rows.length) return;
    const list = rg ? rg.names.filter((n) => rows[0][n[0]])
      : [["west", "الحجاز والغرب"], ["southwest", "الجنوب الغربي"], ["central", "الوسط"], ["east", "الشرق"], ["north", "الشمال"]];
    let t = `<table class="pwt${rows.length > 10 ? " wide" : ""}"><tr><th></th>${rows.map((r) => `<th>${fmtDM.format(dOf(r.d))}</th>`).join("")}</tr>`;
    for (const [k, name, grp] of list) {
      t += `<tr${grp && k !== list[0][0] ? ' class="grp"' : ""}><td>${name}</td>` + rows.map((r) => {
        if (!r[k]) return "<td></td>";
        // shades of the site's blue on the dark page (Fahad, 16 Nov 2026): faint at 110 %, full from about 180 %
        const v = r[k].pct, a = Math.min(1, Math.max(0.16, (v - 100) / 80));
        const bg = v >= 110 ? `rgba(74,134,245,${a.toFixed(2)})` : "transparent", fw = v >= 130 ? 700 : 400;
        return `<td style="background:${bg};color:#fff;font-weight:${fw}">${num(v)}</td>`;
      }).join("") + "</tr>";
    }
    $("mjoPw").innerHTML = t + "</table>";
  }

  // ------------------------------------------------------------------ the day's verdict under every map
  // Fahad, 16 Dec 2026: «نضيف الأحكام تحت الخرائط … كيف نستخدم الخرائط وشرح لها وقراءة للحكم على اليوم، وإذا حركت الأيام
  // يعطيك قراءة على الأيام اللي حركها عليها». One box under each map: the verdict on the day (or hour) shown, read from the
  // same mjo.json numbers the map is drawn from; then where that day stands in the big picture (the tested wheel,
  // the fertility index and the next fertile window, the same answers as the report: one story); then how to use the map.
  const DV_MAPV = new Set(["poolV", "waveV"]);
  const DV_TONE = { sup: "wet", sup6: "mid", supr: "dry", mid: "mid", weak: "mid" };
  const WCLS_AR = { sup: "وهو طور داعم لأمطار المملكة", sup6: "وهو تمهيد ودعم ضعيف", supr: "وهو طور كابح لأمطار المملكة", mid: "وهو طور انتقالي" };
  const SEC_PLACE = { E1: "أفريقيا وغرب المحيط الهندي", E2: "شرق المحيط الهندي والقارة البحرية", W1: "المحيط الهادئ", W2: "الأمريكتين والأطلسي" };
  const ddm = (d) => fmtDMo.format(dOf(d));
  function whAt(d) {
    const W = ((M.st || {}).lowwarm || {}).pool, Wh = W && W.wheel;
    if (!Wh) return null;
    return (Wh.fc || []).find((x) => x.d === d) || (Wh.obs || []).find((x) => x.d === d) || null;
  }
  function whSay(p, vs) {
    const c = wheelCls(p);
    if (vs) return c === "weak" ? `أما العجلة المختبرة فضعيفة في هذا اليوم (السعة ${num(p.amp, 2)})، فلا دعم مداري يُعتمد عليه، والحكم لها`
      : `أما العجلة المختبرة فتضع التذبذب في الطور ${num(p.phase)} فوق ${AR_AREA[p.phase]}، ${WCLS_AR[c]}، والحكم لها`;
    return c === "weak" ? `العجلة المختبرة ضعيفة (السعة ${num(p.amp, 2)})، فلا دعم مداري يُعتمد عليه`
      : `العجلة المختبرة في الطور ${num(p.phase)} فوق ${AR_AREA[p.phase]}، ${WCLS_AR[c]}`;
  }
  function fertAt(d) {
    const r = (((M.st || {}).tabx || {}).fertility_rows || []).find((x) => x.d === d);
    return r ? TX.five(r) : null;
  }
  function winSay(d) {
    const N = (M.st || {}).nextwin;
    if (!N || !N.line) return "";
    if (N.state === "none" || !N.a) return "ولا نافذة خصب في مدى التوقع";
    const w = N.a === N.b || !N.b ? ddm(N.a) : N.a.slice(0, 7) === N.b.slice(0, 7) ? `${num(+N.a.slice(8))} إلى ${ddm(N.b)}` : `${ddm(N.a)} إلى ${ddm(N.b)}`;
    return d < N.a ? `وهذا اليوم قبل نافذة الخصب القادمة (${w})` : !N.b || d <= N.b ? `وهذا اليوم داخل نافذة الخصب القادمة (${w})` : `وهذا اليوم بعد نافذة الخصب القادمة (${w})`;
  }
  // the big picture of the day in one line; o.wheel false where the card's own verdict is the wheel
  function dvStory(d, o) {
    const out = [];
    const p = o.wheel === false ? null : whAt(d);
    if (p) out.push(whSay(p));
    const f = o.fert === false ? null : fertAt(d);
    if (f) out.push(`مؤشر الخصب ${num(f.total)} من ١٠٠`);
    const w = winSay(d);
    if (!out.length && !w) return "";
    return "في الصورة الكبرى: " + (out.length ? out.join("، و") + (w ? "، " + w : "") : w.replace(/^وهذا اليوم /, "هذا اليوم ")) + ".";
  }
  const twWord = (x, ref) => x <= -ref ? "داعمة بقوة" : x <= -ref / 3 ? "داعمة" : x < ref / 3 ? "محايدة" : x < ref ? "كابحة" : "كابحة بقوة";
  // one wave family over the Kingdom on day d (its own card since 29 Dec 2026)
  function twRead(d, key, nm) {
    const T = M.st.tw, i = T && T.days ? T.days.indexOf(d) : -1; if (i < 0) return null;
    const x = T[key + "_ksa"][i], ref = T[key + "_ref"] || 1; if (x == null) return null;
    const tone = x <= -ref / 3 ? "wet" : x >= ref / 3 ? "dry" : "mid";
    return { tone, t: `فوق المملكة في هذا اليوم: ${nm} ${twWord(x, ref)}`
      + (tone === "wet" ? "، فالأعلى يساعد الصعود إن وُجدت معه رطوبة وأخدود." : tone === "dry" ? "، فالأعلى يكبت الصعود." : "، فلا أثر واضح منها.") };
  }
  const maxBy = (xs, f) => xs.reduce((a, b) => (a == null || f(b) > f(a) ? b : a), null);
  // the 3-hourly frames of a day in a card's rows (o.hours [{h, ...}])
  const dayRow = (R, d) => R && R.rows ? R.rows.find((r) => r.d === d) : null;
  const KW_PTS = [["مكة والطائف", 21.45, 40.1], ["أبها", 18.22, 42.5], ["الرياض", 24.7, 46.7], ["تبوك", 28.4, 36.6]];
  const DV = {
    phCard: { sl: "phDay", wheel: false,
      how: "حرّك الشريط ليمشي التوقع يومًا بعد يوم، وانظر أين تقع النقطة الأخيرة: داخل القوس المرجاني (الأطوار ٧ و٨ و١) دعم لأمطارنا، وفي ٢ و٣ و٤ كبح، وداخل الدائرة المتقطعة ضعف لا يُعتمد عليه.",
      read(d) {
        const p = whAt(d); if (!p) return null;
        const c = wheelCls(p), k = dayDiff(d);
        const conf = k <= 0 ? "" : k <= 7 ? "، والثقة في التوقع عالية" : k <= 12 ? "، والثقة في التوقع متوسطة" : "، والثقة في التوقع منخفضة";
        return { tone: DV_TONE[c], t: (c === "weak" ? `التذبذب ضعيف (السعة ${num(p.amp, 2)})، فلا طور مؤثر`
          : `الطور ${num(p.phase)} فوق ${AR_AREA[p.phase]} بسعة ${num(p.amp, 2)}، ${WCLS_AR[c]}`) + conf + "." };
      } },
    hovCard: { sl: "phDay", wheel: false,
      how: "اقرأه من الأعلى إلى الأسفل يومًا بعد يوم، وتابع اللون المرجاني: إذا عبر الخط المتقطع من جانب المحيط الهندي إلى جانب الهادئ والأطلسي فتلك علامة مبكرة لأسبوع أكثر مطرًا بعد ٧ إلى ١٠ أيام. الخط المرجاني هو اليوم المختار في مخطط الأطوار فوقه.",
      read(d) {
        const H = hovCard.H, r = H && (H.rows || []).find((x) => x.d === d); if (!r || !r.s) return null;
        const ks = ["E1", "E2", "W1", "W2"], i = r.s.indexOf(Math.max(...r.s));
        let t = r.s[i] > 0.3 ? `أدفأ القطاعات في هذا اليوم فوق ${SEC_PLACE[ks[i]]}` : "لا قطاع دافئ بوضوح في هذا اليوم";
        const tone = r.we >= 0.85 ? "wet" : r.we <= -0.85 ? "dry" : "mid";
        t += tone === "wet" ? "، والدفء يميل إلى جانب الهادئ والأطلسي: علامة مبكرة لأسبوع أكثر مطرًا بعد ٧ إلى ١٠ أيام"
          : tone === "dry" ? "، والدفء باقٍ في جانب المحيط الهندي: علامة كبح للأسبوع الذي يليه بعد ٧ إلى ١٠ أيام"
          : "، والجانبان متقاربان، فلا إنذار مبكر منه";
        t += r.fc ? " (من توقع النموذج الأمريكي، وقد يتبدل من تشغيلة لأخرى)" : "";
        // one story (Fahad 11 Dec 2026): when the chart leans the other way from the tested wheel, the wheel decides
        const p = whAt(d), c = p && wheelCls(p);
        if (p && ((tone === "wet" && c !== "sup") || (tone === "dry" && c === "sup"))) {
          t += `. ${whSay(p, true)}`; return { tone: DV_TONE[c], t: t + "." };
        }
        if (p) t += `، ويتفق ذلك مع ${whSay(p)}`;
        return { tone, t: t + "." };
      } },
    poolCard: { sl: "poolDay", wheel: false,
      how: "اختر الطبقة من الأزرار ثم حرّك الأيام: المرجاني حدث دافئ يساعد على السحب، والفيروزي بارد يكبتها. المهم موضع المرجاني على خط الاستواء: فوق الهادئ وأفريقيا يقرّب الدعم، وفوق المحيط الهندي يبعده. والمخططان تحت الخريطة يقولان متى ينتهي الكبح ومتى يقترب الدعم.",
      read(d) {
        const pool = (M.st.lowwarm || {}).pool, row = pool && (pool.rows || []).find((x) => x.d === d);
        if (!row || row.wcls == null) return null;
        const W = { sup: ["wet", "الحدث الدافئ أقوى في القطاعين الغربيين (الهادئ وما بعده)، وهذا داعم بعد ٣ إلى ٥ أيام"],
          supr: ["dry", "الحدث الدافئ متركز في القطاعين الشرقيين (المحيط الهندي والقارة البحرية)، وهذا كابح للأيام الخمسة التالية"],
          mid: ["mid", "الحدث متوازن بين الشرق والغرب، فالإشارة محايدة"] }[row.wcls] || ["mid", "الإشارة محايدة"];
        let [tone, t] = W;
        const p = whAt(d);
        if (p) {
          const c = wheelCls(p), agree = (c === "sup") === (row.wcls === "sup") && (c === "supr") === (row.wcls === "supr");
          if (!agree) { t += `. ${whSay(p, true)}`; tone = DV_TONE[c]; }
          else t += `، ويتفق ذلك مع ${whSay(p)}`;
        }
        // «الطريق المبكر» (lowwarm.early_path, Fahad 19 Dec 2026): the week's push east, with the event west-heavy = warning
        const EPK = { warn: "الطريق المبكر: الحدث متركز في الغرب ويندفع شرقًا خلال الأسبوع، وهذا إنذار مبكر (تاريخيًا يكون الأسبوع الذي يبدأ بعد ٧ أيام ممطرًا في ٥٦٪ من المرات مقابل ٣٨٪ معتادًا)",
          prep: "الطريق المبكر: الدفء يندفع شرقًا نحو غرب الهادي، لكن الحدث لم يتركز في الغرب بعد، فهذا تمهيد لا إنذار",
          back: "الطريق المبكر: الدفء يرتد غربًا نحو المحيط الهندي هذا الأسبوع" };
        const x = [row._sub, EPK[row.epk]].filter(Boolean).join(". ");
        return { tone, t: t + ".", x: x ? x + "." : "" };
      } },
    twCard: { sl: "twDay",
      how: "انظر إلى لون المملكة وحرّك الأيام: المرجاني تباعد في الأعلى يساعد الهواء على الصعود، والفيروزي يكبته. روسبي تتحرك غربًا، فتابع متى يصل المرجاني إلينا. وهي عامل مساعد لا يكفي وحده للمطر.",
      read(d) { return twRead(d, "ros", "روسبي"); } },
    keCard: { sl: "keDay",
      how: "انظر إلى لون المملكة وحرّك الأيام: المرجاني تباعد في الأعلى يساعد الهواء على الصعود، والفيروزي يكبته. كلفن تتحرك شرقًا، فتابع متى يصل المرجاني إلينا. وهي عامل مساعد لا يكفي وحده للمطر.",
      read(d) { return twRead(d, "kel", "كلفن"); } },
    rivCard: { sl: "rivDay", wheel: false,
      how: "ابدأ بالكرة الأرضية واضغط ▶: كم يدخل النهر إلى بحر العرب، ثم انتقل إلى «السعودية» لترى إلى أي بوابة يمتد على ساحل البحر الأحمر (الجنوبية من جازان إلى الليث، والوسطى من الليث إلى رابغ، والشمالية من رابغ إلى حقل). والشريط تحت خريطة «السعودية» يقول متى يلتقي النهر بالحدث الدافئ وإشارة MJO؛ فاليوم المؤطر بالمرجاني هو يوم اجتماع الثلاثة.",
      read(d) {
        const R = RIV(), r = dayRow(R, d); if (!r || !r.text) return null;
        const g = r.g || {}, G = R.gate || {};
        // the three coast gates (Fahad 16 Dec 2026: south Jazan-Al-Lith, middle Al-Lith-Rabigh, north Rabigh-Haql); older
        // data without them keeps the Jeddah-Makkah gate
        const CG = ["gs", "gm", "gn"].filter((q) => g[q] != null);
        const tone = CG.length ? (CG.some((q) => g[q] >= (G[q] || 200)) ? "wet" : CG.some((q) => g[q] >= 0.75 * (G[q] || 200)) ? "mid" : "dry")
          : g.hj >= (G.hj || 200) ? "wet" : g.sw >= (G.sw || 100) ? "mid" : "dry";
        const z = r.gz && r.gz.hj, x = [];
        if (z != null) x.push(z >= 1 ? "والنهر عند ساحل جدة ومكة أقوى من معتاده بوضوح، وأمطرت الحجاز في مثل هذه الأيام في ٣٦٪ من الحالات في الاختبار."
          : z >= 0.5 ? "والنهر عند ساحل جدة ومكة فوق معتاده قليلًا." : z > -0.5 ? "والنهر عند ساحل جدة ومكة قريب من معتاده." : "والنهر عند ساحل جدة ومكة دون معتاده.");
        if (R.first_text) x.push(R.first_text + ".");
        const O = RIV_OTHER(), o = O && dayRow(O.R, d);
        if (o && o.text) x.push(`وللمقارنة، النموذج ${O.n}: ${o.text}.`);
        return { tone, t: r.text + ".", x: x.join(" ") };
      } },
    rstCard: { sl: "rstDay", move: ["rstNow"], wheel: false,
      how: "اضغط ▶ لترى حركة العواصف، والخط هو مسار مركزها. وكلما اشتد اللون زاد احتمال عاصفة رعدية شديدة في تلك الساعة. الحكم أعلاه لليوم كله، والسطر بعده للساعة المعروضة.",
      read(d) {
        const R = RIV(), k = R && R.rows ? R.rows.findIndex((r) => r.d === d) : -1; if (k < 0) return null;
        const dayMax = (Q, q) => { const h = (Q.storm_hrs || [])[q] || []; return h.length ? [0, 1, 2].map((i) => Math.max(0, ...h.map((x) => (x.z || [])[i] || 0))) : Q.rows[q].hijaz; };
        const SECT = ["البوابة الشمالية (من رابغ إلى حقل)", "البوابة الوسطى (من الليث إلى رابغ)", "البوابة الجنوبية (من جازان إلى الليث)"];
        const z = dayMax(R, k);
        if (!z) return null;
        const m = Math.max(...z), i = z.indexOf(m);
        const tone = m >= 20 ? "wet" : m >= 5 ? "mid" : "dry";
        const t = m < 5 ? "فرصة العواصف الرعدية الشديدة ضعيفة على سواحل الحجاز في هذا اليوم (دون ٥٪)"
          : `أعلى احتمال لعاصفة رعدية شديدة في هذا اليوم على ${SECT[i]} بنحو ${num(m)}٪` + (m >= 20 ? "، وهي فرصة تستحق المتابعة" : "، وهي فرصة محدودة");
        const O = RIV_OTHER(), q = O && O.R.rows ? O.R.rows.findIndex((r) => r.d === d) : -1, y = q >= 0 ? dayMax(O.R, q) : null;
        const pc = (v) => (v || 0) < 1 ? "دون ١٪" : num(v) + "٪";
        return { tone, t: t + ".", x: y ? `وللمقارنة، أعلى احتمال في النموذج ${O.n} لليوم نفسه: الشمالية ${pc(y[0])}، والوسطى ${pc(y[1])}، والجنوبية ${pc(y[2])}.` : "" };
      } },
    mixCard: { sl: "mixDay", move: ["mixNow"], wheel: false, fert: false, win: false,
      how: "انظر أولًا إلى أشد المناطق لونًا، ثم إلى الرموز تحت اسمها لتعرف ما الحاضر وما الناقص، واضغط ▶ لترى اليوم الذي تجتمع فيه العناصر.",
      read(d) {
        const r = ((M.st.mix_ec || {}).days || []).find((x) => x.d === d); if (!r) return null;
        const W = ["الرفع", "الرطوبة العميقة", "النهر الجوي", "الأخدود"], sum = (a) => a.reduce((x, y) => x + y, 0);
        const by = (n) => Object.keys(r.r).filter((k) => sum(r.r[k]) === n), four = by(4), three = by(3), two = by(2);
        const miss = [...new Set(three.map((k) => r.r[k].indexOf(0)))];
        if (!four.length && !three.length) return { tone: two.length ? "mid" : "dry", t: two.length ? `لا يجتمع أكثر من عنصرين في هذا اليوم، وذلك على ${arList(two)}، ففرصة المطر الواسع ضعيفة.` : "العناصر متفرقة في هذا اليوم، فالمطر الواسع مستبعد." };
        return { tone: "wet", t: [four.length ? `العناصر الأربعة تجتمع على ${arList(four)}` : "", three.length ? `${four.length ? "وثلاثة منها" : "ثلاثة عناصر تجتمع"} على ${arList(three)}` : ""].filter(Boolean).join("، ") + ".",
          x: (miss.length === 1 ? `والناقص حيث اجتمعت ثلاثة هو ${W[miss[0]]}. ` : "") + `في اختبار الموسم الماضي وقع المطر الواسع في ${[four.length ? "٨٩٪ من حالات اجتماع الأربعة" : "", three.length ? "٣٣٪ من حالات اجتماع ثلاثة" : ""].filter(Boolean).join("، و")}، وتقل الدقة كلما ابتعد اليوم.` };
      } },
    meetCard: { sl: "meetDay", move: ["meetNow"], wheel: false, fert: false, win: false,
      how: "اضغط ▶ وتابع الخط المتقطع وهو يتقدم من الغرب: كلما اقترب من المملكة وفوقها لون فيروزي وخطوط مرجانية متحركة من الجنوب، تهيأت الفرصة للمطر أمامه، وخلفه يجف الهواء. الحكم أعلاه لليوم كله، والسطر تحته للساعة المعروضة.",
      read(d) {
        const A = M.st.meet_ec; if (!A) return null;
        const I = A.t.map((t, i) => i).filter((i) => A.t[i].slice(0, 10) === d); if (!I.length) return null;
        const i = I.reduce((a, b) => (A.sh[b] > A.sh[a] ? b : a)), s = A.sh[i], r = A.rg[i], lead = (Date.parse(d) - Date.parse(A.t[0].slice(0, 10))) / 864e5;
        const far = lead > 7 ? " وهذه إشارة مبكرة، فدقة موضع الأخدود بعد سبعة أيام ضعيفة." : lead > 5 ? " وقد يتقدم الموعد أو يتأخر لبعد اليوم." : "";
        if (s < 5) return { tone: "dry", t: "لا يلتقي الأخدود بالرطوبة فوق المملكة في هذا اليوم، فالمطر الواسع مستبعد.", x: (far || "وقد يقع مطر محلي محدود على المرتفعات.").trim() };
        const w = `${r.length ? `، وأوسعه على ${arList(r.slice(0, 4))}` : ""}، وذروته ${HR_LAB[+A.t[i].slice(11)]}.`;
        return s < 20 ? { tone: "mid", t: `لقاء محدود بين الأخدود والرطوبة على ${num(s)}٪ من المملكة${w}`, x: "في اختبار الموسم الماضي وقع المطر الواسع في يوم واحد من ٢٠ يومًا كهذا." + far }
          : { tone: "wet", t: `الأخدود يلتقي بالرطوبة على ${num(s)}٪ من المملكة${w}`, x: "في اختبار الموسم الماضي وقع المطر الواسع في ١٢ يومًا من ٣١ يومًا كهذا." + far };
      } },
    airCard: { sl: "airDay", move: ["airNow"], wheel: false, fert: false, win: false,
      how: "اضغط ▶ لترى الهواء وهو يتحرك: حيث تلتقي الأسهم ويحمرّ اللون يصعد الهواء فتُهيأ الفرصة للسحب إن وُجدت رطوبة، وحيث تتفرق الأسهم ويزرقّ اللون يهبط الهواء فتضعف. الحكم أعلاه لليوم كله، والسطر تحته للساعة المعروضة.",
      read(d) {
        const A = M.st.air_ec, r = A && (A.days || []).find((x) => x.d === d); if (!r) return null;
        const all = (a) => a.length >= 11, L = (a) => arList(a.slice(0, 5)) + (a.length > 5 ? " وغيرها" : "");
        if (!r.up.length) return { tone: r.dn.length ? "dry" : "mid", t: all(r.dn) ? "الهبوط يغلب على المملكة كلها في هذا اليوم، فالسحب الواسعة مستبعدة."
          : "لا يغلب الصعود على أي منطقة في هذا اليوم" + (r.dn.length ? `، والهبوط أوضح ما يكون على ${L(r.dn)}.` : ".") };
        return { tone: "wet", t: (all(r.up) ? "الصعود يغلب على معظم المملكة في هذا اليوم" : `الصعود يغلب في هذا اليوم على ${L(r.up)}`)
          + (r.dn.length ? `، والهبوط على ${L(r.dn)}.` : "."), x: "والصعود يهيئ الجو للسحب، ولا يمطر إلا مع رطوبة كافية." };
      } },
    waveCard: { sl: "waveDay", fert: false, move: ["waveNow"],
      how: "اضغط ▶ لتمشي الخريطة كل ٣ ساعات، وتابع الفيروزي (الأخاديد) وهو يتقدم من الغرب: الأخدود الذي يقترب من شمال المملكة أو البحر الأحمر يرفع الهواء، والمرتفع المرجاني فوقنا يكبت السحب. والأخدود لا يمطر إلا إذا وجد رطوبة.",
      read(d) {
        const r = (M.st.waves || []).find((x) => x.d === d); if (!r) return null;
        const t = r.trough, g = r.ridge, ridgeNear = g && g.lat >= 15 && g.lat <= 33 && g.lon >= 34 && g.lon <= 56;
        const f = fertAt(d), pw = f && f.drv ? f.drv.pw : null;
        const moist = pw == null ? "" : pw >= 10 ? "، والرطوبة معه جيدة" : pw >= 5 ? "، والرطوبة معه متوسطة" : "، لكن الرطوبة ضعيفة فهو برد أكثر منه مطر";
        if (!t) return { tone: ridgeNear ? "dry" : "mid", t: (ridgeNear ? "مرتفع موجي فوق المملكة يكبت السحب" : "لا أخدود مؤثر قرب المملكة") + "." };
        const v = Math.abs(t.v), kind = v >= 60 ? "عميق" : v >= 30 ? "متوسط" : "ضعيف";
        return { tone: pw != null && pw < 5 ? "mid" : "wet", t: `أخدود ${kind} فوق ${t.area} بعمق ${num(v)} م${moist}.`,
          x: (ridgeNear ? `ومرتفع موجي فوق المملكة بارتفاع ${num(Math.abs(g.v))} م. ` : "") + (f ? `مؤشر الخصب لهذا اليوم ${num(f.total)} من ١٠٠ (الأخدود ${num(f.drv.trough, 1)} والرطوبة ${num(f.drv.pw, 1)} من ٢٠ لكل منهما).` : "") };
      } },
    jetCard: { sl: "jetDay", move: ["jetNow"],
      how: "اضغط ▶ لتمشي الخريطة كل ٣ ساعات: الألوان التيار النفاث وسرعته، والمنقّط أماكن الرفع في الأعلى. حين يقع الرفع فوق منطقة فيها رطوبة تنشأ السحب. الحكم أعلاه لليوم كله، والسطر بعده للساعة المعروضة.",
      read(d) {
        const r = dayRow(M.st.jet, d); if (!r || !(r.hours || []).length) return null;
        const up = {}, dn = {}; let v = 0;
        r.hours.forEach((o) => { (o.up || []).forEach(([n, p]) => { up[n] = Math.max(up[n] || 0, p); }); (o.dn || []).forEach(([n, p]) => { dn[n] = Math.max(dn[n] || 0, p); }); v = Math.max(v, o.v || 0); });
        const U = Object.keys(up).sort((a, b) => up[b] - up[a]), D = Object.keys(dn).filter((n) => !up[n]);
        const tone = U.length ? "wet" : D.length ? "dry" : "mid";
        const t = U.length ? `رفع علوي في هذا اليوم فوق ${arList(U.slice(0, 4))}، أقواه فوق ${U[0]}` : "لا رفع علوي واضح فوق المملكة في هذا اليوم";
        return { tone, t: t + (D.length ? `، وهبوط فوق ${arList(D.slice(0, 3))}` : "") + (v ? `، وأقوى التيار قرب الجزيرة نحو ${num(v)} م/ث` : "") + "." };
      } },
    kwCard: { sl: "kwDay", wheel: false, fert: false, win: false,
      how: "الأسهم تشير إلى وجهة الرياح والألوان سرعتها. عند ٧٠٠ تابع الأسهم فوق الغرب والجنوب: القادمة من الجنوب والغرب تحمل هواء البحر الرطب إلى الجبال وتوجّه السحب. وعند ٥٠٠ تكشف الأسهم القوية مسار الأخدود. المس أي موضع لترى الرياح فيه.",
      read(d) {
        const K = M.st.ksa, k = K ? K.days.indexOf(d) : -1; if (k < 0 || !KW.data) return null;
        const lev = KW.lay, out = [], dirs = {};
        KW_PTS.forEach(([n, la, lo]) => {
          const uv = kwAt(k, lev, la, lo); if (!uv) return;
          const sp = Math.hypot(uv[0], uv[1]), di = Math.round((((Math.atan2(-uv[0], -uv[1]) * 180 / Math.PI) + 360) % 360) / 45) % 8;
          dirs[n] = { sp, di, v: uv[1], u: uv[0] };
          out.push(`${n} ${sp < 1 ? "هادئة" : `${KW_DIRS[di]} ${num(sp)} م/ث`}`);
        });
        if (!out.length) return null;
        let tone = "mid", t;
        if (lev === "7") {
          const w = ["مكة والطائف", "أبها"].map((n) => dirs[n]).filter(Boolean);
          const moist = w.filter((o) => o.sp >= 2 && [4, 5, 6].includes(o.di)).length, dry = w.filter((o) => o.sp >= 2 && [0, 1, 2].includes(o.di)).length;
          tone = moist ? "wet" : dry ? "dry" : "mid";
          t = moist ? "الرياح عند ٧٠٠ فوق الغرب والجنوب قادمة من الجنوب أو الغرب، فتحمل الرطوبة نحو المرتفعات"
            : dry ? "الرياح عند ٧٠٠ فوق الغرب والجنوب قادمة من البر (شمالية أو شرقية)، فهي جافة لا تغذي السحب"
            : "الرياح عند ٧٠٠ فوق الغرب والجنوب ضعيفة أو متقلبة، فلا تغذية واضحة للمرتفعات";
        } else {
          const n = ["تبوك", "الرياض"].map((x) => dirs[x]).filter(Boolean), fast = n.filter((o) => o.sp >= 20 && [5, 6].includes(o.di)).length;
          tone = fast ? "wet" : "mid";
          t = fast ? "رياح جنوبية غربية أو غربية قوية عند ٥٠٠ فوق الشمال أو الوسط، وهي علامة أخدود يمر بالمملكة"
            : "لا رياح قوية من الجنوب الغربي عند ٥٠٠، فلا أخدود فعّال يمر بالمملكة في هذا اليوم";
        }
        return { tone, t: t + ".", x: `عند ${lev === "7" ? "٧٠٠" : "٥٠٠"} في الثالثة عصرًا: ${out.join("، ")}.` };
      } },
    tcCard: { sl: "tcDay", move: ["tcNow"], wheel: false, fert: false, win: false,
      how: "اضغط ▶ لتمشي الخريطة كل ٣ ساعات: الرملي فالمرجاني فالنبيذي حيث تتصادم الرياح السطحية فيصعد الهواء. التصادم فوق طاقة عدم استقرار جيدة يعني سحبًا رعدية، وعلى الحافة (الهدا والشفا) قد تنحدر السحب نحو مكة. الحكم أعلاه لليوم، وما بعده للساعة المعروضة وتفاصيلها.",
      read(d) {
        const T = M.st.taifc, r = T && (T.rows || []).find((x) => x.d === d); if (!r || !r.where) return null;
        const w = r.where === "east" && r.fuel === false ? "eastdry" : r.where;
        const cape = Math.max(r.cape_edge || 0, r.cape_east || 0);
        const tone = w === "weak" ? "dry" : cape >= 250 ? "wet" : "mid";
        return { tone, t: `حول الطائف: ${TC_WHERE[w]}` + (w === "weak" || w === "eastdry" ? "" : cape >= 250 ? `، ومعه طاقة جيدة (${num(cape)} جول/كجم) فقد تنشأ سحب رعدية` : "، والطاقة معه محدودة فالسحب إن نشأت ضعيفة") + (dayDiff(d) > 0 ? " (توقع)." : ".") };
      } },
    ktCard: { sl: "ktDay", move: ["ktNow"], wheel: false, fert: false, win: false,
      how: "اختر الطبقة ثم اضغط ▶: الحرارة السطحية تتبع برد الليل ودفء النهار في كل مدينة، والحرارة عند ٥٠٠ تقول هل الهواء العلوي بارد فيزيد عدم الاستقرار. والأعمدة تحت الخريطة حرارة المدن.",
      read(d) {
        const K = M.st.ksa, k = K ? K.days.indexOf(d) : -1; if (k < 0) return null;
        const hs = (K.hrs || [])[k] || [], lay = KT.lay;
        if (lay === "kt2") {
          const all = hs.filter((x) => x.t && x.t.kt2);
          const night = all.find((x) => x.h === 6) || all.find((x) => x.h === 3) || all[0], day = all.find((x) => x.h === 15) || all[all.length - 1];
          if (!night) return null;
          return { tone: "mid", t: `فجر هذا اليوم: ${night.t.kt2}.`, x: day && day !== night ? `وعصره: ${day.t.kt2}.` : "" };
        }
        const o = hs.find((x) => x.h === 15) || hs.find((x) => x.h === 12) || hs[0], t = o && o.t && o.t.kt5;
        return t ? { tone: "mid", t: `عصر هذا اليوم: ${t}.` } : null;
      } },
    ksaCard: { sl: "ksaDay", move: ["ksaLow"], wheel: false, fert: false, win: false,
      how: "اختر الطبقة ثم اضغط ▶: الرطوبة عند ٧٠٠ و٥٠٠ تقول هل الجو رطب بما يكفي للسحب (٧٠٪ فأكثر)، والحرارة عند ٥٠٠ تقول هل الهواء العلوي بارد فيزيد عدم الاستقرار. المس أي موضع لترى قيمته.",
      read(d) {
        const K = M.st.ksa, k = K ? K.days.indexOf(d) : -1; if (k < 0) return null;
        const lay = M.ksaLayer || "krh7", hs = (K.hrs || [])[k] || [];
        const o = hs.find((x) => x.h === 15) || hs.find((x) => x.h === 12) || hs[0], t = o && o.t && o.t[lay];
        if (!t) return null;
        const tone = lay === "kt5" ? "mid" : /^لا رطوبة/.test(t) ? "dry" : /رطوبة عالية/.test(t) ? "wet" : "mid";
        return { tone, t: `عصر هذا اليوم: ${t}.` };
      } },
    rsCard: { sl: "rsDay", move: ["rsNow"], wheel: false, fert: false, win: false,
      how: "اضغط ▶ لتمشي الخريطة كل ٣ ساعات: الأسهم المرجانية رياح جنوبية تحمل هواء البحر الدافئ الرطب نحو السواحل، والفيروزية شمالية تكبته، والخط النبيذي حيث تلتقيان؛ ما جنوبه أوفر حظًا بالسحب الساحلية. الحكم أعلاه لعصر اليوم، والسطر بعده للساعة المعروضة.",
      read(d) {
        const r = dayRow(M.st.rsflow, d); if (!r || !r.text) return null;
        const tone = (r.score || 0) > 0 ? "wet" : r.north === "blocked" && !r.south ? "dry" : "mid";
        return { tone, t: r.text[0] + ".", x: r.text.slice(1).map((x) => x + ".").join(" ") };
      } },
    tpCard: { sl: "tpDay", move: ["tpNow"], wheel: false, fert: false, win: false,
      how: "اضغط ▶ لتمشي الخريطة كل ٣ ساعات: الألوان طاقة عدم الاستقرار، وتابع هل يتصل لسانها من البحر الأحمر إلى نجد والقصيم والوسطى؛ الاتصال يعني فرصة مطر أوسع في الداخل. الحكم أعلاه لعصر اليوم، والسطر بعده للساعة المعروضة.",
      read(d) {
        const r = dayRow(M.st.rsflow, d); if (!r || r.inland == null) return null;
        const LV = { none: ["dry", "طاقة البحر محصورة على البحر والساحل ولم تدخل الداخل"], start: ["mid", "بداية دخول لطاقة البحر نحو الداخل"],
          clear: ["wet", "توغّل واضح لطاقة البحر داخل الجزيرة، ومعه تزيد فرصة مطر واسع في الداخل"] }[r.inland] || ["mid", ""];
        if (!LV[1]) return null;
        return { tone: LV[0], t: LV[1] + ((r.inland_share || 0) >= 0.5 ? `، وتغطي ${num(r.inland_share, 1)}٪ من نجد والقصيم والوسطى.` : ".") };
      } },
  };
  function dvBox(id) {
    const card = $(id), o = DV[id];
    if (!card) return null;
    let b = card.querySelector(":scope > .dv");
    if (b) return b;
    const anchor = [...card.querySelectorAll(":scope > .mjo-time")].pop() || card.querySelector(":scope > .figwrap");
    if (!anchor) return null;
    b = document.createElement("div"); b.className = "dv";
    b.innerHTML = `<div class="dv-h"><i></i><span></span></div><p class="dv-t"></p><p class="dv-x"></p><div class="dv-m"></div><p class="dv-s"></p><p class="dv-how"><b>كيف تستخدمها:</b> <span></span></p>`;
    anchor.after(b);
    (o.move || []).forEach((m) => { const el = $(m); if (el) b.querySelector(".dv-m").appendChild(el); });
    b.querySelector(".dv-how span").textContent = o.how;
    return b;
  }
  function dvShow(id) {
    const o = DV[id], card = $(id), sl = o && $(o.sl);
    if (!o || !card || card.hidden || !M.st || !sl || !sl._tOf) return;
    const t = sl._tOf(+sl.value), d = t && t.slice(0, 10);
    const b = dvBox(id); if (!b) return;
    let r = null;
    try { r = d ? o.read(d) : null; } catch (e) { r = null; }
    b.classList.toggle("empty", !r);
    const rel = d ? dayLab(d).split(":")[0] : "";
    b.querySelector(".dv-h span").innerHTML = d ? `الحكم على يوم ${fmtDayD.format(dOf(d))} <small>${rel}</small>` : "";
    b.querySelector(".dv-h i").className = r ? r.tone || "mid" : "mid";
    b.querySelector(".dv-t").textContent = r ? r.t : "لا تتوفر قراءة لهذا اليوم.";
    b.querySelector(".dv-x").textContent = (r && r.x) || "";
    b.querySelector(".dv-x").hidden = !(r && r.x);
    const s = r && o.win !== false ? dvStory(d, o) : "";
    b.querySelector(".dv-s").textContent = s; b.querySelector(".dv-s").hidden = !s;
  }
  function dvAll() { Object.keys(DV).forEach(dvShow); }
  // the composite picture reads each day's verdict of a card (compmaps.js, Fahad 19 Dec 2026)
  window.SWRF_DV = { read(id, d) { const o = DV[id]; if (!o || !o.read || !M.st) return null; try { return o.read(d); } catch (e) { return null; } } };
  // any slider, ▶ or layer button of a card redraws its verdict once the card has drawn the frame
  const dvLater = (e) => {
    const c = e.target && e.target.closest && e.target.closest("[data-sec]");
    if (!c) return;
    setTimeout(() => {
      if (DV[c.id]) dvShow(c.id);
      if (c.id === "phCard") dvShow("hovCard");
    }, 0);
  };
  $("p-mjo").addEventListener("input", dvLater, true);
  $("p-mjo").addEventListener("click", dvLater, true);

  // ------------------------------------------------------------------ tabs
  // previous / play / next under every day slider of the oscillation tab; they drive the slider, so each card's own oninput draws the frame
  const PL = { timer: null, btn: null };
  function plStop() { if (PL.timer) { clearTimeout(PL.timer); PL.timer = null; PL.gen = (PL.gen || 0) + 1; PL.btn.textContent = "▶"; PL.btn.setAttribute("aria-label", "تشغيل"); } }
  // the map picture of a slider's card, and a promise for when its shown frame has arrived (16 Dec 2026, Fahad: the time
  // buttons answered late; every step loaded every map of the tab at once, so the map in hand waited behind the others)
  const mapImg = (r) => { const c = r && r.closest(".card"); return c && (c.querySelector(".wv-stage img.nxt") || c.querySelector(".figwrap img, .ksa-map img")); };
  function imgReady(img, cap) {
    const gb = img && img.closest(".card") && img.closest(".card")._globe;   // a card showing its turning globe waits for that
    if (gb && img.closest(".card").classList.contains("gl-on")) return Promise.race([gb.ready, new Promise((r) => setTimeout(r, cap))]);
    return new Promise((res) => {
      if (!img || !img.getAttribute("src") || (img.complete && img.naturalWidth)) return res();
      let done = false; const fin = () => { if (done) return; done = true; img.removeEventListener("load", fin); img.removeEventListener("error", fin); res(); };
      img.addEventListener("load", fin); img.addEventListener("error", fin); setTimeout(fin, cap);
    });
  }
  const onScreen = (el, pad) => { if (!el) return false; const b = el.getBoundingClientRect(); return b.height > 0 && b.bottom > -pad && b.top < innerHeight + pad; };
  function plStep(r, d) {
    const n = +r.max + 1; if (n < 2) return;
    r.value = (+r.value + d + n) % n; r.dispatchEvent(new Event("input"));
  }
  // one time for each tab (Fahad, 2 Dec 2026: «وقت واحد لكل تبويب»): moving any map's slider (or ▶) moves every other
  // map of the same tab to the nearest frame of the same moment, the same day first; each slider tells its frame times
  // through _tOf(i) -> "YYYY-MM-DDTHH" (Makkah time)
  const TBUS = { busy: false };
  window.SWRF_TBUS = TBUS;   // the composite picture (compmaps.js) steps sliders without moving the rest of the tab
  function tbusNearest(o, t) {
    const n = +o.max + 1, tm = Date.parse(t + ":00:00Z"), day = t.slice(0, 10);
    let best = -1, bd = Infinity, bestSame = -1, bdSame = Infinity;
    for (let i = 0; i < n; i++) {
      const u = o._tOf(i); if (!u) continue;
      const d = Math.abs(Date.parse(u + ":00:00Z") - tm);
      if (d < bd) { bd = d; best = i; }
      if (u.slice(0, 10) === day && d < bdSame) { bdSame = d; bestSame = i; }
    }
    return bestSame >= 0 ? bestSame : bd <= 36 * 3600e3 ? best : -1;
  }
  $("p-mjo").addEventListener("input", (e) => {
    const r = e.target;
    if (TBUS.busy || !r || r.type !== "range" || !r._tOf || "own" in r.dataset) return;
    const sec = r.closest("[data-sec]"), t = r._tOf(+r.value);
    r._pend = null;
    if (!sec || !t) return;
    (TBUS.t || (TBUS.t = {}))[sec.dataset.sec] = t;
    const bs = sec.dataset.sec === "conv" ? txClock.st : sec.dataset.sec === "pw" ? txHum.st : null;
    if (bs && bs.draw) setTimeout(bs.draw, 0);   // the boards' cursor follows the tab's time
    if (sec.dataset.sec === "resp" && txFert.go) txFert.go(t.slice(0, 10));   // the fertility day follows the maps (16 Dec 2026)
    // the map in hand first: the other maps of the tab follow once its frame has arrived, and only those on screen;
    // the ones out of sight keep the time and move when they scroll into view (no downloads for unseen maps)
    const gen = TBUS.gen = (TBUS.gen || 0) + 1, near = [];
    document.querySelectorAll(`#p-mjo [data-sec="${sec.dataset.sec}"] input[type=range]`).forEach((o) => {
      if (o === r || !o._tOf || "own" in o.dataset || o.closest("[hidden]")) return;
      o._pend = t;
      if (onScreen(o.closest(".card"), 150)) near.push(o);
    });
    imgReady(mapImg(r), 1500).then(() => { if (gen === TBUS.gen) tbusApplyAll(near); });
  }, true);   // capture: the ▶ buttons send events that do not bubble
  function tbusApply(o) {
    const t = o._pend; o._pend = null;
    if (!t || o.closest("[hidden]")) return;
    const i = tbusNearest(o, t);
    if (i < 0 || i === +o.value) return;
    TBUS.busy = true;
    try { o.value = i; o.dispatchEvent(new Event("input")); } finally { TBUS.busy = false; }
  }
  // by id: moving one map can redraw a card and put a new slider in place of the old one (the wind strips of the pool card)
  function tbusApplyAll(list) {
    list.map((o) => [o.id, o._pend, o]).forEach(([id, t, o0]) => {
      const o = (id && $(id)) || o0; if (!o || !t) return;
      if (o !== o0) o0._pend = null;
      o._pend = t; tbusApply(o);
    });
  }
  // a map that comes into view takes the tab's time then
  let tbusRaf = 0;
  const tbusScroll = () => {
    if (tbusRaf) return;
    tbusRaf = requestAnimationFrame(() => {
      tbusRaf = 0;
      tbusApplyAll([...document.querySelectorAll("#p-mjo input[type=range]")].filter((o) => o._pend && onScreen(o.closest(".card"), 300)));
    });
  };
  $("p-mjo").addEventListener("scroll", tbusScroll, { passive: true });
  window.addEventListener("scroll", tbusScroll, { passive: true });
  function addPlayers() {
    document.querySelectorAll(".mjo-time").forEach((row) => {
      if (row.querySelector(".pl-btns")) return;
      const r = row.querySelector("input[type=range]");
      const box = document.createElement("div"); box.className = "pl-btns"; box.dir = "ltr";
      box.innerHTML = `<button class="icon-btn" aria-label="السابق">‹</button><button class="icon-btn play" aria-label="تشغيل">▶</button><button class="icon-btn" aria-label="التالي">›</button>`;
      const [bp, bl, bn] = box.querySelectorAll("button");
      bp.onclick = () => { plStop(); if (+r.value > 0) plStep(r, -1); };
      bn.onclick = () => { plStop(); if (+r.value < +r.max) plStep(r, 1); };
      bl.onclick = () => {
        const mine = PL.timer && PL.btn === bl; plStop(); if (mine) return;
        PL.btn = bl; bl.textContent = "❚❚"; bl.setAttribute("aria-label", "إيقاف");
        if (+r.value >= +r.max) { r.value = -1; }
        // the next frame only once the shown one has arrived (at least ~0.9 s each), so playing never queues pictures
        const g = PL.gen = (PL.gen || 0) + 1;
        const tick = () => {
          const t0 = Date.now(); plStep(r, 1);
          PL.timer = -1;
          imgReady(mapImg(r), 6000).then(() => { if (PL.gen === g && PL.timer) PL.timer = setTimeout(tick, Math.max(150, 900 - (Date.now() - t0))); });
        };
        tick();
      };
      r.addEventListener("pointerdown", plStop);
      row.prepend(box);
    });
  }
  addPlayers();

  // the sections live in a menu behind the button at the top corner (Fahad, 16 Nov 2026)
  function menuShow(on) {
    $("menu").hidden = !on; $("menuBtn").classList.toggle("open", on); $("menuBtn").setAttribute("aria-expanded", on);
  }
  $("menuBtn").onclick = () => menuShow($("menu").hidden);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") { menuShow(false); zoomClose(); } });
  document.querySelectorAll(".tab").forEach((b) => b.onclick = () => {
    menuShow(false);
    document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("active", x === b));
    plStop();
    for (const p of ["home", "map", "mjo", "status"]) $("p-" + p).hidden = p !== b.dataset.tab;
    $("p-cities").hidden = true;
    if (b.dataset.tab === "home") window.homeOpen();
    if (b.dataset.tab === "mjo") mjoOpen();
    if (b.dataset.tab === "map") setTimeout(() => map.invalidateSize(), 50);
    if (b.dataset.tab === "cities") drawCities();
    if (b.dataset.tab === "status") refreshStatus();
  });

  function setLogLinks() { document.querySelectorAll("[data-log]").forEach((a) => { a.href = `${DATA}logs/${a.dataset.log}.txt`; }); }
  setLogLinks();

  (async function start() {
    map.getContainer().classList.toggle("hide-labels", map.getZoom() < 7);
    if (LIVE(S.prod)) {  // show lightning / radar straight away; the model data loads behind it
      $("prodSelect").innerHTML = `<option value="radar">الرادار</option><option value="sat">السحب من القمر الصناعي</option><option value="lightning">البرق</option>`; $("prodSelect").value = S.prod;
      liEnter();
    } else {
      setTimeout(liLoad, 2000);  // fetch quietly so switching to lightning is instant
    }
    await Promise.all([refreshRuns(true), refreshStatus()]);
    setInterval(refreshStatus, 60e3);
    setInterval(() => refreshRuns(false), 5 * 60e3);
  })();
})();
