"""
Survol 3D — préparation des données rejouées par la vue (interface/assets/survol).

Une trace devient une liste de points « survol » :
    [lat, lon, alt, t_s, fc, dist_m, dplus_m, dmoins_m, allure_s_km]
où dist, D+ et D− sont cumulés depuis le départ (altitude lissée et seuil de
3 m pour ne pas compter le bruit du GPS) et l'allure est glissante sur 200 m.

Les photos viennent de la table photos_sorties (déjà utilisée par la fiche
de sortie, l'album et le fil d'activité) : position posée à la main dans le
survol, sinon position GPS de la photo, sinon position du tracé à l'heure de
la photo. Chaque photo placée est rattachée au point le plus proche du tracé.
"""

import base64
import json
import math
from datetime import datetime

from noyau.donnees import base

MAX_POINTS = 2500
SEUIL_DENIVELE_M = 3.0
FENETRE_ALLURE_M = 200.0
ALLURE_PLAT_DEFAUT = 6 * 60          # s par km-effort, quand une trace n'a pas de temps
DISTANCE_PHOTO_MAX_M = 400           # au-delà, la photo n'est pas « sur le parcours »


def _hav(a, b):
    r = math.pi / 180
    dl, dn = (b[0] - a[0]) * r, (b[1] - a[1]) * r
    x = math.sin(dl / 2) ** 2 + math.cos(a[0] * r) * math.cos(b[0] * r) * math.sin(dn / 2) ** 2
    return 2 * 6371000 * math.asin(min(1.0, math.sqrt(x)))


def _num(v):
    try:
        v = float(v)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def nettoyer(points):
    """Garde les points valides [lat, lon, alt|None, t|None, fc|None]."""
    res = []
    for p in points or []:
        if not isinstance(p, (list, tuple)) or len(p) < 2:
            continue
        lat, lon = _num(p[0]), _num(p[1])
        if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
            continue
        res.append([lat, lon, _num(p[2]) if len(p) > 2 else None, _num(p[3]) if len(p) > 3 else None,
                    _num(p[4]) if len(p) > 4 else None])
    return res


def _lisser(vals, k=2):
    n, out = len(vals), []
    for i in range(n):
        f = [v for v in vals[max(0, i - k): i + k + 1] if v is not None]
        out.append(sum(f) / len(f) if f else None)
    return out


def _completer_altitudes(alts):
    """Remplace les trous par la dernière altitude connue (0 si aucune)."""
    prec = next((a for a in alts if a is not None), 0.0)
    out = []
    for a in alts:
        prec = a if a is not None else prec
        out.append(prec)
    return out


def preparer(points, allure_plat_s_km=ALLURE_PLAT_DEFAUT, max_points=MAX_POINTS):
    """Points « survol » (voir l'en-tête), temps estimé si la trace n'en a pas.
    Retourne (points, temps_estime)."""
    pts = nettoyer(points)
    if len(pts) < 2:
        raise ValueError("Cette sortie n'a pas de tracé GPS exploitable.")
    alts = _completer_altitudes(_lisser([p[2] for p in pts]))
    dist = [0.0]
    for i in range(1, len(pts)):
        dist.append(dist[-1] + _hav(pts[i - 1], pts[i]))
    # temps : celui de la trace s'il est croissant, sinon estimé au km-effort
    temps = [p[3] for p in pts]
    valides = [t for t in temps if t is not None]
    estime = len(valides) < len(pts) * 0.8 or (valides and valides[-1] - valides[0] <= 0)
    if estime:
        t, temps = 0.0, [0.0]
        for i in range(1, len(pts)):
            d = dist[i] - dist[i - 1]
            montee = max(0.0, alts[i] - alts[i - 1])
            t += (d / 1000 + montee / 100) * allure_plat_s_km
            temps.append(t)
    else:
        t0 = valides[0]
        prec = 0.0
        out = []
        for t in temps:
            prec = max(prec, t - t0) if t is not None else prec
            out.append(prec)
        temps = out
    # D+ / D− avec seuil (hystérésis)
    dplus, dmoins, ref, cp, cm = [], [], alts[0], 0.0, 0.0
    for a in alts:
        if a - ref >= SEUIL_DENIVELE_M:
            cp += a - ref
            ref = a
        elif ref - a >= SEUIL_DENIVELE_M:
            cm += ref - a
            ref = a
        dplus.append(cp)
        dmoins.append(cm)
    # allure glissante sur 200 m
    allures, j = [], 0
    for i in range(len(pts)):
        while dist[i] - dist[j] > FENETRE_ALLURE_M and j < i:
            j += 1
        d, dt = dist[i] - dist[j], temps[i] - temps[j]
        allures.append(round(dt / d * 1000) if d > 30 and dt > 0 else None)
    complets = [[round(p[0], 6), round(p[1], 6), round(alts[i], 1), round(temps[i], 1),
                 int(p[4]) if p[4] else None, round(dist[i], 1), round(dplus[i], 1), round(dmoins[i], 1),
                 allures[i]] for i, p in enumerate(pts)]
    return reduire(complets, max_points), estime


def reduire(pts, max_points=MAX_POINTS):
    """Garde au plus max_points points, régulièrement espacés (premier et dernier gardés)."""
    if len(pts) <= max_points:
        return pts
    pas = (len(pts) - 1) / (max_points - 1)
    return [pts[round(i * pas)] for i in range(max_points)]


def statistiques(pts):
    """Récapitulatif de fin de film."""
    if not pts:
        return {}
    haut = max(pts, key=lambda p: p[2])
    bas = min(pts, key=lambda p: p[2])
    fcs = [p for p in pts if p[4]]
    fcmax = max(fcs, key=lambda p: p[4]) if fcs else None
    # montée la plus longue : du creux au sommet, tolérance de 10 m de redescente
    meilleure, debut, ref_bas = None, 0, pts[0][2]
    sommet_i = 0
    for i, p in enumerate(pts):
        if p[2] < ref_bas:
            ref_bas, debut, sommet_i = p[2], i, i
        if p[2] >= pts[sommet_i][2]:
            sommet_i = i
        if pts[sommet_i][2] - p[2] > 10 or i == len(pts) - 1:
            gain = pts[sommet_i][2] - pts[debut][2]
            if gain > 0 and (meilleure is None or gain > meilleure["gain_m"]):
                meilleure = {"gain_m": round(gain), "debut_km": round(pts[debut][5] / 1000, 1),
                             "fin_km": round(pts[sommet_i][5] / 1000, 1),
                             "longueur_km": round((pts[sommet_i][5] - pts[debut][5]) / 1000, 1)}
            ref_bas, debut, sommet_i = p[2], i, i
    # kilomètre le plus rapide
    rapide, km, i0 = None, 1, 0
    for i, p in enumerate(pts):
        if p[5] >= km * 1000:
            dt = p[3] - pts[i0][3]
            if dt > 0 and (rapide is None or dt < rapide["secondes"]):
                rapide = {"km": km, "secondes": round(dt)}
            km, i0 = km + 1, i
    der = pts[-1]
    return {
        "distance_km": round(der[5] / 1000, 2), "duree_s": round(der[3]), "dplus_m": round(der[6]),
        "dmoins_m": round(der[7]),
        "point_haut": {"alt": round(haut[2]), "km": round(haut[5] / 1000, 1)},
        "point_bas": {"alt": round(bas[2]), "km": round(bas[5] / 1000, 1)},
        "fc_max": {"bpm": fcmax[4], "km": round(fcmax[5] / 1000, 1)} if fcmax else None,
        "fc_moy": round(sum(p[4] for p in fcs) / len(fcs)) if fcs else None,
        "plus_longue_montee": meilleure,
        "km_le_plus_rapide": rapide,
    }


def bornes_zones(fc_max):
    """Bornes basses des 5 zones (bpm), d'après la FC max (mêmes zones que l'analyse technique)."""
    try:
        from noyau.ia.analyse_technique import zones_fc
        return [z[1] for z in zones_fc(fc_max)] if fc_max else []
    except Exception:
        return []


# ------------------------------------------------------------------
# Photos
# ------------------------------------------------------------------

def index_le_plus_proche(pts, lat, lon):
    """(index, distance en m) du point du tracé le plus proche."""
    meilleur, dmin = 0, float("inf")
    for i, p in enumerate(pts):
        d = _hav((lat, lon), p)
        if d < dmin:
            meilleur, dmin = i, d
    return meilleur, dmin


def index_a_l_heure(pts, t):
    """Index du point le plus proche du temps t (s depuis le départ)."""
    return min(range(len(pts)), key=lambda i: abs(pts[i][3] - t))


def _photos_brutes(activite_id):
    cols = base.lire_tous("PRAGMA table_info(photos_sorties)")
    noms = {c[1] for c in cols}
    extra = ", survol_lat, survol_lon, survol_masquee" if "survol_lat" in noms else ", NULL, NULL, 0"
    return [dict(zip(("id", "fichier", "legende", "date_prise", "latitude", "longitude",
                      "survol_lat", "survol_lon", "masquee"), l))
            for l in base.lire_tous(
                "SELECT id, fichier, legende, date_prise, latitude, longitude" + extra +
                " FROM photos_sorties WHERE activite_id=? ORDER BY date_prise, id", (activite_id,))]


def placer_photos(pts, photos, debut_activite=None, temps_estime=False):
    """Sépare les photos placées sur le parcours de celles à placer à la main.
    Chaque photo placée reçoit idx (point du tracé) et origine ('main', 'gps' ou 'heure')."""
    placees, a_placer = [], []
    try:
        debut = datetime.fromisoformat(str(debut_activite)[:19]) if debut_activite else None
    except ValueError:
        debut = None
    for ph in photos:
        if ph.get("masquee"):
            continue
        idx, origine = None, None
        if ph.get("survol_lat") is not None and ph.get("survol_lon") is not None:
            idx, _ = index_le_plus_proche(pts, ph["survol_lat"], ph["survol_lon"])
            origine = "main"
        elif ph.get("latitude") is not None and ph.get("longitude") is not None:
            i, d = index_le_plus_proche(pts, ph["latitude"], ph["longitude"])
            if d <= DISTANCE_PHOTO_MAX_M:
                idx, origine = i, "gps"
        if idx is None and debut and ph.get("date_prise") and not temps_estime:
            try:
                t = (datetime.fromisoformat(str(ph["date_prise"])[:19]) - debut).total_seconds()
            except ValueError:
                t = None
            if t is not None and -600 <= t <= pts[-1][3] + 600:
                idx, origine = index_a_l_heure(pts, max(0, min(t, pts[-1][3]))), "heure"
        (placees if idx is not None else a_placer).append({**ph, "idx": idx, "origine": origine})
    placees.sort(key=lambda p: p["idx"])
    return placees, a_placer


def placer_a_la_main(photo_id, lat, lon):
    base.ecrire("UPDATE photos_sorties SET survol_lat=?, survol_lon=? WHERE id=?", (lat, lon, photo_id))


def remettre_automatique(photo_id):
    base.ecrire("UPDATE photos_sorties SET survol_lat=NULL, survol_lon=NULL WHERE id=?", (photo_id,))


def masquer(photo_id, masquee=True):
    base.ecrire("UPDATE photos_sorties SET survol_masquee=? WHERE id=?", (1 if masquee else 0, photo_id))


def creer_vignette(chemin, cote=360):
    """JPEG réduit (octets) pour la page Claude, ou None."""
    try:
        from PIL import Image, ImageOps
        with Image.open(chemin) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((cote, cote))
            import io
            b = io.BytesIO()
            im.save(b, "JPEG", quality=72)
            return b.getvalue()
    except Exception:
        return None


def assurer_vignettes(activite_id):
    """Crée les vignettes manquantes des photos de la sortie (elles voyagent dans la sauvegarde)."""
    from data import photos_sorties as PH
    n = 0
    try:
        lignes = base.lire_tous("SELECT id, fichier FROM photos_sorties WHERE activite_id=? AND vignette IS NULL",
                                (activite_id,))
    except Exception:
        return 0
    for pid, fichier in lignes:
        v = creer_vignette(PH.chemin_photo(fichier or ""))
        if v:
            base.ecrire("UPDATE photos_sorties SET vignette=? WHERE id=?", (v, pid))
            n += 1
    return n


# ------------------------------------------------------------------
# Paquets de données pour la vue
# ------------------------------------------------------------------

def _athlete_fc_max(athlete_id):
    try:
        l = base.lire_un("SELECT fc_max FROM athletes WHERE id=?", (athlete_id,))
        return int(l[0]) if l and l[0] else None
    except Exception:
        return None


def activites_avec_trace(athlete_id, limite=400):
    """[(id, date, nom, type, distance)] des sorties qui ont un tracé, les plus récentes d'abord."""
    return base.lire_tous(
        "SELECT a.id, a.date, a.nom, a.type, a.distance FROM activites a "
        "WHERE a.athlete_id=? AND EXISTS (SELECT 1 FROM parcours_gpx p WHERE p.activite_id=a.id AND p.trace_json IS NOT NULL) "
        "ORDER BY a.date DESC LIMIT ?", (athlete_id, limite))


def a_une_trace(activite_id):
    return bool(base.lire_un("SELECT 1 FROM parcours_gpx WHERE activite_id=? AND trace_json IS NOT NULL LIMIT 1",
                             (activite_id,)))


def donnees_sortie(activite_id, avec_photos=True, url_photo=None):
    """Tout ce que la vue rejoue pour une sortie."""
    act = base.lire_un("SELECT id, athlete_id, date, nom, type, distance, denivele, duree FROM activites WHERE id=?",
                       (activite_id,))
    if not act:
        raise ValueError("Sortie introuvable.")
    ligne = base.lire_un("SELECT trace_json FROM parcours_gpx WHERE activite_id=? AND trace_json IS NOT NULL LIMIT 1",
                         (activite_id,))
    if not ligne:
        raise ValueError("Cette sortie n'a pas de tracé GPS : importe son fichier (FIT ou GPX) pour la voir en 3D.")
    try:
        brut = json.loads(ligne[0])
    except ValueError:
        raise ValueError("Le tracé de cette sortie est illisible.")
    pts, estime = preparer(brut)
    photos_placees, a_placer = [], []
    if avec_photos:
        from data import photos_sorties as PH
        placees, restantes = placer_photos(pts, _photos_brutes(activite_id), act[2], estime)
        conv = url_photo or (lambda f: PH.chemin_photo(f).as_uri())
        photos_placees = [{"id": p["id"], "url": conv(p["fichier"]), "legende": p["legende"] or "",
                           "idx": p["idx"], "origine": p["origine"]} for p in placees]
        a_placer = [{"id": p["id"], "url": conv(p["fichier"]), "legende": p["legende"] or ""} for p in restantes]
    fcm = _athlete_fc_max(act[1])
    return {
        "id": act[0], "titre": act[3] or act[4] or "Sortie", "date": str(act[2] or "")[:16].replace("T", " "),
        "type": act[4] or "", "pts": pts, "temps_estime": estime, "zones": bornes_zones(fcm),
        "photos": photos_placees, "a_placer": a_placer, "stats": statistiques(pts),
    }


def donnees_gpx(chemin, allure_plat_s_km=ALLURE_PLAT_DEFAUT, titre=None):
    """Survol d'un fichier GPX (parcours d'une course avant le départ)."""
    from noyau.traces.gpx_utils import parser_gpx
    from pathlib import Path
    g = parser_gpx(chemin)
    pts, estime = preparer(g.get("points") or [], allure_plat_s_km)
    return {"id": None, "titre": titre or Path(chemin).stem, "date": "", "type": "Parcours",
            "pts": pts, "temps_estime": estime, "zones": [], "photos": [], "a_placer": [],
            "stats": statistiques(pts)}


def donnees_parcours(parcours_id, allure_plat_s_km=ALLURE_PLAT_DEFAUT):
    """Survol d'un parcours déjà importé (Parcours GPX, roadbook d'une course)."""
    l = base.lire_un("SELECT nom, trace_json FROM parcours_gpx WHERE id=?", (parcours_id,))
    if not l or not l[1]:
        raise ValueError("Parcours introuvable ou sans tracé.")
    pts, estime = preparer(json.loads(l[1]), allure_plat_s_km)
    return {"id": None, "titre": l[0] or "Parcours", "date": "", "type": "Parcours", "pts": pts,
            "temps_estime": estime, "zones": [], "photos": [], "a_placer": [], "stats": statistiques(pts)}


def donnees_roadbook(roadbook_id, duree_visee_h=None):
    """Survol du parcours d'une course (roadbook), au rythme de la durée visée s'il y en a une."""
    from noyau.course import roadbook as RB
    rb = RB.charger(roadbook_id)
    if not rb:
        raise ValueError("Roadbook introuvable.")
    brut = rb.get("trace") if isinstance(rb.get("trace"), list) and len(rb.get("trace") or []) > 1 else rb.get("points")
    pts0 = nettoyer(brut)
    if len(pts0) < 2:
        raise ValueError("Ce roadbook n'a pas de tracé : importe le GPX de la course dans le roadbook.")
    allure = ALLURE_PLAT_DEFAUT
    if duree_visee_h:
        d = sum(_hav(pts0[i - 1], pts0[i]) for i in range(1, len(pts0))) / 1000
        alts = _completer_altitudes([p[2] for p in pts0])
        dp = sum(max(0.0, alts[i] - alts[i - 1]) for i in range(1, len(alts)))
        if d > 0:
            allure = duree_visee_h * 3600 / (d + dp / 100)
    pts, estime = preparer([p[:3] for p in pts0], allure)
    return {"id": None, "titre": rb.get("nom") or rb.get("course") or "Parcours de la course", "date": str(rb.get("date") or "")[:10],
            "type": "Parcours", "pts": pts, "temps_estime": True, "zones": [], "photos": [], "a_placer": [],
            "stats": statistiques(pts)}


def donnees_duel(activite_a, activite_b):
    """Deux passages sur le même relief : le second est rejoué en même temps (même temps écoulé)."""
    a = donnees_sortie(activite_a)
    b = donnees_sortie(activite_b, avec_photos=False)
    a["second"] = {"titre": b["titre"], "date": b["date"], "pts": b["pts"], "stats": b["stats"]}
    return a


def vignette_data_url(octets):
    return "data:image/jpeg;base64," + base64.b64encode(octets).decode() if octets else None


def enregistrer_film(athlete_id, activite_id, titre, chemin, format_, duree_s):
    base.ecrire("INSERT INTO survol_films (athlete_id, activite_id, titre, chemin, format, duree_s, cree_le) "
                "VALUES (?,?,?,?,?,?,?)", (athlete_id, activite_id, titre, str(chemin), format_, duree_s,
                                           datetime.now().isoformat(timespec="seconds")))


def films(athlete_id):
    return base.lire_tous("SELECT id, activite_id, titre, chemin, format, duree_s, cree_le FROM survol_films "
                          "WHERE athlete_id=? ORDER BY id DESC", (athlete_id,))
