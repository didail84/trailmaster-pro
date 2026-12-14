"""
Suivi trail — le tableau de bord tenu chaque matin avec Claude, dans le logiciel.

Deux listes, au format exact des fichiers du tableau de bord :
  - journal.json : un relevé par ligne — date, moment (matin, soir, après séance), poids, état des jambes en
    texte libre, note des jambes /10 (« jambes_note »), fatigue ressentie RPE /10 (« fatigue »), tour de
    taille (« taille_cm », facultatif) et note ;
  - seances.json : une séance par ligne — date, type, distance, D+, durée (texte), FC moyenne, charge Garmin
    et détail.

Le journal va dans les relevés de « Poids & récupération » (table suivi_corporel) : rien n'est en double, et
un relevé déjà présent n'est que complété (aucune case remplie n'est écrasée). Les séances vont dans la table
suivi_trail_seances (base version 21) ; une séance est reconnue par sa date et son type.

Les règles de récupération de Didier sont des voyants calculés ici, sans IA :
  1. intensité seulement si les jambes sont à 3/10 ou moins (relevé du matin) ;
  2. pas de jambes lourdes la veille d'une sortie (pas de séance de jambes en salle la veille) ;
  3. 48 h entre une séance de jambes et la sortie suivante ;
  4. reprise du week-end inférieure à +0,5 kg (pesée du lundi comparée à celle du vendredi) ;
  5. tour de taille le jeudi.
Seules les pesées du MATIN comptent pour le poids (cartes, moyenne sur 7 pesées, reprise du week-end).
"""

import json
import math
from datetime import date, datetime, timedelta
from pathlib import Path

from noyau.imports import import_suivi_excel as IMP

MOMENTS = IMP.MOMENTS                      # matin, soir, après séance
SEUIL_INTENSITE = 3                        # jambes /10 au plus pour de l'intensité
SEUIL_REPRISE_KG = 0.5                     # reprise du week-end tolérée (strictement moins)
NB_MOYENNE = 7                             # moyenne sur les 7 dernières pesées du matin
JOUR_TAILLE = 3                            # jeudi (lundi = 0)
DELAI_JAMBES_JOURS = 2                     # 48 h entre une séance de jambes et la sortie suivante
BORNES = {"poids": (20.0, 250.0), "taille_cm": (40.0, 200.0), "jambes_note": (0, 10), "fatigue": (0, 10),
          "distance_km": (0.0, 500.0), "dplus": (0, 20000), "fc_moy": (30, 230), "charge": (0, 5000)}
SEPARATEUR_NOTE = " — "
NIVEAUX = ("vert", "orange", "rouge", "gris")
_ID_MOMENT = {"matin": "matin", "soir": "soir", "après séance": "apres"}


class ErreurSuiviTrail(ValueError):
    """Message lisible ; rien n'a été écrit."""


# ------------------------------------------------------------------
# Lecture et contrôle des valeurs
# ------------------------------------------------------------------

def _nombre(v, cle):
    """Nombre fini dans ses bornes, sinon None (texte « 81,5 » accepté)."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, str):
        t = v.strip().replace(",", ".").replace(" ", "").replace(" ", "")
        if not t:
            return None
        try:
            v = float(t)
        except ValueError:
            return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(v):
        return None
    bas, haut = BORNES[cle]
    if v < bas or v > haut:
        return None
    if isinstance(bas, int):
        return int(round(v))
    return round(v, 2)


def _date_iso(v):
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    t = str(v or "").strip()[:10]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(t, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def _texte(v, maxi=4000):
    t = str(v).strip() if v is not None else ""
    return t[:maxi] or None


def _moment(v):
    return IMP.normaliser_moment(v) if v not in (None, "") else "matin"


def normaliser_journal(lignes):
    """Relevés au format du tableau de bord (ou du logiciel) -> (relevés propres, nb ignorés).

    Un relevé sans date valide est ignoré ; une valeur hors bornes (poids de 900 kg, note de 14/10, « NaN »)
    est laissée vide plutôt qu'inventée. Un même jour et un même moment en double : le dernier gagne."""
    vus, ignores = {}, 0
    for l in lignes or []:
        if not isinstance(l, dict):
            ignores += 1
            continue
        d = _date_iso(l.get("date"))
        if not d:
            ignores += 1
            continue
        r = {
            "date": d,
            "moment": _moment(l.get("moment")),
            "poids": _nombre(l.get("poids", l.get("poids_kg")), "poids"),
            "jambes_note": _nombre(l.get("jambes_note", l.get("fatigue_jambes")), "jambes_note"),
            "fatigue": _nombre(l.get("fatigue", l.get("fatigue_generale")), "fatigue"),
            "taille_cm": _nombre(l.get("taille_cm", l.get("tour_taille_cm")), "taille_cm"),
            "jambes": _texte(l.get("jambes", l.get("etat_jambes")), 300),
            "note": _texte(l.get("note", l.get("notes"))),
        }
        vus[(d, r["moment"])] = r
    ordre = {m: i for i, m in enumerate(MOMENTS)}
    return sorted(vus.values(), key=lambda r: (r["date"], ordre.get(r["moment"], 9))), ignores


def normaliser_seances(lignes):
    """Séances au format du tableau de bord -> (séances propres, nb ignorées). Date obligatoire."""
    vues, ignores = {}, 0
    for l in lignes or []:
        if not isinstance(l, dict):
            ignores += 1
            continue
        d = _date_iso(l.get("date"))
        if not d:
            ignores += 1
            continue
        s = {
            "date": d,
            "type": _texte(l.get("type"), 200) or "Séance",
            "distance_km": _nombre(l.get("distance_km"), "distance_km"),
            "dplus": _nombre(l.get("dplus"), "dplus"),
            "duree": _texte(l.get("duree"), 80),
            "fc_moy": _nombre(l.get("fc_moy"), "fc_moy"),
            "charge": _nombre(l.get("charge"), "charge"),
            "detail": _texte(l.get("detail")),
        }
        vues[(d, s["type"])] = s
    return sorted(vues.values(), key=lambda s: (s["date"], s["type"])), ignores


def _sorte_de_liste(liste):
    """« journal », « seances » ou None d'après les clés des lignes."""
    cles = set()
    for l in liste[:50]:
        if isinstance(l, dict):
            cles |= set(l)
    if cles & {"poids", "poids_kg", "jambes_note", "fatigue_jambes", "taille_cm"}:
        return "journal"
    if "type" in cles and cles & {"charge", "detail", "distance_km", "dplus"}:
        return "seances"
    return None


def lire_donnees(obj):
    """Contenu JSON déjà lu -> {"journal": [...], "seances": [...]} bruts (non normalisés).

    Accepte : la liste du journal, la liste des séances, un objet {"journal": [...], "seances": [...]}
    (export du logiciel) ou un objet {"rows": [...]} ."""
    res = {"journal": [], "seances": []}
    if isinstance(obj, dict):
        if "journal" in obj or "seances" in obj:
            for cle in ("journal", "seances"):
                if isinstance(obj.get(cle), list):
                    res[cle].extend(obj[cle])
            return res
        if isinstance(obj.get("rows"), list):
            return lire_donnees(obj["rows"])
        obj = [obj]
    if isinstance(obj, list):
        sorte = _sorte_de_liste(obj)
        if sorte:
            res[sorte].extend(obj)
    return res


def _depuis_releve_excel(r):
    """Relevé lu par l'import Excel / CSV -> ligne au format du journal."""
    return {"date": r["date"], "moment": r["moment"], "poids": r.get("poids"), "jambes_note": r.get("fatigue_jambes"),
            "fatigue": r.get("fatigue_generale"), "taille_cm": (r.get("mesures") or {}).get("tour_taille_cm"),
            "jambes": r.get("etat_jambes"), "note": r.get("notes")}


def lire_fichiers(chemins):
    """Lit un ou plusieurs fichiers (journal.json, seances.json, export du logiciel, CSV ou Excel du journal).

    -> {"journal": [...], "seances": [...], "ignores": n, "fichiers": [(nom, sorte, nb)]} (lignes normalisées).
    Lève ErreurSuiviTrail si un fichier est illisible ou ne ressemble à rien de connu."""
    journal, seances, fichiers = [], [], []
    for chemin in chemins:
        p = Path(chemin)
        if not p.is_file():
            raise ErreurSuiviTrail(f"Fichier introuvable : {p.name}")
        if p.stat().st_size > 20 * 1024 * 1024:
            raise ErreurSuiviTrail(f"« {p.name} » est trop gros pour un suivi (plus de 20 Mo).")
        ext = p.suffix.lower()
        if ext in (".csv", ".xlsx", ".txt"):
            try:
                releves, _sans_date, _vides = IMP.analyser_lignes(IMP.lire_fichier(str(p)))
            except Exception as e:
                raise ErreurSuiviTrail(f"« {p.name} » n'a pas pu être lu : {e}") from e
            lignes = [_depuis_releve_excel(r) for r in releves]
            journal.extend(lignes)
            fichiers.append((p.name, "journal", len(lignes)))
            continue
        try:
            obj = json.loads(p.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ErreurSuiviTrail(f"« {p.name} » n'est pas un fichier JSON lisible ({e}).") from e
        d = lire_donnees(obj)
        if not d["journal"] and not d["seances"]:
            raise ErreurSuiviTrail(f"« {p.name} » ne ressemble ni au journal ni aux séances du suivi trail.")
        journal.extend(d["journal"])
        seances.extend(d["seances"])
        sorte = "journal + séances" if d["journal"] and d["seances"] else ("journal" if d["journal"] else "séances")
        fichiers.append((p.name, sorte, len(d["journal"]) + len(d["seances"])))
    j, ij = normaliser_journal(journal)
    s, is_ = normaliser_seances(seances)
    return {"journal": j, "seances": s, "ignores": ij + is_, "fichiers": fichiers}


# ------------------------------------------------------------------
# Calculs du tableau de bord (listes normalisées, sans base)
# ------------------------------------------------------------------

def _d(iso):
    return date.fromisoformat(iso[:10])


def pesees_du_matin(journal):
    """[(date, poids)] des relevés du matin avec un poids, du plus ancien au plus récent."""
    return [(r["date"], r["poids"]) for r in journal if r["moment"] == "matin" and r["poids"] is not None]


def moyennes_glissantes(journal, n=NB_MOYENNE):
    """[(date, moyenne des n dernières pesées du matin jusqu'à ce jour inclus)] — dès la 1re pesée."""
    p = pesees_du_matin(journal)
    res = []
    for i, (d, _v) in enumerate(p):
        fenetre = [v for _d2, v in p[max(0, i - n + 1): i + 1]]
        res.append((d, round(sum(fenetre) / len(fenetre), 2)))
    return res


def reprises_week_end(journal):
    """Pour chaque lundi pesé dont le vendredi précédent l'est aussi : écart lundi − vendredi.

    -> [{"lundi", "vendredi", "poids_lundi", "poids_vendredi", "ecart", "ok"}], du plus ancien au plus récent.
    ok = écart strictement inférieur à +0,5 kg."""
    poids = dict(pesees_du_matin(journal))
    res = []
    for d, v in sorted(poids.items()):
        j = _d(d)
        if j.weekday() != 0:
            continue
        ven = (j - timedelta(days=3)).isoformat()
        if ven in poids:
            ecart = round(v - poids[ven], 2)
            res.append({"lundi": d, "vendredi": ven, "poids_lundi": v, "poids_vendredi": poids[ven],
                        "ecart": ecart, "ok": ecart < SEUIL_REPRISE_KG})
    return res


def mesures_taille(journal):
    """[(date, tour de taille)] dans l'ordre."""
    return [(r["date"], r["taille_cm"]) for r in journal if r["taille_cm"] is not None]


def _texte_seance(s):
    return f"{s.get('type') or ''} {s.get('detail') or ''}".lower()


def est_seance_jambes(s):
    """Séance de salle qui travaille les jambes (squats, presse, fentes…)."""
    t = _texte_seance(s)
    salle = any(m in t for m in ("salle", "muscu", "renfo"))
    jambes = any(m in t for m in ("jambe", "squat", "presse", "fente", "quadri", "ischio", "mollet"))
    return salle and jambes


_MOTS_SORTIE = ("trail", "footing", "fractionn", "course", "sortie", "fartlek", "tapis", "côte", "cote ", "piste",
                "test vma", "vma", "endurance", "ecotrail", "écotrail")


def est_sortie(s):
    """Sortie de course à pied (trail, footing, fractionné, course, tapis…) — pas la salle ni le vélo seul."""
    t = (s.get("type") or "").lower()
    if any(m in t for m in ("salle", "muscu", "renfo")):
        return False
    if ("vélo" in t or "velo" in t) and not any(m in t for m in _MOTS_SORTIE):
        return False
    return any(m in t for m in _MOTS_SORTIE) or bool(s.get("distance_km"))


def ecarts_jambes(seances):
    """Sorties faites moins de 48 h après une séance de jambes en salle (le lendemain).

    -> [{"jambes": date, "sortie": date, "type": type de la sortie}]"""
    res = []
    jambes = [s for s in seances if est_seance_jambes(s)]
    sorties = [s for s in seances if est_sortie(s)]
    for sj in jambes:
        dj = _d(sj["date"])
        for so in sorties:
            ecart = (_d(so["date"]) - dj).days
            if 1 <= ecart < DELAI_JAMBES_JOURS:
                res.append({"jambes": sj["date"], "sortie": so["date"], "type": so["type"]})
    return res


def _fr(v, dec=1):
    return f"{v:.{dec}f}".replace(".", ",")


def _jour(iso):
    j = _d(iso)
    return f"{('lun', 'mar', 'mer', 'jeu', 'ven', 'sam', 'dim')[j.weekday()]}. {j.strftime('%d/%m')}"


def cartes(journal, seances, aujourdhui=None):
    """Chiffres du haut de l'écran (None quand on ne sait pas)."""
    auj = aujourdhui or date.today()
    p = pesees_du_matin(journal)
    moy = moyennes_glissantes(journal)
    rep = reprises_week_end(journal)
    tailles = mesures_taille(journal)
    matins = [r for r in journal if r["moment"] == "matin"]
    dernier = matins[-1] if matins else None
    moy_prec = moy[-8][1] if len(moy) >= 8 else None
    return {
        "dernier_poids": p[-1][1] if p else None, "date_poids": p[-1][0] if p else None,
        "moyenne_7": moy[-1][1] if moy else None, "nb_moyenne": min(len(p), NB_MOYENNE),
        "moyenne_7_semaine_avant": moy_prec,
        "evolution_7": round(moy[-1][1] - moy_prec, 2) if moy and moy_prec is not None else None,
        "plus_bas": min(v for _d2, v in p) if p else None,
        "reprise": rep[-1] if rep else None,
        "jambes": dernier["jambes_note"] if dernier else None, "rpe": dernier["fatigue"] if dernier else None,
        "date_jambes": dernier["date"] if dernier else None,
        "taille": tailles[-1][1] if tailles else None, "date_taille": tailles[-1][0] if tailles else None,
        "taille_precedente": tailles[-2][1] if len(tailles) >= 2 else None,
        "nb_releves": len(journal), "nb_seances": len(seances),
        "charge_7j": sum(s["charge"] or 0 for s in seances if 0 <= (auj - _d(s["date"])).days < 7),
        "seances_7j": sum(1 for s in seances if 0 <= (auj - _d(s["date"])).days < 7),
    }


def voyants(journal, seances, aujourdhui=None):
    """Les 5 règles de récupération -> [{"cle", "titre", "niveau", "texte"}] (niveau : vert, orange, rouge, gris)."""
    auj = aujourdhui or date.today()
    auj_iso = auj.isoformat()
    res = []

    # 1. Intensité seulement si jambes ≤ 3/10
    matins = [r for r in journal if r["moment"] == "matin" and r["jambes_note"] is not None]
    if not matins:
        res.append({"cle": "intensite", "titre": "Intensité", "niveau": "gris",
                    "texte": "Aucune note des jambes : envoie ton relevé du matin."})
    else:
        r = matins[-1]
        n = r["jambes_note"]
        quand = "ce matin" if r["date"] == auj_iso else f"le {_jour(r['date'])}"
        if n <= SEUIL_INTENSITE:
            niv, txt = "vert", f"Jambes {n}/10 {quand} : intensité possible (fractionné, côtes, tempo)."
        elif n <= 5:
            niv, txt = "orange", f"Jambes {n}/10 {quand} : pas d'intensité, sortie facile seulement."
        else:
            niv, txt = "rouge", f"Jambes {n}/10 {quand} : repos ou activité très légère."
        if r["date"] != auj_iso and (auj - _d(r["date"])).days >= 1:
            niv = "gris" if niv == "vert" else niv
            txt += " Pas encore de relevé aujourd'hui."
        res.append({"cle": "intensite", "titre": "Intensité", "niveau": niv, "texte": txt})

    # 2 et 3. Séance de jambes : pas la veille d'une sortie, 48 h avant la sortie suivante
    jambes = [s for s in seances if est_seance_jambes(s) and _d(s["date"]) <= auj]
    if not jambes:
        res.append({"cle": "jambes_48h", "titre": "Jambes en salle et sorties", "niveau": "vert",
                    "texte": "Aucune séance de jambes en salle récente : rien ne bloque une sortie."})
    else:
        der = jambes[-1]
        prochaine = _d(der["date"]) + timedelta(days=DELAI_JAMBES_JOURS)
        if auj < prochaine:
            res.append({"cle": "jambes_48h", "titre": "Jambes en salle et sorties", "niveau": "rouge",
                        "texte": f"Séance de jambes le {_jour(der['date'])} : pas de sortie avant le "
                                 f"{_jour(prochaine.isoformat())} (48 h)."})
        else:
            res.append({"cle": "jambes_48h", "titre": "Jambes en salle et sorties", "niveau": "vert",
                        "texte": f"Dernière séance de jambes le {_jour(der['date'])} : les 48 h sont passées. "
                                 "Pas de jambes en salle la veille d'une sortie."})
    ecarts = [e for e in ecarts_jambes(seances) if (auj - _d(e["sortie"])).days < 28]
    if ecarts:
        e = ecarts[-1]
        res[-1]["texte"] += (f" Écart sur les 4 dernières semaines : sortie le {_jour(e['sortie'])}, "
                             f"au lendemain des jambes du {_jour(e['jambes'])}.")
        if res[-1]["niveau"] == "vert":
            res[-1]["niveau"] = "orange"

    # 4. Reprise du week-end < +0,5 kg
    rep = reprises_week_end(journal)
    if not rep:
        res.append({"cle": "week_end", "titre": "Reprise du week-end", "niveau": "gris",
                    "texte": "Il faut une pesée le vendredi et le lundi matin pour la calculer."})
    else:
        r = rep[-1]
        signe = "+" if r["ecart"] > 0 else ("−" if r["ecart"] < 0 else "±")
        txt = (f"Lundi {_jour(r['lundi'])[5:]} : {signe}{_fr(abs(r['ecart']))} kg par rapport au vendredi "
               f"({_fr(r['poids_vendredi'])} → {_fr(r['poids_lundi'])} kg)")
        res.append({"cle": "week_end", "titre": "Reprise du week-end", "niveau": "vert" if r["ok"] else "orange",
                    "texte": txt + (" : objectif tenu (moins de +0,5 kg)." if r["ok"] else
                                    " : au-dessus de +0,5 kg. Après une course, regarde plutôt la pesée du mercredi.")})

    # 5. Tour de taille le jeudi
    tailles = mesures_taille(journal)
    lundi = auj - timedelta(days=auj.weekday())
    cette_semaine = [t for t in tailles if _d(t[0]) >= lundi]
    if cette_semaine:
        d, v = cette_semaine[-1]
        res.append({"cle": "taille", "titre": "Tour de taille", "niveau": "vert",
                    "texte": f"Mesuré cette semaine : {_fr(v)} cm (le {_jour(d)})."})
    elif auj.weekday() == JOUR_TAILLE:
        res.append({"cle": "taille", "titre": "Tour de taille", "niveau": "orange",
                    "texte": "C'est jeudi : mesure ton tour de taille ce matin, au nombril, à jeun."})
    elif auj.weekday() > JOUR_TAILLE:
        der = f" Dernier : {_fr(tailles[-1][1])} cm le {_jour(tailles[-1][0])}." if tailles else ""
        res.append({"cle": "taille", "titre": "Tour de taille", "niveau": "orange",
                    "texte": "Pas de tour de taille jeudi cette semaine." + der})
    else:
        der = f"Dernier : {_fr(tailles[-1][1])} cm le {_jour(tailles[-1][0])}. " if tailles else ""
        jeudi = lundi + timedelta(days=JOUR_TAILLE)
        res.append({"cle": "taille", "titre": "Tour de taille", "niveau": "gris",
                    "texte": f"{der}Prochaine mesure : jeudi {jeudi.strftime('%d/%m')}."})
    return res


# ------------------------------------------------------------------
# Base : lecture, import, export
# ------------------------------------------------------------------

def _separer_jambes(notes):
    """« Jambes : X — reste » (forme écrite à l'import) -> (X, reste)."""
    if not notes:
        return None, None
    morceaux = notes.split(SEPARATEUR_NOTE)
    jambes = None
    reste = []
    for m in morceaux:
        if m.startswith("Jambes : ") and jambes is None:
            jambes = m[len("Jambes : "):].strip() or None
        else:
            reste.append(m)
    return jambes, SEPARATEUR_NOTE.join(reste) or None


def journal_de(athlete_id):
    """Relevés de l'athlète (suivi_corporel) au format du journal, normalisés."""
    from noyau.donnees import base
    lignes = base.lire_tous(
        "SELECT date, COALESCE(moment, 'matin'), poids_kg, fatigue_jambes, fatigue_generale, tour_taille_cm, "
        "etat_jambes, notes FROM suivi_corporel WHERE athlete_id=? ORDER BY date, id", (athlete_id,))
    brut = []
    for d, m, p, fj, fg, tt, etat, notes in lignes:
        jambes_txt, reste = _separer_jambes(notes)
        brut.append({"date": d, "moment": m, "poids": p, "jambes_note": fj, "fatigue": fg, "taille_cm": tt,
                     "jambes": jambes_txt or etat, "note": reste})
    return normaliser_journal(brut)[0]


def seances_de(athlete_id):
    from noyau.donnees import base
    lignes = base.lire_tous(
        "SELECT date, type, distance_km, dplus, duree, fc_moy, charge, detail FROM suivi_trail_seances "
        "WHERE athlete_id=? ORDER BY date, id", (athlete_id,))
    cols = ("date", "type", "distance_km", "dplus", "duree", "fc_moy", "charge", "detail")
    return normaliser_seances([dict(zip(cols, l)) for l in lignes])[0]


def releves_pour_import(journal):
    """Journal normalisé -> relevés au format de l'import « Poids & récupération »."""
    res = []
    for r in journal:
        etat, garde = IMP._etat_jambes(r["jambes"]) if r["jambes"] else (None, "")
        morceaux = []
        if garde:
            morceaux.append(f"Jambes : {garde}")
        if r["note"]:
            morceaux.append(r["note"])
        res.append({"date": r["date"], "moment": r["moment"], "poids": r["poids"], "etat_jambes": etat,
                    "fatigue_jambes": r["jambes_note"], "fatigue_generale": r["fatigue"],
                    "notes": SEPARATEUR_NOTE.join(morceaux) or None,
                    "mesures": {"tour_taille_cm": r["taille_cm"]} if r["taille_cm"] is not None else {}})
    return res


def importer_seances(athlete_id, seances, source="Suivi Claude"):
    """Ajoute ou met à jour (même date, même type). -> (ajoutées, mises à jour, inchangées)."""
    from noyau.donnees import base
    cols = ("distance_km", "dplus", "duree", "fc_moy", "charge", "detail")
    aj = maj = inch = 0
    maintenant = datetime.now().isoformat(timespec="seconds")
    with base.transaction() as cur:
        for s in seances:
            ex = base.lire_un(
                "SELECT id, distance_km, dplus, duree, fc_moy, charge, detail FROM suivi_trail_seances "
                "WHERE athlete_id=? AND date=? AND type=? ORDER BY id LIMIT 1",
                (athlete_id, s["date"], s["type"]), cur)
            if ex is None:
                base.inserer("suivi_trail_seances", {"athlete_id": athlete_id, "date": s["date"], "type": s["type"],
                                                     **{c: s[c] for c in cols}, "source": source,
                                                     "importe_le": maintenant}, cur)
                aj += 1
                continue
            changes = {c: s[c] for c, ancien in zip(cols, ex[1:]) if s[c] is not None and s[c] != ancien}
            if changes:
                base.ecrire(f"UPDATE suivi_trail_seances SET {', '.join(f'{c}=?' for c in changes)}, importe_le=? "
                            "WHERE id=?", (*changes.values(), maintenant, ex[0]), cur)
                maj += 1
            else:
                inch += 1
    return aj, maj, inch


def importer(athlete_id, donnees):
    """Écrit un suivi lu par lire_fichiers(). -> compte rendu {releves: (aj, comp, inch), seances: (aj, maj, inch)}."""
    if athlete_id is None:
        raise ErreurSuiviTrail("Choisis d'abord l'athlète.")
    rel = IMP.importer_releves(athlete_id, releves_pour_import(donnees.get("journal", []))) \
        if donnees.get("journal") else (0, 0, 0)
    sea = importer_seances(athlete_id, donnees.get("seances", [])) if donnees.get("seances") else (0, 0, 0)
    return {"releves": rel, "seances": sea, "ignores": donnees.get("ignores", 0)}


def texte_compte_rendu(cr):
    ra, rc, ri = cr["releves"]
    sa, sm, si = cr["seances"]
    lignes = [f"Relevés : {ra} ajouté(s), {rc} complété(s), {ri} déjà à jour.",
              f"Séances : {sa} ajoutée(s), {sm} mise(s) à jour, {si} déjà à jour."]
    if cr.get("ignores"):
        lignes.append(f"{cr['ignores']} ligne(s) sans date valide ignorée(s).")
    return "\n".join(lignes)


def au_format_tableau(journal, seances):
    """Listes normalisées -> (journal.json, seances.json) exactement au format du tableau de bord."""
    j = []
    for r in journal:
        ligne = {"id": f"{r['date']}-{_ID_MOMENT.get(r['moment'], 'matin')}", "date": r["date"], "moment": r["moment"],
                 "poids": r["poids"], "jambes": r["jambes"], "jambes_note": r["jambes_note"], "fatigue": r["fatigue"]}
        if r["taille_cm"] is not None:
            ligne["taille_cm"] = r["taille_cm"]
        ligne["note"] = r["note"]
        j.append(ligne)
    s = [{k: x[k] for k in ("date", "type", "distance_km", "dplus", "duree", "fc_moy", "charge", "detail")}
         for x in seances]
    return j, s


def exporter(athlete_id, dossier):
    """Écrit journal.json et seances.json dans `dossier`. -> (chemin journal, chemin séances)."""
    j, s = au_format_tableau(journal_de(athlete_id), seances_de(athlete_id))
    d = Path(dossier)
    d.mkdir(parents=True, exist_ok=True)
    pj, ps = d / "journal.json", d / "seances.json"
    pj.write_text(json.dumps(j, ensure_ascii=False, indent=1), encoding="utf-8")
    ps.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    return pj, ps

