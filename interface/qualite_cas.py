"""
TrailMaster Pro — cas de référence du contrôle qualité.

  A. Formules du sport comparées aux tables publiées (VDOT de Daniels,
     Riegel, TRIMP de Banister, distances GPS).
  B. Double calcul : chaque résultat recalculé ici par une autre méthode.
  C. Garde-fous : valeurs physiologiquement impossibles refusées ou signalées.

installer_garde_fous() est appelé au démarrage (main.py) : pendant
l'utilisation, chaque VMA, VO2max ou charge calculée est contrôlée.
"""

import math

from interface import qualite as Q
from interface import vo2max as _vo2max
from interface import vma as _vma
from interface import records as _records
from interface import conformite as _conformite
from interface import gpx_utils as _gpx
from interface import coach as _coach


def _version():
    try:
        from interface.verification_maj import version_locale
        return str(version_locale() or "")
    except Exception:
        return ""


Q.config(
    logiciel="TrailMaster Pro",
    version=_version(),
    depot="didail84/trailmaster-pro",
    exemple_erreur="Ex. : ma VMA affichée est de 22 km/h après une sortie en côte, c’est impossible…",
    sources=[
        {"nom": "VO2max / VDOT (formule de Daniels & Gilbert)", "type": "verifie",
         "origine": "J. Daniels, Daniels’ Running Formula — comparé aux tables VDOT", "verifie_le": "2026-12-02", "revoir_apres": 730},
        {"nom": "Prédiction de temps (formule de Riegel, exposant 1,06)", "type": "source",
         "origine": "P. Riegel, American Scientist (1981)", "verifie_le": "2026-12-02", "revoir_apres": 730},
        {"nom": "Charge d’entraînement (TRIMP de Banister)", "type": "source",
         "origine": "Banister (1991), coefficients homme 0,64·e^1,92x / femme 0,86·e^1,67x", "verifie_le": "2026-12-02", "revoir_apres": 730},
        {"nom": "Équivalence dénivelé : 125 m D+ ≈ 1 km à plat", "type": "a-confirmer",
         "origine": "Règle pratique du logiciel (les « km-effort » usuels comptent 100 m D+ = 1 km)", "verifie_le": "2026-12-02", "revoir_apres": 365},
        {"nom": "Distances GPS (formule de Haversine)", "type": "verifie",
         "origine": "Rayon terrestre moyen 6 371 km", "verifie_le": "2026-12-02", "revoir_apres": 1095},
        {"nom": "Conseils du coach IA (Gemini)", "type": "ia",
         "origine": "Réponses générées : à prendre comme des avis, pas comme des mesures", "verifie_le": "2026-12-02", "revoir_apres": 365},
    ],
)

FORMULES = "A. Formules comparées aux tables publiées"
DOUBLE = "B. Double calcul (méthode indépendante)"
GARDES = "C. Garde-fous"


# ---------------------------------------------------------------- A
@Q.cas("VO2max : tables VDOT de Daniels (5 km et 10 km)", groupe=FORMULES)
def _(t):
    vo2 = Q.brut(_vo2max.estimer_vo2max)
    # Daniels’ Running Formula : VDOT 50 = 5 km en 19:57 et 10 km en 41:21 ; VDOT 52 = 10 km en 40:03
    t.proche(vo2(5, 19 * 60 + 57), 50.0, 0.006, "5 km en 19:57 (VDOT 50)")
    t.proche(vo2(10, 41 * 60 + 21), 50.0, 0.006, "10 km en 41:21 (VDOT 50)")
    t.proche(vo2(10, 40 * 60 + 3), 52.0, 0.006, "10 km en 40:03 (VDOT 52)")
    t.egal(vo2(0, 1200), None, "distance nulle refusée")
    t.egal(vo2(5, 0), None, "durée nulle refusée")


@Q.cas("Prédiction de temps : formule de Riegel", groupe=FORMULES)
def _(t):
    p = _records.calculer_predictions({"10 km": {"duree_s": 45 * 60}})
    t.proche(p["Semi-marathon"]["duree_s"], 45 * 60 * (21.1 / 10) ** 1.06, 0.001, "semi depuis 10 km en 45:00")
    t.proche(p["Marathon"]["duree_s"], 45 * 60 * (42.2 / 10) ** 1.06, 0.001, "marathon depuis 10 km en 45:00")
    t.egal(p["10 km"], None, "pas de prédiction de la distance connue elle-même")
    t.vrai(p["5 km"]["duree_s"] < 45 * 60 < p["Semi-marathon"]["duree_s"] < p["Marathon"]["duree_s"],
           "les temps prédits doivent augmenter avec la distance")
    t.proche(_records.EXPOSANT_RIEGEL, 1.06, 0, "exposant de Riegel")


@Q.cas("Charge : TRIMP de Banister (homme et femme)", groupe=FORMULES)
def _(t):
    charge = Q.brut(_coach.calculer_charge_activite)
    act = {"type": "Trail", "duree": 3600, "frequence_cardiaque_moyenne": 150, "distance": 10}
    x = (150 - 50) / (190 - 50)
    h, m = charge(act, {"fc_repos": 50, "fc_max": 190, "sexe": "H"})
    t.egal(m, "trimp", "méthode")
    t.proche(h, 60 * x * 0.64 * math.exp(1.92 * x), 0.002, "TRIMP homme 1 h à 150 bpm")
    f, _m = charge(act, {"fc_repos": 50, "fc_max": 190, "sexe": "F"})
    t.proche(f, 60 * x * 0.86 * math.exp(1.67 * x), 0.002, "TRIMP femme 1 h à 150 bpm")
    t.egal(charge({"duree": 0, "distance": 0}, None), (0.0, "aucune"), "séance vide")


@Q.cas("Distances GPS : formule de Haversine", groupe=FORMULES)
def _(t):
    d = _gpx._distance_haversine_km
    t.proche(d(0, 0, 1, 0), math.pi / 180 * 6371, 1e-6, "1° de latitude (111,19 km)")
    t.proche(d(48.8566, 2.3522, 43.2965, 5.3698), 660.48, 0.002, "Paris → Marseille à vol d’oiseau")
    t.proche(d(43.9, 5.2, 43.9, 5.2), 0, 0, "même point", tol_abs=1e-9)


@Q.cas("Allures et conformité des séances", groupe=FORMULES)
def _(t):
    t.egal(_vma.allure_texte(12), "5:00 /km", "12 km/h")
    t.egal(_vma.allure_texte(15), "4:00 /km", "15 km/h")
    t.egal(_vma.allure_texte(0), "—", "vitesse nulle")
    t.proche(_conformite.parser_allure("5:30"), 5.5, 0, "« 5:30 » en minutes")
    t.egal(_conformite.parser_allure("abc"), None, "allure illisible refusée")
    etapes = [{"mode": "distance", "valeur": 10, "allure_cible": "5:00"}]
    r = _conformite.calculer_score_conformite(etapes, 10, 50)
    t.egal(r["score"], 100, "séance faite exactement comme prévu")
    r2 = _conformite.calculer_score_conformite(etapes, 5, 25)
    t.vrai(r2["score"] < 60, "séance faite à moitié : score bas")
    pct = [p for _n, p, _a in _vma.allures_reference(16)]
    t.egal(pct, sorted(pct), "allures de référence rangées de la plus lente à la plus rapide")


# ---------------------------------------------------------------- B
@Q.cas("VMA ↔ VO2max : le calcul inverse retombe sur le départ", groupe=DOUBLE)
def _(t):
    for vo2 in (35, 45, 55, 65, 75):
        v = _vma.vitesse_vma_depuis_vo2max(vo2)          # km/h
        v_m_min = v / 0.06
        retour = -4.60 + 0.182258 * v_m_min + 0.000104 * v_m_min ** 2
        t.proche(retour, vo2, 0.002, f"VO2max {vo2} → {v} km/h → VO2")


@Q.cas("Haversine comparé à la loi des cosinus sphérique", groupe=DOUBLE)
def _(t):
    def cosinus(lat1, lon1, lat2, lon2):
        p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
        return 6371.0 * math.acos(min(1, math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl)))
    for a in [(44.05, 5.05, 44.12, 5.21), (45.83, 6.86, 45.92, 6.87), (43.95, 4.80, 48.85, 2.35)]:
        t.proche(_gpx._distance_haversine_km(*a), cosinus(*a), 1e-4, f"distance {a}")


@Q.cas("VMA d’une sortie : le dénivelé compte comme de la distance", groupe=DOUBLE)
def _(t):
    vma = Q.brut(_vma.vma_depuis_effort)
    vo2 = Q.brut(_vo2max.estimer_vo2max)
    # 10 km + 500 m D+ en 1 h = 14 km « à plat » en 1 h
    t.proche(vma(10, 500, 3600), _vma.vitesse_vma_depuis_vo2max(vo2(14, 3600)), 0.001, "10 km / 500 m D+ en 1 h")
    t.egal(vma(2, 0, 600), None, "sortie trop courte ignorée")
    t.egal(vma(10, 0, 30 * 60), None, "allure impossible (3:00 /km) ignorée")


# ---------------------------------------------------------------- C
@Q.cas("Les valeurs calculées restent dans les limites humaines", groupe=GARDES)
def _(t):
    vma = Q.brut(_vma.vma_depuis_effort)
    for km, dp, duree in [(5, 0, 1200), (10, 0, 2400), (21.1, 300, 6600), (42.2, 2000, 6 * 3600), (15, 1200, 2.5 * 3600)]:
        v = vma(km, dp, duree)
        if v is not None:
            t.entre(v, 8, 25, f"VMA {km} km / {dp} m D+ / {duree / 3600:.1f} h")
    t.entre(Q.brut(_vo2max.estimer_vo2max)(5, 15 * 60), 20, 90, "VO2max pour un 5 km en 15:00")


def installer_garde_fous():
    """Contrôle chaque calcul pendant l'utilisation (appelé au démarrage)."""
    def vo2(res, args, kw):
        Q.borne(res, 15, 95, "VO2max estimé", "ml/kg/min")

    def vma(res, args, kw):
        Q.borne(res, 6, 27, "VMA estimée", "km/h")

    def charge(res, args, kw):
        if isinstance(res, tuple) and res:
            Q.borne(res[0], 0, 2000, "Charge de la séance")

    Q.surveiller(_vo2max, "estimer_vo2max", vo2)
    Q.surveiller(_vma, "vma_depuis_effort", vma)
    Q.surveiller(_coach, "calculer_charge_activite", charge)
    Q.installer_capture_erreurs()
