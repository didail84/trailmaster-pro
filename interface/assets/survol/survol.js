/* ====================================================================
   Survol 3D — Trail Master Hub Pro (logiciel de bureau et page Claude)
   Le parcours rejoué sur le relief : compteurs, profil, photos, film.
   Points : [lat, lon, alt, t_s, fc, dist_m, dplus_m, dmoins_m, allure_s_km]
   Ce fichier est recopié tel quel dans page_claude/trail_hub_center.html
   (entre les repères SURVOL-DEBUT / SURVOL-FIN) : modifier les deux.
   ==================================================================== */
(function () {
  "use strict";
  const FONDS = {
    satellite: { tuiles: ["https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=ORTHOIMAGERY.ORTHOPHOTOS&STYLE=normal&TILEMATRIXSET=PM&FORMAT=image/jpeg&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}"], max: 19, attrib: "© IGN – Géoplateforme" },
    plan: { tuiles: ["https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2&STYLE=normal&TILEMATRIXSET=PM&FORMAT=image/png&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}"], max: 18, attrib: "© IGN – Géoplateforme" },
  };
  const RELIEF = { tuiles: ["https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"], max: 15, attrib: "Relief : Terrain Tiles (AWS, Mapzen)" };
  const ZONES_COUL = ["#4C8DFF", "#43A047", "#F2C230", "#E8590C", "#E5534B"];
  const ACCENT = "#E8590C", BLEU2 = "#4CC3FF";
  const INTRO = 2.5, PAUSE_PHOTO = 3.2, TOUR = 6, FIN = 4;

  /* ---------- outils ---------- */
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const vg = (v, d = 1) => v == null || !isFinite(v) ? "—" : Number(v).toLocaleString("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d });
  const ent = (v) => v == null || !isFinite(v) ? "—" : Math.round(v).toLocaleString("fr-FR");
  function hms(s) { s = Math.max(0, Math.round(s || 0)); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), r = s % 60; return h ? `${h}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}` : `${m}:${String(r).padStart(2, "0")}`; }
  const allureTxt = (a) => a ? `${Math.floor(a / 60)}'${String(Math.round(a % 60)).padStart(2, "0")}"` : "—";
  const lerp = (a, b, f) => a + (b - a) * f;
  function cap(a, b) { const r = Math.PI / 180, y = Math.sin((b[1] - a[1]) * r) * Math.cos(b[0] * r), x = Math.cos(a[0] * r) * Math.sin(b[0] * r) - Math.sin(a[0] * r) * Math.cos(b[0] * r) * Math.cos((b[1] - a[1]) * r); return (Math.atan2(y, x) / r + 360) % 360; }
  function angleVers(prec, cible, k) { let d = ((cible - prec + 540) % 360) - 180; return (prec + d * k + 360) % 360; }
  function webglOk() { try { const c = document.createElement("canvas"); return !!(c.getContext("webgl2") || c.getContext("webgl")); } catch (e) { return false; } }

  function indexA(pts, t) { let lo = 0, hi = pts.length - 1; if (t <= pts[0][3]) return [0, 0]; if (t >= pts[hi][3]) return [hi, 0]; while (hi - lo > 1) { const m = (lo + hi) >> 1; if (pts[m][3] <= t) lo = m; else hi = m; } const dt = pts[hi][3] - pts[lo][3]; return [lo, dt > 0 ? (t - pts[lo][3]) / dt : 0]; }
  function pointA(pts, t) {
    const [i, f] = indexA(pts, t), a = pts[i], b = pts[Math.min(i + 1, pts.length - 1)];
    return { i, f, lat: lerp(a[0], b[0], f), lon: lerp(a[1], b[1], f), alt: lerp(a[2], b[2], f), t, fc: a[4] || b[4], dist: lerp(a[5], b[5], f), dplus: lerp(a[6], b[6], f), dmoins: lerp(a[7], b[7], f), allure: a[8] || b[8] };
  }
  function pointADist(pts, d) { let i = 0; while (i < pts.length - 1 && pts[i + 1][5] < d) i++; return pts[Math.min(i + 1, pts.length - 1)]; }
  function zoneDe(fc, z) { if (!fc || !z || !z.length) return -1; for (let k = z.length - 1; k >= 0; k--) if (fc >= z[k]) return k; return 0; }
  function bornes(pts) { let a = 90, b = -90, c = 180, d = -180; for (const p of pts) { a = Math.min(a, p[0]); b = Math.max(b, p[0]); c = Math.min(c, p[1]); d = Math.max(d, p[1]); } return [[c, a], [d, b]]; }

  function couleurs(pts, mode, zones) {
    if (mode === "fc" && zones && zones.length && pts.some((p) => p[4])) return pts.map((p) => p[4] ? ZONES_COUL[Math.max(0, zoneDe(p[4], zones))] : "#9DB0A6");
    if (mode === "allure") {
      const v = pts.map((p) => p[8]).filter(Boolean).sort((a, b) => a - b);
      if (v.length > 10) { const lent = v[Math.floor(v.length * 0.9)], vite = v[Math.floor(v.length * 0.1)]; return pts.map((p) => { if (!p[8]) return "#9DB0A6"; const f = Math.max(0, Math.min(1, (lent - p[8]) / ((lent - vite) || 1))); return ZONES_COUL[Math.min(4, Math.floor(f * 5))]; }); }
    }
    if (mode === "pente" || mode === "allure" || mode === "fc") {
      return pts.map((p, i) => { const q = pts[Math.min(i + 3, pts.length - 1)], o = pts[Math.max(i - 3, 0)], d = q[5] - o[5]; const g = d > 5 ? (q[2] - o[2]) / d * 100 : 0; return g < -10 ? "#4C8DFF" : g < -3 ? "#4CC3FF" : g < 3 ? "#43A047" : g < 10 ? "#E8590C" : "#E5534B"; });
    }
    return pts.map(() => ACCENT);
  }
  const LEGENDES = {
    fc: [["Z1", ZONES_COUL[0]], ["Z2", ZONES_COUL[1]], ["Z3", ZONES_COUL[2]], ["Z4", ZONES_COUL[3]], ["Z5", ZONES_COUL[4]]],
    allure: [["lent", ZONES_COUL[0]], ["", ZONES_COUL[1]], ["", ZONES_COUL[2]], ["", ZONES_COUL[3]], ["rapide", ZONES_COUL[4]]],
    pente: [["descente raide", "#4C8DFF"], ["descente", "#4CC3FF"], ["plat", "#43A047"], ["montée", "#E8590C"], ["raide", "#E5534B"]],
  };

  /* ---------- styles ---------- */
  const CSS = `
  .sv{position:relative;overflow:hidden;background:#0B1410;color:#F2F5F1;font-family:"IBM Plex Sans","Segoe UI",system-ui,sans-serif;border-radius:12px;user-select:none}
  .sv .sv-carte,.sv canvas.sv-2d{position:absolute;inset:0;width:100%;height:100%}
  .sv .sv-boite{position:absolute;background:rgba(11,20,16,.74);backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);border:1px solid rgba(255,255,255,.10);border-radius:12px}
  .sv .sv-titre{left:14px;top:14px;padding:10px 14px;max-width:46%}
  .sv .sv-titre b{display:block;font-family:Sora,"Segoe UI",sans-serif;font-size:1.15em;line-height:1.2}
  .sv .sv-titre span{font-size:.82em;color:#B9C9C0}
  .sv .sv-logo{display:inline-flex;align-items:center;gap:6px;font-size:.72em;letter-spacing:.06em;text-transform:uppercase;color:#FFB48A;margin-bottom:3px}
  .sv .sv-logo i{width:14px;height:14px;border-radius:4px;background:${ACCENT};display:inline-block}
  .sv .sv-compteurs{right:14px;top:14px;padding:8px 10px;display:grid;grid-template-columns:repeat(4,auto);gap:4px 16px}
  .sv .sv-c{display:flex;flex-direction:column;min-width:64px}
  .sv .sv-c small{font-size:.66em;letter-spacing:.08em;text-transform:uppercase;color:#9DB0A6}
  .sv .sv-c b{font-family:"IBM Plex Mono",ui-monospace,monospace;font-size:1.12em;font-variant-numeric:tabular-nums;white-space:nowrap}
  .sv .sv-c b i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:5px;vertical-align:1px}
  .sv .sv-profil{left:14px;right:14px;bottom:14px;height:22%;min-height:70px;max-height:150px;padding:6px 8px}
  .sv .sv-profil canvas{width:100%;height:100%;display:block}
  .sv .sv-legende{margin-top:6px;font-size:.72em;display:flex;flex-wrap:wrap;gap:4px 8px;align-items:center}
  .sv .sv-legende:empty{display:none}
  .sv .sv-legende i{display:inline-block;width:14px;height:6px;border-radius:3px;margin-right:3px}
  .sv .sv-photo{left:50%;top:46%;transform:translate(-50%,-50%) scale(.96);opacity:0;transition:opacity .35s,transform .35s;padding:8px;max-width:62%;max-height:62%;display:flex;flex-direction:column;gap:6px;pointer-events:none}
  .sv .sv-photo.on{opacity:1;transform:translate(-50%,-50%) scale(1)}
  .sv .sv-photo img{max-width:100%;max-height:52vh;border-radius:8px;object-fit:contain;display:block}
  .sv .sv-photo span{font-size:.9em;text-align:center}
  .sv .sv-fin{left:50%;top:44%;transform:translate(-50%,-50%);padding:16px 20px;min-width:min(520px,86%);opacity:0;transition:opacity .5s;pointer-events:none}
  .sv .sv-fin.on{opacity:1}
  .sv .sv-fin h4{margin:0 0 8px;font-family:Sora,sans-serif;font-size:1.15em}
  .sv .sv-fin .g{display:grid;grid-template-columns:1fr 1fr;gap:6px 18px;font-size:.92em}
  .sv .sv-fin .g b{font-family:"IBM Plex Mono",monospace}
  .sv .sv-controles{white-space:nowrap;left:50%;transform:translateX(-50%);bottom:calc(min(max(22%,70px),150px) + 22px);padding:6px 10px;display:flex;gap:8px;align-items:center;font-size:.85em}
  .sv .sv-controles button,.sv .sv-controles select{background:rgba(255,255,255,.10);color:#fff;border:1px solid rgba(255,255,255,.18);border-radius:8px;padding:4px 10px;font:inherit;cursor:pointer}
  .sv .sv-controles input[type=range]{width:min(320px,34vw);accent-color:${ACCENT}}
  .sv .sv-note{left:50%;bottom:calc(min(max(22%,70px),150px) + 70px);transform:translateX(-50%);max-width:70%;text-align:center;padding:5px 10px;font-size:.78em;color:#FFD9C2;display:none}
  .sv .sv-attrib{right:6px;bottom:2px;font-size:10px;color:rgba(255,255,255,.65);position:absolute;text-shadow:0 0 3px #000}
  .sv.export .sv-controles,.sv.export .sv-note{display:none!important}
  .sv.vertical .sv-titre{max-width:calc(100% - 28px);right:14px}
  .sv.vertical .sv-compteurs{left:14px;right:14px;top:auto;bottom:calc(min(max(18%,70px),260px) + 26px);grid-template-columns:repeat(4,1fr)}
  .sv.vertical .sv-profil{height:18%;max-height:260px}
  .sv.vertical .sv-photo{max-width:86%}
  .sv.placement .sv-carte,.sv.placement canvas.sv-2d{cursor:crosshair}`;
  function injecterCss() { if (document.getElementById("sv-css")) return; const s = document.createElement("style"); s.id = "sv-css"; s.textContent = CSS; document.head.appendChild(s); }

  /* ====================================================================
     Instance
     ==================================================================== */
  function creer(conteneur, donnees, options = {}) {
    injecterCss();
    const pts = donnees.pts, second = donnees.second ? donnees.second.pts : null;
    const opt = Object.assign({ fond: "satellite", relief: true, couleur: "fc", camera: "poursuite", vitesse: 60, leger: false, logo: true, titre: "", dureeCible: null, exageration: 1.4, force2d: false }, options);
    const T = pts[pts.length - 1][3], T2 = second ? second[second.length - 1][3] : 0, Tmax = Math.max(T, T2);
    const photos = (donnees.photos || []).filter((p) => p.idx != null).map((p) => ({ ...p, t: pts[Math.min(p.idx, pts.length - 1)][3] })).sort((a, b) => a.t - b.t);
    const el = document.createElement("div");
    el.className = "sv";
    el.style.width = "100%"; el.style.height = "100%";
    conteneur.innerHTML = ""; conteneur.appendChild(el);
    el.innerHTML = `<div class="sv-carte"></div>
      <div class="sv-boite sv-titre"></div>
      <div class="sv-boite sv-compteurs"></div>
      <div class="sv-boite sv-profil"><canvas></canvas></div>
      <div class="sv-boite sv-photo"><img alt=""><span></span></div>
      <div class="sv-boite sv-fin"></div>
      <div class="sv-boite sv-controles"><button type="button" data-a="lecture" aria-label="Lecture">▶</button><input type="range" min="0" max="1000" value="0" aria-label="Avancer dans le film"><span class="sv-temps">0:00</span><select aria-label="Vitesse">${[10, 30, 60, 120, 200].map((v) => `<option value="${v}">×${v}</option>`).join("")}<option value="film">durée film</option></select></div>
      <div class="sv-boite sv-note"></div><div class="sv-attrib"></div>`;
    const $ = (s) => el.querySelector(s);
    const etat = { tf: 0, lecture: false, dernier: 0, map: null, mode2d: false, cap: null, pret: 0, placement: null, erreursTuiles: 0, detruit: false };

    /* ---------- chronologie du film ---------- */
    let chrono;
    function calculerChrono() {
      const pauses = photos.length * PAUSE_PHOTO;
      let v = opt.vitesse;
      if (opt.dureeCible) { const reste = Math.max(4, opt.dureeCible - INTRO - TOUR - FIN - pauses); v = Tmax / reste; }
      const course = Tmax / v, evts = [];
      let decal = INTRO;
      for (const p of photos) { evts.push({ debut: INTRO + p.t / v + (decal - INTRO), photo: p }); decal += PAUSE_PHOTO; }
      chrono = { v, course, evts, total: INTRO + course + pauses + TOUR + FIN };
    }
    function phaseA(tf) {
      if (tf < INTRO) return { phase: "intro", k: tf / INTRO, tc: 0 };
      let x = tf - INTRO, pausesAvant = 0;
      for (const e of chrono.evts) {
        if (tf >= e.debut && tf < e.debut + PAUSE_PHOTO) return { phase: "photo", photo: e.photo, k: (tf - e.debut) / PAUSE_PHOTO, tc: e.photo.t };
        if (tf >= e.debut + PAUSE_PHOTO) pausesAvant += PAUSE_PHOTO;
      }
      const tc = (x - pausesAvant) * chrono.v;
      if (tc < Tmax) return { phase: "course", tc };
      const apres = tf - (INTRO + chrono.course + photos.length * PAUSE_PHOTO);
      if (apres < TOUR) return { phase: "tour", k: apres / TOUR, tc: Tmax };
      return { phase: "fin", k: Math.min(1, (apres - TOUR) / FIN), tc: Tmax };
    }

    /* ---------- textes fixes ---------- */
    function rendreTitre() {
      $(".sv-titre").innerHTML = `${opt.logo ? `<div class="sv-logo"><i></i>Trail Hub · Survol 3D</div>` : ""}<b>${esc(opt.titre || donnees.titre)}</b><span>${esc([donnees.date, donnees.type].filter(Boolean).join(" · "))}${donnees.temps_estime ? " · temps estimé" : ""}${second ? ` · face à ${esc(donnees.second.date || donnees.second.titre)}` : ""}</span><div class="sv-legende"></div>`;
      const lg = LEGENDES[opt.couleur];
      $(".sv-legende").innerHTML = second ? `<span><i style="background:${ACCENT}"></i>${esc(donnees.date || "passage 1")}</span><span><i style="background:${BLEU2}"></i>${esc(donnees.second.date || "passage 2")}</span>` : lg ? lg.map(([n, c]) => `<span><i style="background:${c}"></i>${esc(n)}</span>`).join("") : "";
      $(".sv-attrib").textContent = etat.mode2d ? "Vue 2D" : `${FONDS[opt.fond].attrib}${opt.relief && !opt.leger ? " · " + RELIEF.attrib : ""}`;
    }
    function rendreFin() {
      const s = donnees.stats || {};
      const l = [["Distance", `${vg(s.distance_km, 1)} km`], ["Temps", hms(s.duree_s)], ["D+ / D−", `+${ent(s.dplus_m)} / −${ent(s.dmoins_m)} m`],
        ["Point haut", s.point_haut ? `${ent(s.point_haut.alt)} m (km ${vg(s.point_haut.km, 1)})` : "—"], ["Point bas", s.point_bas ? `${ent(s.point_bas.alt)} m` : "—"],
        ["Plus longue montée", s.plus_longue_montee ? `+${ent(s.plus_longue_montee.gain_m)} m sur ${vg(s.plus_longue_montee.longueur_km, 1)} km` : "—"],
        ["FC max", s.fc_max ? `${s.fc_max.bpm} bpm (km ${vg(s.fc_max.km, 1)})` : "—"], ["Km le plus rapide", s.km_le_plus_rapide ? `${hms(s.km_le_plus_rapide.secondes)} (km ${s.km_le_plus_rapide.km})` : "—"]];
      if (second) { const s2 = donnees.second.stats || {}; l.push(["Passage 2", hms(s2.duree_s)], ["Écart", `${(s.duree_s || 0) <= (s2.duree_s || 0) ? "passage 1" : "passage 2"} de ${hms(Math.abs((s.duree_s || 0) - (s2.duree_s || 0)))}`]); }
      $(".sv-fin").innerHTML = `<h4>${esc(opt.titre || donnees.titre)}</h4><div class="g">${l.map(([a, b]) => `<span>${esc(a)}</span><b>${esc(b)}</b>`).join("")}</div>`;
    }

    /* ---------- compteurs et profil ---------- */
    function rendreCompteurs(p, p2) {
      const z = zoneDe(p.fc, donnees.zones);
      const c = [["Temps", hms(p.t)], ["Distance", `${vg(p.dist / 1000, 2)} km`], ["Altitude", `${ent(p.alt)} m`], ["Allure", allureTxt(p.allure)],
        ["D+", `+${ent(p.dplus)} m`], ["D−", `−${ent(p.dmoins)} m`], ["FC", p.fc ? `${z >= 0 ? `<i style="background:${ZONES_COUL[z]}"></i>` : ""}${p.fc}` : "—"]];
      if (p2) { const ec = p2.dist - p.dist; c.push(["Passage 2", `${ec >= 0 ? "+" : "−"}${ent(Math.abs(ec))} m`]); }
      else c.push(["Zone", z >= 0 ? `Z${z + 1}` : "—"]);
      $(".sv-compteurs").innerHTML = c.map(([a, b]) => `<div class="sv-c"><small>${a}</small><b>${b}</b></div>`).join("");
    }
    const cv = $(".sv-profil canvas");
    function rendreProfil(p) {
      const r = cv.getBoundingClientRect(), dpr = window.devicePixelRatio || 1, w = Math.max(50, r.width), h = Math.max(30, r.height);
      if (cv.width !== Math.round(w * dpr)) { cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); }
      const g = cv.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, w, h);
      const D = pts[pts.length - 1][5] || 1; let mn = Infinity, mx = -Infinity; for (const q of pts) { mn = Math.min(mn, q[2]); mx = Math.max(mx, q[2]); }
      const X = (d) => d / D * w, Y = (a) => h - 4 - (a - mn) / ((mx - mn) || 1) * (h - 14);
      const tracer = (jusqua, fill, stroke) => { g.beginPath(); g.moveTo(0, h); for (const q of pts) { if (q[5] > jusqua) break; g.lineTo(X(q[5]), Y(q[2])); } g.lineTo(X(Math.min(jusqua, D)), Y(p && jusqua < D ? p.alt : pts[pts.length - 1][2])); g.lineTo(X(Math.min(jusqua, D)), h); g.closePath(); g.fillStyle = fill; g.fill(); if (stroke) { g.strokeStyle = stroke; g.lineWidth = 1.5; g.stroke(); } };
      tracer(D, "rgba(255,255,255,.14)", "rgba(255,255,255,.35)");
      if (p) tracer(p.dist, "rgba(232,89,12,.55)", ACCENT);
      g.fillStyle = "#fff"; for (const ph of photos) { const q = pts[ph.idx]; g.beginPath(); g.arc(X(q[5]), Y(q[2]) - 6, 3, 0, 7); g.fill(); }
      if (p) { g.strokeStyle = "#fff"; g.lineWidth = 1.5; g.beginPath(); g.moveTo(X(p.dist), 0); g.lineTo(X(p.dist), h); g.stroke(); }
      g.fillStyle = "#B9C9C0"; g.font = "11px system-ui"; g.fillText(`${ent(mx)} m`, 4, 11); g.fillText(`${ent(mn)} m`, 4, h - 6); g.textAlign = "right"; g.fillText(`${vg(D / 1000, 1)} km`, w - 4, h - 6); g.textAlign = "left";
    }

    /* ---------- carte MapLibre (3D) ---------- */
    const cols = couleurs(pts, opt.couleur, donnees.zones);
    function featuresCouleur() {
      const f = []; const pas = Math.max(1, Math.floor(pts.length / 600));
      for (let i = 0; i < pts.length - 1; i += pas) { const j = Math.min(i + pas, pts.length - 1); f.push({ type: "Feature", properties: { c: cols[i] }, geometry: { type: "LineString", coordinates: pts.slice(i, j + 1).map((q) => [q[1], q[0]]) } }); }
      return { type: "FeatureCollection", features: f };
    }
    const lc = (list) => ({ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: list.map((q) => [q[1], q[0]]) } });
    const pt = (lat, lon) => ({ type: "Feature", properties: {}, geometry: { type: "Point", coordinates: [lon, lat] } });
    function styleCarte() {
      const fond = FONDS[opt.fond] || FONDS.satellite;
      const s = { version: 8, sources: { fond: { type: "raster", tiles: fond.tuiles, tileSize: 256, maxzoom: fond.max } }, layers: [{ id: "bg", type: "background", paint: { "background-color": "#0B1410" } }, { id: "fond", type: "raster", source: "fond", paint: opt.fond === "satellite" ? { "raster-saturation": -0.1, "raster-contrast": 0.05 } : {} }] };
      if (opt.relief && !opt.leger) s.sources.relief = { type: "raster-dem", tiles: RELIEF.tuiles, tileSize: 256, maxzoom: RELIEF.max, encoding: "terrarium" };
      return s;
    }
    let cameraVue = null;
    function construireCarte() {
      const map = new maplibregl.Map({ container: $(".sv-carte"), style: styleCarte(), bounds: bornes(pts), fitBoundsOptions: { padding: 60 }, pitch: 0, attributionControl: false, preserveDrawingBuffer: true, interactive: true, fadeDuration: 0, maxPitch: 75 });
      etat.map = map;
      map.on("error", (e) => { etat.erreursTuiles++; if (etat.erreursTuiles === 4) note("Relief ou fond de carte indisponible (pas d'Internet ?) : le parcours reste affiché."); });
      map.on("load", () => {
        if (map.getSource("relief")) { map.setTerrain({ source: "relief", exaggeration: opt.exageration }); try { map.setSky?.({ "sky-color": "#9cc3e6", "horizon-color": "#e9dccb", "fog-color": "#c9d6df", "sky-horizon-blend": 0.6, "horizon-fog-blend": 0.6, "fog-ground-blend": 0.5 }); } catch (e) {} }
        map.addSource("trace", { type: "geojson", data: featuresCouleur() });
        map.addSource("fait", { type: "geojson", data: lc(pts.slice(0, 1)) });
        map.addSource("point", { type: "geojson", data: pt(pts[0][0], pts[0][1]) });
        map.addSource("photos", { type: "geojson", data: { type: "FeatureCollection", features: photos.map((p) => pt(pts[p.idx][0], pts[p.idx][1])) } });
        map.addLayer({ id: "trace-halo", type: "line", source: "trace", layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-color": "#000", "line-opacity": 0.35, "line-width": 8 } });
        map.addLayer({ id: "trace", type: "line", source: "trace", layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-color": ["get", "c"], "line-width": 4.5, "line-opacity": 0.55 } });
        map.addLayer({ id: "fait", type: "line", source: "fait", layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-color": "#FFFFFF", "line-width": 2.2, "line-opacity": 0.9 } });
        if (second) {
          map.addSource("trace2", { type: "geojson", data: lc(second) });
          map.addSource("point2", { type: "geojson", data: pt(second[0][0], second[0][1]) });
          map.addLayer({ id: "trace2", type: "line", source: "trace2", paint: { "line-color": BLEU2, "line-width": 3, "line-opacity": 0.6, "line-dasharray": [2, 1.5] } });
          map.addLayer({ id: "point2", type: "circle", source: "point2", paint: { "circle-radius": 8, "circle-color": BLEU2, "circle-stroke-color": "#fff", "circle-stroke-width": 2.5, "circle-pitch-alignment": "map" } });
        }
        map.addLayer({ id: "photos", type: "circle", source: "photos", paint: { "circle-radius": 6, "circle-color": "#fff", "circle-stroke-color": ACCENT, "circle-stroke-width": 3 } });
        map.addLayer({ id: "point", type: "circle", source: "point", paint: { "circle-radius": 9, "circle-color": ACCENT, "circle-stroke-color": "#fff", "circle-stroke-width": 3, "circle-pitch-alignment": "map" } });
        cameraVue = map.cameraForBounds(bornes(pts), { padding: 70 }) || { center: map.getCenter(), zoom: map.getZoom() };
        etat.charge = true;
        rendre();
      });
      map.on("click", (e) => { if (etat.placement != null && opt.surPlacement) { opt.surPlacement(etat.placement, e.lngLat.lat, e.lngLat.lng); etat.placement = null; el.classList.remove("placement"); } });
      map.on("dragstart", () => { etat.manuel = true; });
    }
    function cameraCarte(ph, p) {
      const map = etat.map; if (!map || !etat.charge || !cameraVue) return;
      const centreVue = cameraVue.center, zVue = cameraVue.zoom;
      const zPours = opt.leger ? 14.2 : 14.6, pitchP = opt.leger ? 50 : 62;
      const avant = pointADist(pts, p.dist + 260), cible = cap([p.lat, p.lon], [avant[0], avant[1]]);
      etat.cap = etat.cap == null ? cible : angleVers(etat.cap, cible, 0.06);
      if (ph.phase === "intro") {
        const k = ph.k * ph.k * (3 - 2 * ph.k);
        if (opt.camera === "dessus") { map.jumpTo({ center: centreVue, zoom: zVue, pitch: 0, bearing: 0 }); return; }
        map.jumpTo({ center: [lerp(centreVue.lng ?? centreVue[0], p.lon, k), lerp(centreVue.lat ?? centreVue[1], p.lat, k)], zoom: lerp(zVue, zPours, k), pitch: lerp(20, pitchP, k), bearing: lerp(0, etat.cap, k) }); return;
      }
      if (ph.phase === "tour" || ph.phase === "fin") {
        const k = ph.phase === "tour" ? ph.k : 1, ang = (etat.capFin ?? (etat.capFin = etat.cap || 0)) + 360 * (k * k * (3 - 2 * k));
        map.jumpTo({ center: centreVue, zoom: zVue - (opt.camera === "dessus" ? 0 : 0.2), pitch: opt.camera === "dessus" ? 0 : 55, bearing: opt.camera === "dessus" ? 0 : ang % 360 }); return;
      }
      etat.capFin = null;
      if (opt.camera === "dessus") { map.jumpTo({ center: centreVue, zoom: zVue, pitch: 0, bearing: 0 }); return; }
      const z = ph.phase === "photo" ? zPours + 0.4 : zPours;
      map.jumpTo({ center: [p.lon, p.lat], zoom: z, pitch: pitchP, bearing: etat.cap });
    }
    function majCarte(p, p2) {
      const map = etat.map; if (!map || !etat.charge) return;
      const fait = pts.slice(0, p.i + 1); fait.push([p.lat, p.lon]);
      map.getSource("fait").setData(lc(fait.length > 1 ? fait : [pts[0], pts[0]]));
      map.getSource("point").setData(pt(p.lat, p.lon));
      if (p2 && map.getSource("point2")) map.getSource("point2").setData(pt(p2.lat, p2.lon));
    }

    /* ---------- rendu 2D (sans WebGL, ou mode léger sans carte) ---------- */
    let c2 = null, proj = null;
    function construire2d() {
      etat.mode2d = true;
      c2 = document.createElement("canvas"); c2.className = "sv-2d"; $(".sv-carte").replaceWith(c2);
      c2.addEventListener("click", (e) => { if (etat.placement != null && opt.surPlacement && proj) { const r = c2.getBoundingClientRect(); const [lat, lon] = proj.inv(e.clientX - r.left, e.clientY - r.top); opt.surPlacement(etat.placement, lat, lon); etat.placement = null; el.classList.remove("placement"); } });
      note("Vue 2D : la 3D demande WebGL (carte graphique) et Internet pour le relief.");
    }
    function rendre2d(p, p2) {
      const r = c2.getBoundingClientRect(), dpr = window.devicePixelRatio || 1, w = Math.max(100, r.width), h = Math.max(100, r.height);
      if (c2.width !== Math.round(w * dpr) || c2.height !== Math.round(h * dpr)) { c2.width = Math.round(w * dpr); c2.height = Math.round(h * dpr); proj = null; }
      const g = c2.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0);
      if (!proj) {
        const [[lo0, la0], [lo1, la1]] = bornes(pts.concat(second || [])), kx = Math.cos((la0 + la1) / 2 * Math.PI / 180);
        const haut = el.classList.contains("vertical") ? 0.36 : 0.18, bas = el.classList.contains("vertical") ? 0.30 : 0.30;
        const zw = w * 0.86, zh = h * (1 - haut - bas), s = Math.min(zw / (((lo1 - lo0) * kx) || 1e-6), zh / ((la1 - la0) || 1e-6));
        const ox = (w - (lo1 - lo0) * kx * s) / 2, oy = h * haut + (zh - (la1 - la0) * s) / 2;
        proj = { f: (lat, lon) => [ox + (lon - lo0) * kx * s, oy + (la1 - lat) * s], inv: (x, y) => [la1 - (y - oy) / s, lo0 + (x - ox) / (kx * s)] };
      }
      const gr = g.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, "#13261E"); gr.addColorStop(1, "#0B1410"); g.fillStyle = gr; g.fillRect(0, 0, w, h);
      g.strokeStyle = "rgba(255,255,255,.04)"; g.lineWidth = 1; for (let x = 0; x < w; x += 40) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, h); g.stroke(); } for (let y = 0; y < h; y += 40) { g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); }
      g.lineCap = "round"; g.lineJoin = "round";
      const ligne = (list, c, lw, a = 1) => { g.globalAlpha = a; g.strokeStyle = c; g.lineWidth = lw; g.beginPath(); list.forEach((q, i) => { const [x, y] = proj.f(q[0], q[1]); i ? g.lineTo(x, y) : g.moveTo(x, y); }); g.stroke(); g.globalAlpha = 1; };
      ligne(pts, "#000", 8, 0.35);
      for (let i = 0; i < pts.length - 1; i++) { const [x0, y0] = proj.f(pts[i][0], pts[i][1]), [x1, y1] = proj.f(pts[i + 1][0], pts[i + 1][1]); g.strokeStyle = cols[i]; g.lineWidth = 4.5; g.globalAlpha = 0.6; g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke(); }
      g.globalAlpha = 1;
      if (second) ligne(second, BLEU2, 3, 0.6);
      ligne(pts.slice(0, p.i + 1).concat([[p.lat, p.lon]]), "#fff", 2.4, 0.95);
      for (const ph of photos) { const [x, y] = proj.f(pts[ph.idx][0], pts[ph.idx][1]); g.fillStyle = "#fff"; g.strokeStyle = ACCENT; g.lineWidth = 3; g.beginPath(); g.arc(x, y, 6, 0, 7); g.fill(); g.stroke(); }
      const rond = (lat, lon, c) => { const [x, y] = proj.f(lat, lon); g.fillStyle = c; g.strokeStyle = "#fff"; g.lineWidth = 3; g.beginPath(); g.arc(x, y, 9, 0, 7); g.fill(); g.stroke(); };
      if (p2) rond(p2.lat, p2.lon, BLEU2);
      rond(p.lat, p.lon, ACCENT);
    }

    /* ---------- rendu d'une image ---------- */
    let photoAffichee = null;
    function rendre() {
      if (etat.detruit) return;
      const ph = phaseA(etat.tf), p = pointA(pts, Math.min(ph.tc, T)), p2 = second ? pointA(second, Math.min(ph.tc, T2)) : null;
      rendreCompteurs(p, p2); rendreProfil(p);
      if (etat.mode2d) rendre2d(p, p2); else { majCarte(p, p2); if (!etat.manuel || etat.export) cameraCarte(ph, p); }
      const bp = $(".sv-photo");
      if (ph.phase === "photo" && ph.k > 0.04 && ph.k < 0.94) { if (photoAffichee !== ph.photo) { photoAffichee = ph.photo; bp.querySelector("img").src = ph.photo.url; bp.querySelector("span").textContent = ph.photo.legende || ""; } bp.classList.add("on"); }
      else bp.classList.remove("on");
      $(".sv-fin").classList.toggle("on", ph.phase === "fin");
      const ctl = $(".sv-controles input"); if (ctl && !etat.glisse) ctl.value = Math.round(etat.tf / chrono.total * 1000);
      $(".sv-temps").textContent = `${hms(etat.tf)} / ${hms(chrono.total)}`;
      $("[data-a=lecture]").textContent = etat.lecture ? "❚❚" : "▶";
    }
    function boucle(ts) {
      if (etat.detruit) return;
      if (etat.lecture) {
        const dt = etat.dernier ? Math.min(0.1, (ts - etat.dernier) / 1000) : 0; etat.dernier = ts;
        etat.tf += dt; if (etat.tf >= chrono.total) { etat.tf = chrono.total; etat.lecture = false; }
        rendre();
      } else etat.dernier = 0;
      requestAnimationFrame(boucle);
    }
    function note(t) { const n = $(".sv-note"); n.textContent = t; n.style.display = t ? "block" : "none"; clearTimeout(etat.minuteNote); if (t) etat.minuteNote = setTimeout(() => { n.style.display = "none"; }, 7000); }

    /* ---------- commandes ---------- */
    $("[data-a=lecture]").onclick = () => { if (etat.tf >= chrono.total) etat.tf = 0; etat.lecture = !etat.lecture; etat.manuel = false; rendre(); };
    const curseur = $(".sv-controles input");
    curseur.oninput = () => { etat.glisse = true; etat.tf = curseur.value / 1000 * chrono.total; etat.manuel = false; rendre(); };
    curseur.onchange = () => { etat.glisse = false; };
    const selV = $(".sv-controles select");
    selV.value = opt.dureeCible ? "film" : String(opt.vitesse);
    if (selV.value === "") selV.value = "60";
    selV.onchange = () => { const k = etat.tf / chrono.total; if (selV.value === "film") { opt.dureeCible = opt.dureeCible || 60; } else { opt.dureeCible = null; opt.vitesse = +selV.value; } calculerChrono(); etat.tf = k * chrono.total; rendre(); };

    /* ---------- démarrage ---------- */
    el.classList.toggle("vertical", conteneur.clientHeight > conteneur.clientWidth);
    calculerChrono(); rendreTitre(); rendreFin();
    const peut3d = !opt.force2d && typeof window.maplibregl !== "undefined" && webglOk();
    if (peut3d) {
      try { construireCarte(); } catch (e) { construire2d(); }
      /* la carte ne démarre pas (navigateur qui refuse ses tâches de fond, par exemple) : vue 2D */
      setTimeout(() => { if (!etat.detruit && !etat.mode2d && !etat.charge) { try { etat.map.remove(); } catch (e) {} etat.map = null; construire2d(); rendreTitre(); rendre(); } }, 10000);
    } else construire2d();
    rendreTitre(); rendre(); requestAnimationFrame(boucle);
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(() => { el.classList.toggle("vertical", el.clientHeight > el.clientWidth); proj = null; etat.map?.resize(); rendre(); }) : null;
    ro?.observe(el);

    return {
      lecture() { etat.lecture = true; etat.manuel = false; },
      pause() { etat.lecture = false; rendre(); },
      duree: () => chrono.total,
      vitesse: () => chrono.v,
      mode: () => etat.mode2d ? "2d" : "3d",
      allerA(tf) { etat.tf = Math.max(0, Math.min(chrono.total, tf)); rendre(); },
      placer(id) { etat.placement = id; el.classList.add("placement"); note("Clique sur la carte à l'endroit où la photo a été prise."); setTimeout(() => note(""), 4000); },
      modeExport(on, dureeCible) { etat.export = on; el.classList.toggle("export", !!on); el.style.fontSize = on ? `${Math.round(el.clientHeight > el.clientWidth ? el.clientWidth / 34 : el.clientWidth / 88)}px` : ""; etat.lecture = false; if (dureeCible) { opt.dureeCible = dureeCible; calculerChrono(); } if (etat.map) { const i = etat.map; ["dragPan", "scrollZoom", "dragRotate", "touchZoomRotate", "doubleClickZoom", "keyboard"].forEach((h) => on ? i[h]?.disable() : i[h]?.enable()); } rendre(); },
      /* image prête pour la capture : carte immobile (tuiles chargées) et photo décodée */
      preparerImage(tf) {
        this.allerA(tf);
        const ph = phaseA(etat.tf);
        const attPhoto = ph.phase === "photo" ? ($(".sv-photo img").decode?.().catch(() => {}) || Promise.resolve()) : Promise.resolve();
        const attCarte = etat.mode2d || !etat.map || etat.erreursTuiles > 30 ? Promise.resolve() : new Promise((ok) => { let fini = false; const f = () => { if (!fini) { fini = true; ok(); } }; etat.map.once("idle", f); etat.map.triggerRepaint(); setTimeout(f, 1500); });
        return Promise.all([attPhoto, attCarte]).then(() => new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok))));
      },
      pret: () => !etat.map || !!etat.charge,
      detruire() { etat.detruit = true; ro?.disconnect(); try { etat.map?.remove(); } catch (e) {} conteneur.innerHTML = ""; },
    };
  }
  window.Survol = { creer, pointA, couleurs, version: "1.0" };
})();
