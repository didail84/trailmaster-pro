"""Survol 3D : préparation des points, statistiques, photos posées sur le parcours, film MP4, fenêtre."""
import json
import math
import wave
from pathlib import Path

import pytest

from noyau.donnees import base
from noyau.survol import donnees as SD
from tests.conftest import ligne_droite


def _boucle(n=400, pas_s=6, avec_fc=True):
    pts = []
    for i in range(n):
        a = i / n * 2 * math.pi
        p = [43.92 + 0.02 * math.sin(a), 5.05 + 0.03 * math.cos(a), 200 + 200 * (1 - math.cos(2 * a)) / 2, i * pas_s]
        if avec_fc:
            p.append(130 + int(30 * math.sin(a)))
        pts.append(p)
    return pts


def _sortie(pts, aid=1, date="2026-12-06 08:00:00"):
    base.ecrire("INSERT INTO activites (id, athlete_id, date, nom, type, distance, duree) VALUES (?,?,?,?,?,?,?)",
                (aid, 1, date, "Boucle", "Trail", 12, 3600))
    base.ecrire("INSERT INTO parcours_gpx (athlete_id, activite_id, nom, trace_json) VALUES (1,?,?,?)",
                (aid, "Boucle", json.dumps(pts)))


def test_preparer_cumule_distance_denivele_et_allure():
    pts = ligne_droite(43.9, 5.0, 101, 10, alt0=100, pente_m=1, pas_s=4)   # 1 km, +100 m, 400 s
    sv, estime = SD.preparer(pts)
    assert not estime and len(sv) == 101
    der = sv[-1]
    assert 995 < der[5] < 1005 and 95 <= der[6] <= 100 and der[7] == 0 and der[3] == 400
    assert 390 <= sv[60][8] <= 410            # allure ~ 6'40" (400 s/km)


def test_temps_estime_sans_horodatage_et_reduction():
    pts = [p[:3] for p in ligne_droite(43.9, 5.0, 5000, 2, alt0=100, pente_m=0.02)]
    sv, estime = SD.preparer(pts, allure_plat_s_km=360, max_points=1000)
    assert estime and len(sv) == 1000 and sv[0] == sv[0] and sv[-1][5] > 9990
    # 10 km + 100 m de D+ ≈ 11 km-effort à 6 min
    assert 3800 < sv[-1][3] < 4100


def test_trace_inexploitable():
    with pytest.raises(ValueError):
        SD.preparer([[0, 0], ["x", 1]])


def test_statistiques_point_haut_montee_km_rapide():
    sv, _ = SD.preparer(_boucle())
    s = SD.statistiques(sv)
    assert s["point_haut"]["alt"] >= 395 and s["point_bas"]["alt"] <= 205
    assert s["plus_longue_montee"]["gain_m"] >= 180
    assert s["km_le_plus_rapide"]["km"] >= 1 and s["fc_max"]["bpm"] >= 155
    assert s["dplus_m"] > 350 and abs(s["dplus_m"] - s["dmoins_m"]) < 30


def test_bornes_zones():
    z = SD.bornes_zones(185)
    assert len(z) == 5 and z == sorted(z)


def test_placer_photos_gps_heure_main_et_masquee():
    sv, _ = SD.preparer(_boucle())
    photos = [
        {"id": 1, "latitude": sv[100][0], "longitude": sv[100][1], "date_prise": None},
        {"id": 2, "latitude": None, "longitude": None, "date_prise": "2026-12-06 08:20:00"},   # t = 1200 s → point 200
        {"id": 3, "latitude": 44.5, "longitude": 6.0, "date_prise": None},                     # loin du parcours
        {"id": 4, "latitude": None, "longitude": None, "survol_lat": sv[300][0], "survol_lon": sv[300][1]},
        {"id": 5, "latitude": sv[50][0], "longitude": sv[50][1], "masquee": 1},
    ]
    placees, a_placer = SD.placer_photos(sv, photos, "2026-12-06 08:00:00")
    pos = {p["id"]: (p["idx"], p["origine"]) for p in placees}
    assert pos[1] == (100, "gps") and pos[2][1] == "heure" and abs(pos[2][0] - 200) <= 1 and pos[4] == (300, "main")
    assert [p["id"] for p in a_placer] == [3] and 5 not in pos
    assert [p["id"] for p in placees] == [1, 2, 4]


def test_donnees_sortie_avec_photos(base_vide, tmp_path):
    from PIL import Image
    from data import photos_sorties as PH
    _sortie(_boucle())
    assert SD.a_une_trace(1) and [r[0] for r in SD.activites_avec_trace(1)] == [1]
    f = tmp_path / "p.jpg"
    Image.new("RGB", (400, 300), "#c84").save(f)
    r = PH.ajouter_photo(f, 1, activite_id=1, rattacher_auto=False)
    assert r["erreur"] is None
    d = SD.donnees_sortie(1)
    assert d["photos"] == [] and len(d["a_placer"]) == 1 and d["zones"]
    pts = d["pts"]
    SD.placer_a_la_main(r["id"], pts[120][0], pts[120][1])
    d = SD.donnees_sortie(1)
    assert d["photos"][0]["idx"] == 120 and d["photos"][0]["origine"] == "main" and d["photos"][0]["url"].startswith("file:")
    assert SD.assurer_vignettes(1) == 1
    assert base.lire_un("SELECT length(vignette) FROM photos_sorties WHERE id=?", (r["id"],))[0] > 500
    SD.masquer(r["id"])
    assert SD.donnees_sortie(1)["photos"] == []
    SD.masquer(r["id"], False)
    SD.remettre_automatique(r["id"])
    assert SD.donnees_sortie(1)["a_placer"]


def test_sans_trace_message_clair(base_vide):
    base.ecrire("INSERT INTO activites (id, athlete_id, date, nom) VALUES (2, 1, '2026-12-01', 'Tapis')")
    with pytest.raises(ValueError, match="tracé GPS"):
        SD.donnees_sortie(2)


def test_duel_gpx_et_parcours(base_vide, tmp_path):
    _sortie(_boucle(), 1)
    _sortie(_boucle(pas_s=5), 2, "2026-12-13 08:00:00")
    d = SD.donnees_duel(1, 2)
    assert d["second"]["pts"][-1][3] < d["pts"][-1][3]
    gpx = tmp_path / "course.gpx"
    pts = "".join(f'<trkpt lat="{43.9 + i * 0.001}" lon="5.0"><ele>{100 + i}</ele></trkpt>' for i in range(50))
    gpx.write_text(f'<?xml version="1.0"?><gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1"><trk><name>X</name><trkseg>{pts}</trkseg></trk></gpx>')
    g = SD.donnees_gpx(gpx)
    assert g["temps_estime"] and g["pts"][-1][3] > 0 and g["titre"] == "course"
    pid = base.lire_un("SELECT id FROM parcours_gpx WHERE activite_id=1")[0]
    assert SD.donnees_parcours(pid)["pts"]


def test_photo_iphone_heic(base_vide, tmp_path):
    pillow_heif = pytest.importorskip("pillow_heif")
    from PIL import Image
    from data import photos_sorties as PH
    pillow_heif.register_heif_opener()
    f = tmp_path / "IMG_0001.HEIC"
    im = Image.new("RGB", (640, 480), "#48c")
    ex = Image.Exif()
    ex[306] = "2026:12:06 08:30:00"
    gps = {1: "N", 2: (43.0, 55.0, 9.84), 3: "E", 4: (5.0, 3.0, 3.96)}
    ex[0x8825] = gps
    im.save(f, format="HEIF", exif=ex.tobytes())
    exif = PH._lire_exif(f)
    assert exif["date"].hour == 8 and abs(exif["lat"] - 43.91940) < 1e-3 and abs(exif["lon"] - 5.0511) < 1e-3
    r = PH.ajouter_photo(f, 1, rattacher_auto=False)
    assert r["erreur"] is None and PH.chemin_photo(f"p1_{base.lire_un('SELECT empreinte FROM photos_sorties')[0][:12]}.jpg").exists()


def test_film_mp4_avec_musique(tmp_path):
    from noyau.survol import film as SF
    if not SF.ffmpeg_disponible():
        pytest.skip("ffmpeg absent")
    son = tmp_path / "m.wav"
    with wave.open(str(son), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"\x00\x10" * 8000 * 5)
    e = SF.Ecrivain(tmp_path / "f.mp4", 320, 180, 10)
    for i in range(20):
        e.ajouter(bytes([i * 10 % 256]) * (320 * 180 * 3))
    chemin, duree = e.terminer(son)
    assert chemin.exists() and chemin.stat().st_size > 1000 and duree == 2
    assert not (tmp_path / "f.sans_son.mp4").exists()
    assert SF.nom_fichier("Boucle du Luberon !", "2026-12-06", "vertical") == "Survol_2026-12-06_Boucle_du_Luberon_vertical.mp4"
    with pytest.raises(ValueError):
        e2 = SF.Ecrivain(tmp_path / "g.mp4", 32, 18, 10)
        try:
            e2.ajouter(b"x")
        finally:
            e2.annuler()


def test_page_et_fenetre(base_vide):
    from interface import survol_3d as S3
    _sortie(_boucle())
    d = SD.donnees_sortie(1)
    html = S3.html_survol(d, S3.reglages())
    assert "maplibre-gl.js" in html and "survol.js" in html and '"titre": "Boucle"' in html
    assert (S3.ASSETS / "maplibre" / "maplibre-gl.js").exists() and (S3.ASSETS / "survol" / "survol.js").exists()
    S3.enregistrer_reglage("leger", True)
    assert S3.reglages()["leger"] is True
    if not S3.WEBENGINE:
        pytest.skip("QtWebEngine absent")
    # le moteur web doit naître avant l'application Qt : fenêtre ouverte dans un processus à part
    import subprocess, sys, os
    racine = Path(__file__).resolve().parents[1]
    code = (
        "import sys; sys.path.insert(0, %r)\n"
        "import data.database as db; from pathlib import Path; db.CHEMIN_BDD = Path(%r)\n"
        "from PySide6.QtCore import Qt, QCoreApplication; QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)\n"
        "from interface import survol_3d as S3\n"
        "from PySide6.QtWidgets import QApplication; app = QApplication([])\n"
        "f = S3.SurvolFenetre(('sortie', 1), 1)\n"
        "print('OK', f.combo_sortie.count(), f.donnees['id'], len(f.donnees['pts']), flush=True)\n"
        "import os; os._exit(0)\n"
    ) % (str(racine), str(base_vide))
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QTWEBENGINE_CHROMIUM_FLAGS="--no-sandbox")
    # sortie dans un fichier (pas de tuyau) : un processus du moteur web resté ouvert ne peut pas bloquer le test
    sortie = base_vide.parent / "survol_sortie.txt"
    with open(sortie, "w") as f_out:
        proc = subprocess.Popen([sys.executable, "-c", code], stdout=f_out, stderr=subprocess.STDOUT, env=env)
        try:
            proc.wait(timeout=120)
        except subprocess.TimeoutExpired:
            proc.kill()
    texte = sortie.read_text(errors="replace")
    assert "OK 1 1 400" in texte, texte[-800:]


def test_page_claude_reprend_le_meme_survol():
    racine = Path(__file__).resolve().parents[1]
    js = (racine / "interface" / "assets" / "survol" / "survol.js").read_text(encoding="utf-8")
    page = (racine / "page_claude" / "trail_hub_center.html").read_text(encoding="utf-8")
    debut, fin = page.index("/* SURVOL-DEBUT */") + len("/* SURVOL-DEBUT */\n"), page.index("/* SURVOL-FIN */")
    assert page[debut:fin].strip() == js.strip()
