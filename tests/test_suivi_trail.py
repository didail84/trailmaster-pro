"""
Tests du « Suivi trail » (tableau de bord tenu avec Claude) : lecture des fichiers, valeurs pièges, moyenne
des 7 pesées, reprise du week-end, voyants des règles de récupération, import sans doublon, export au même
format (aller-retour exact) et écran.

Les valeurs attendues sont calculées à la main dans les commentaires.
Lancer depuis le dossier du projet :  python3 -m pytest tests/test_suivi_trail.py
"""

import json
import os
import sqlite3
from datetime import date

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import data.database as db
from noyau.suivi_trail import regles as R


def _j(d, poids=None, jn=None, rpe=None, taille=None, moment="matin", jambes=None, note=None):
    return {"id": f"{d}-{moment}", "date": d, "moment": moment, "poids": poids, "jambes": jambes,
            "jambes_note": jn, "fatigue": rpe, **({"taille_cm": taille} if taille is not None else {}), "note": note}


@pytest.fixture
def base(tmp_path, monkeypatch):
    chemin = tmp_path / "test.db"
    monkeypatch.setattr(db, "CHEMIN_BDD", chemin)
    db.creer_base_de_donnees()
    c = sqlite3.connect(chemin)
    c.execute("INSERT INTO athletes (id, nom, prenom) VALUES (1, 'Beltran', 'Didier')")
    c.commit()
    c.close()
    return chemin


# ------------------------------------------------------------------
# Lecture et valeurs pièges
# ------------------------------------------------------------------

def test_valeurs_pieges_laissees_vides():
    j, ign = R.normaliser_journal([
        _j("2026-12-01", poids=900, jn=14, rpe=-2),          # hors bornes -> vides
        {"date": "2026-12-02", "poids": "NaN", "jambes_note": float("inf"), "fatigue": "3"},
        {"date": "pas une date", "poids": 80},                # ignoré
        {"date": "03/12/2026", "poids": "81,5", "moment": "Soir"},
        "n'importe quoi",                                     # ignoré
    ])
    assert ign == 2
    assert j[0]["poids"] is None and j[0]["jambes_note"] is None and j[0]["fatigue"] is None
    assert j[1]["poids"] is None and j[1]["jambes_note"] is None and j[1]["fatigue"] == 3
    assert j[2] == {**j[2], "date": "2026-12-03", "moment": "soir", "poids": 81.5}


def test_doublon_meme_jour_meme_moment_le_dernier_gagne():
    j, _ = R.normaliser_journal([_j("2026-12-01", poids=82.0), _j("2026-12-01", poids=81.8),
                                 _j("2026-12-01", poids=83.0, moment="soir")])
    assert [(r["moment"], r["poids"]) for r in j] == [("matin", 81.8), ("soir", 83.0)]


def test_lire_donnees_reconnait_les_formes():
    assert len(R.lire_donnees([_j("2026-12-01", 82)])["journal"]) == 1
    s = [{"date": "2026-12-13", "type": "Course", "charge": 328, "detail": "x"}]
    assert len(R.lire_donnees(s)["seances"]) == 1
    both = R.lire_donnees({"journal": [_j("2026-12-01", 82)], "seances": s})
    assert len(both["journal"]) == 1 and len(both["seances"]) == 1
    assert R.lire_donnees({"rows": s})["seances"] == s
    assert R.lire_donnees([{"truc": 1}]) == {"journal": [], "seances": []}


def test_fichier_illisible_message_clair(tmp_path):
    f = tmp_path / "x.json"
    f.write_text("{pas du json", encoding="utf-8")
    with pytest.raises(R.ErreurSuiviTrail, match="JSON"):
        R.lire_fichiers([f])
    g = tmp_path / "y.json"
    g.write_text('[{"a": 1}]', encoding="utf-8")
    with pytest.raises(R.ErreurSuiviTrail, match="ne ressemble"):
        R.lire_fichiers([g])
    with pytest.raises(R.ErreurSuiviTrail, match="introuvable"):
        R.lire_fichiers([tmp_path / "absent.json"])


def test_csv_du_journal_accepte(tmp_path):
    f = tmp_path / "suivi.csv"
    f.write_text("Date;Moment;Poids (kg);Fatigue jambes (/10);Fatigue ressentie (RPE /10);Tour de taille (cm);"
                 "État des jambes;Commentaires\n02/12/2026;matin;82,3;4;3;94;;Tour de taille\n", encoding="utf-8")
    d = R.lire_fichiers([f])
    r = d["journal"][0]
    assert (r["date"], r["poids"], r["jambes_note"], r["fatigue"], r["taille_cm"]) == ("2026-12-02", 82.3, 4, 3, 94.0)


# ------------------------------------------------------------------
# Calculs (valeurs faites à la main)
# ------------------------------------------------------------------

def test_moyenne_des_7_pesees_du_matin():
    # 8 matins de 80 à 87 kg + un soir à 99 kg (ignoré)
    lignes = [_j(f"2026-12-{i:02d}", poids=79 + i) for i in range(1, 9)] + [_j("2026-12-08", 99, moment="soir")]
    j, _ = R.normaliser_journal(lignes)
    m = R.moyennes_glissantes(j)
    assert m[0] == ("2026-12-01", 80.0)                      # 1 pesée
    assert m[2] == ("2026-12-03", 81.0)                      # (80+81+82)/3
    assert m[-1] == ("2026-12-08", 84.0)                     # (81+…+87)/7 = 588/7 = 84
    c = R.cartes(j, [], date(2026, 12, 8))
    assert c["dernier_poids"] == 87.0 and c["moyenne_7"] == 84.0 and c["nb_moyenne"] == 7
    assert c["evolution_7"] == 4.0                           # 84 − 80 (moyenne au 01/12)


def test_reprise_du_week_end():
    # vendredi 11/12 81,7 ; lundi 14/12 82,6 -> +0,9 (au-dessus) ; ven. 04/12 82,7, lun. 07/12 81,9 -> −0,8
    j, _ = R.normaliser_journal([_j("2026-12-04", 82.7), _j("2026-12-07", 81.9), _j("2026-12-11", 81.7),
                                 _j("2026-12-14", 82.6), _j("2026-11-30", 82.0)])   # lundi 30/11 sans vendredi
    rep = R.reprises_week_end(j)
    assert [(r["lundi"], r["ecart"], r["ok"]) for r in rep] == [("2026-12-07", -0.8, True), ("2026-12-14", 0.9, False)]
    # pile +0,5 n'est pas « moins de +0,5 »
    j2, _ = R.normaliser_journal([_j("2026-12-11", 81.5), _j("2026-12-14", 82.0)])
    assert R.reprises_week_end(j2)[0]["ok"] is False


def _voyant(vs, cle):
    return next(v for v in vs if v["cle"] == cle)


@pytest.mark.parametrize("note,niveau", [(0, "vert"), (3, "vert"), (4, "orange"), (5, "orange"), (6, "rouge"), (9, "rouge")])
def test_voyant_intensite_seuil_3(note, niveau):
    j, _ = R.normaliser_journal([_j("2026-12-14", 82, jn=note, rpe=3)])
    assert _voyant(R.voyants(j, [], date(2026, 12, 14)), "intensite")["niveau"] == niveau


def test_voyant_intensite_sans_releve_du_jour():
    j, _ = R.normaliser_journal([_j("2026-12-13", 82, jn=2)])
    v = _voyant(R.voyants(j, [], date(2026, 12, 14)), "intensite")
    assert v["niveau"] == "gris" and "Pas encore de relevé" in v["texte"]


def test_seance_de_jambes_et_48h():
    s, _ = R.normaliser_seances([
        {"date": "2026-12-08", "type": "Salle", "detail": "Squats, presse, fentes — séance jambes"},
        {"date": "2026-12-09", "type": "Trail seul", "distance_km": 10},        # lendemain : écart
        {"date": "2026-12-12", "type": "Salle", "detail": "Haut du corps"},     # pas les jambes
        {"date": "2026-12-12", "type": "Salle — vélo d'intérieur", "distance_km": 9},
    ])
    assert [x["date"] for x in s if R.est_seance_jambes(x)] == ["2026-12-08"]
    assert [x["type"] for x in s if R.est_sortie(x)] == ["Trail seul"]
    assert R.ecarts_jambes(s) == [{"jambes": "2026-12-08", "sortie": "2026-12-09", "type": "Trail seul"}]
    # le lendemain des jambes : rouge, pas de sortie avant le jeudi 10/12
    v = _voyant(R.voyants([], s, date(2026, 12, 9)), "jambes_48h")
    assert v["niveau"] == "rouge" and "jeu. 10/12" in v["texte"]
    # 48 h passées, mais l'écart du 09/12 reste signalé (orange) pendant 4 semaines
    v = _voyant(R.voyants([], s, date(2026, 12, 14)), "jambes_48h")
    assert v["niveau"] == "orange" and "Écart" in v["texte"]
    assert _voyant(R.voyants([], s, date(2027, 1, 20)), "jambes_48h")["niveau"] == "vert"


def test_tour_de_taille_le_jeudi():
    j, _ = R.normaliser_journal([_j("2026-12-02", 82.3, taille=94)])
    assert _voyant(R.voyants(j, [], date(2026, 12, 10)), "taille")["niveau"] == "orange"   # jeudi, pas mesuré
    assert _voyant(R.voyants(j, [], date(2026, 12, 11)), "taille")["niveau"] == "orange"   # vendredi : oublié
    assert _voyant(R.voyants(j, [], date(2026, 12, 14)), "taille")["niveau"] == "gris"     # lundi : à venir
    j2, _ = R.normaliser_journal([_j("2026-12-10", 81.5, taille=93.5)])
    v = _voyant(R.voyants(j2, [], date(2026, 12, 11)), "taille")
    assert v["niveau"] == "vert" and "93,5 cm" in v["texte"]


# ------------------------------------------------------------------
# Base : import sans doublon, export au même format
# ------------------------------------------------------------------

JOURNAL = [
    _j("2026-12-11", 81.7, 3, 3, note="Veille de repos"),
    _j("2026-12-13", 82.7, 3, 3, note="Jour de course"),
    _j("2026-12-14", 82.6, 4, 3, jambes="Quadriceps tirent un peu", note="Lendemain de course"),
    _j("2026-12-02", 82.3, 4, 3, taille=94.0, note="Tour de taille"),
    _j("2026-10-11", 85.0, 5, 4, moment="après séance", jambes="Normales"),
]
SEANCES = [
    {"date": "2026-12-13", "type": "Course — Écotrail de Cavaillon (12 km)", "distance_km": 11.94, "dplus": 393,
     "duree": "1 h 15 min 27 (officiel)", "fc_moy": 157, "charge": 328, "detail": "142e au scratch"},
    {"date": "2026-12-09", "type": "Fractionné en côte (club)", "distance_km": 6.5, "dplus": 219, "duree": "44 min",
     "fc_moy": 148, "charge": 364, "detail": "Pyramide 4-3-2-1 min"},
]


def _fichiers(tmp_path):
    pj, ps = tmp_path / "journal.json", tmp_path / "seances.json"
    pj.write_text(json.dumps(JOURNAL, ensure_ascii=False), encoding="utf-8")
    ps.write_text(json.dumps(SEANCES, ensure_ascii=False), encoding="utf-8")
    return pj, ps


def test_migration_21_table_des_seances(base):
    c = sqlite3.connect(base)
    cols = [r[1] for r in c.execute("PRAGMA table_info(suivi_trail_seances)")]
    assert {"athlete_id", "date", "type", "charge", "detail", "uuid"} <= set(cols)
    assert c.execute("SELECT MAX(version) FROM schema_version").fetchone()[0] >= 24


def test_import_deux_fois_sans_doublon(base, tmp_path):
    d = R.lire_fichiers(_fichiers(tmp_path))
    cr = R.importer(1, d)
    assert cr["releves"] == (5, 0, 0) and cr["seances"] == (2, 0, 0)
    cr2 = R.importer(1, R.lire_fichiers(_fichiers(tmp_path)))
    assert cr2["releves"] == (0, 0, 5) and cr2["seances"] == (0, 0, 2)
    c = sqlite3.connect(base)
    assert c.execute("SELECT COUNT(*) FROM suivi_corporel").fetchone()[0] == 5
    assert c.execute("SELECT COUNT(*) FROM suivi_trail_seances").fetchone()[0] == 2
    # Le relevé est le même que celui de « Poids & récupération » : état et texte des jambes rangés comme l'import Excel
    etat, notes = c.execute("SELECT etat_jambes, notes FROM suivi_corporel WHERE date='2026-12-14'").fetchone()
    assert etat == "Fatiguées" and notes == "Jambes : Quadriceps tirent un peu — Lendemain de course"


def test_import_complete_sans_ecraser(base, tmp_path):
    c = sqlite3.connect(base)
    c.execute("INSERT INTO suivi_corporel (athlete_id, date, moment, poids_kg, notes) "
              "VALUES (1, '2026-12-13', 'matin', 82.9, 'Saisi à la main')")
    c.commit()
    cr = R.importer(1, R.lire_fichiers(_fichiers(tmp_path)))
    assert cr["releves"] == (4, 1, 0)
    poids, fj, notes = c.execute("SELECT poids_kg, fatigue_jambes, notes FROM suivi_corporel "
                                 "WHERE date='2026-12-13'").fetchone()
    assert (poids, fj, notes) == (82.9, 3, "Saisi à la main")       # poids et note gardés, jambes complétées


def test_seance_corrigee_mise_a_jour(base, tmp_path):
    R.importer(1, R.lire_fichiers(_fichiers(tmp_path)))
    corr = [dict(SEANCES[0], duree="1 h 15 min 27", detail="Classement corrigé")]
    assert R.importer(1, {"journal": [], "seances": R.normaliser_seances(corr)[0]})["seances"] == (0, 1, 0)
    s = [x for x in R.seances_de(1) if x["date"] == "2026-12-13"][0]
    assert s["detail"] == "Classement corrigé" and s["charge"] == 328


def test_export_aller_retour_exact(base, tmp_path):
    R.importer(1, R.lire_fichiers(_fichiers(tmp_path)))
    pj, ps = R.exporter(1, tmp_path / "export")
    j = sorted(json.loads(pj.read_text(encoding="utf-8")), key=lambda r: r["id"])
    attendu = sorted(JOURNAL, key=lambda r: r["id"])
    ids = [r["id"] for r in j]
    assert ids == [r["id"].replace("après séance", "apres") for r in attendu]
    for a, b in zip(attendu, j):
        for k in ("date", "moment", "poids", "jambes", "jambes_note", "fatigue", "taille_cm", "note"):
            assert a.get(k) == b.get(k), (a["id"], k)
    s = json.loads(ps.read_text(encoding="utf-8"))
    assert sorted(s, key=lambda x: x["date"]) == sorted(SEANCES, key=lambda x: x["date"])
    # et le fichier exporté se réimporte tel quel, sans rien changer
    assert R.importer(1, R.lire_fichiers([pj, ps]))["releves"][0] == 0


def test_importer_sans_athlete_refuse():
    with pytest.raises(R.ErreurSuiviTrail):
        R.importer(None, {"journal": [], "seances": []})


# ------------------------------------------------------------------
# Écran
# ------------------------------------------------------------------

def test_ecran_suivi_trail(base, tmp_path):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    R.importer(1, R.lire_fichiers(_fichiers(tmp_path)))
    from interface.suivi_trail import SuiviTrail, html_seance
    e = SuiviTrail(1)
    app.processEvents()
    assert e.cartes["poids"].valeur.text() == "82,6 kg"
    assert e.table_journal.rowCount() == 5 and e.table_seances.rowCount() == 2
    assert len(e.labels_voyants) == 4              # intensité, jambes et sorties, week-end, tour de taille
    assert "Écotrail" in e.lecteur.toPlainText()
    assert "Choisis" in html_seance(None)
    e.periode.setCurrentIndex(2)
    app.processEvents()
    e.close()


def test_onglet_dans_suivi():
    import interface.suivi as S
    import inspect
    assert "SuiviTrail" in inspect.getsource(S)
