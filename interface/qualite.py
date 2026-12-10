"""
Contrôle qualité — module commun du socle (version Python, pour les logiciels
en Python/PySide6 comme Trail Master Hub Pro). Même fonctionnement que qualite.js :

  1. Banc d'essai   — cas de référence relancés à chaque version ; un seul
                      échec bloque la fabrication des installateurs.
  2. Garde-fous     — valeurs hors limites signalées pendant l'utilisation.
  3. Double calcul  — deux méthodes indépendantes comparées.
  4. Fiabilité      — sources déclarées (vérifié / source / IA / à confirmer).
  5. Fraîcheur      — date de dernière vérification de chaque source.
  6. Signaler       — rapport d'erreur prêt à coller dans Claude ou à envoyer sur GitHub.

Ce fichier ne dépend de rien (pas de Qt) : l'écran est dans qualite_ecran.py.
"""

import json
import math
import sys
import time
import traceback
from datetime import date, datetime

SOCLE_QUALITE_VERSION = "1.0.0"
MAX_JOURNAL = 200

CONF = {
    "logiciel": "Logiciel",
    "version": "",
    "depot": "",
    "sources": [],
    "exemple_erreur": "",
}
_CAS = []
ALERTES = []
ERREURS = []
DERNIER_RAPPORT = None
_ECOUTEURS = []          # fonctions appelées à chaque alerte (affichage dans l'appli)


def config(**reglages):
    CONF.update(reglages)


def _maintenant():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _fr(n, d=3):
    if not isinstance(n, (int, float)) or not math.isfinite(n):
        return str(n)
    texte = f"{n:,.{d}f}".replace(",", " ").replace(".", ",")
    return texte.rstrip("0").rstrip(",") if "," in texte else texte


def _nombre(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


# =====================================================================
# 1. BANC D'ESSAI
# =====================================================================

class EchecControle(Exception):
    pass


class Testeur:
    def __init__(self, nom):
        self.nom = nom
        self.controles = 0
        self.notes = []

    def vrai(self, condition, message="condition fausse"):
        self.controles += 1
        if not condition:
            raise EchecControle(message)

    def egal(self, valeur, attendu, libelle="valeur"):
        self.controles += 1
        if valeur != attendu:
            raise EchecControle(f"{libelle} : obtenu {valeur!r}, attendu {attendu!r}")

    def proche(self, valeur, attendu, tol_rel=0.01, libelle="valeur", tol_abs=1e-9):
        self.controles += 1
        if not _nombre(valeur):
            raise EchecControle(f"{libelle} : pas un nombre ({valeur!r})")
        ecart = abs(valeur - attendu)
        if ecart > max(abs(attendu) * tol_rel, tol_abs):
            pct = f"{_fr(ecart / abs(attendu) * 100, 2)} %" if attendu else _fr(ecart, 4)
            raise EchecControle(f"{libelle} : obtenu {_fr(valeur, 4)}, attendu {_fr(attendu, 4)} "
                                f"(écart {pct}, toléré {_fr(tol_rel * 100, 2)} %)")

    def entre(self, valeur, mini, maxi, libelle="valeur"):
        self.controles += 1
        if not _nombre(valeur) or not mini <= valeur <= maxi:
            raise EchecControle(f"{libelle} : {_fr(valeur, 4)} hors de [{_fr(mini)} ; {_fr(maxi)}]")

    def note(self, texte):
        self.notes.append(str(texte))


def cas(nom, groupe="Général", etat=False):
    """Décorateur : @qualite.cas("Nom lisible", groupe="A. Formules")"""
    def enregistrer(fonction):
        _CAS.append({"nom": nom, "fn": fonction, "groupe": groupe, "etat": etat})
        return fonction
    return enregistrer


def lancer(complet=False):
    global DERNIER_RAPPORT
    debut = time.time()
    resultats = []
    for c in _CAS:
        if c["etat"] and not complet:
            resultats.append({"nom": c["nom"], "groupe": c["groupe"], "statut": "ignore",
                              "message": "lancé seulement par le banc complet"})
            continue
        t = Testeur(c["nom"])
        t0 = time.time()
        try:
            c["fn"](t)
            resultats.append({"nom": c["nom"], "groupe": c["groupe"], "statut": "ok",
                              "controles": t.controles, "notes": t.notes,
                              "ms": round((time.time() - t0) * 1000)})
        except EchecControle as e:
            resultats.append({"nom": c["nom"], "groupe": c["groupe"], "statut": "echec",
                              "controles": t.controles, "message": str(e)})
        except Exception as e:  # erreur du programme lui-même
            resultats.append({"nom": c["nom"], "groupe": c["groupe"], "statut": "echec",
                              "controles": t.controles, "message": f"Erreur du programme : {e}",
                              "pile": "".join(traceback.format_exception(e)[-3:])})
    joues = [r for r in resultats if r["statut"] != "ignore"]
    rapport = {
        "logiciel": CONF["logiciel"], "version": CONF["version"], "socleQualite": SOCLE_QUALITE_VERSION,
        "date": _maintenant(), "duree_ms": round((time.time() - debut) * 1000), "complet": complet,
        "total": len(joues),
        "reussis": sum(1 for r in joues if r["statut"] == "ok"),
        "echecs": sum(1 for r in joues if r["statut"] == "echec"),
        "controles": sum(r.get("controles", 0) for r in resultats),
        "resultats": resultats,
    }
    rapport["ok"] = rapport["echecs"] == 0 and rapport["total"] > 0
    DERNIER_RAPPORT = rapport
    return rapport


def texte_rapport(rapport=None):
    r = rapport or DERNIER_RAPPORT
    if not r:
        return "Banc d’essai pas encore lancé."
    lignes = [f"Banc d’essai — {r['logiciel']} {r['version']} — {r['date']}",
              f"{'RÉUSSI' if r['ok'] else 'ÉCHEC'} : {r['reussis']}/{r['total']} cas, "
              f"{r['controles']} contrôles, {r['duree_ms']} ms"]
    groupe = None
    for x in r["resultats"]:
        if x["groupe"] != groupe:
            groupe = x["groupe"]
            lignes += ["", f"[{groupe}]"]
        signe = {"ok": "  ✔ ", "echec": "  ✘ "}.get(x["statut"], "  – ")
        suite = f" ({x['controles']} contrôles)" if x["statut"] == "ok" else (f" — {x['message']}" if x.get("message") else "")
        lignes.append(signe + x["nom"] + suite)
        if x.get("pile"):
            lignes.append("      " + x["pile"].strip().replace("\n", "\n      "))
    return "\n".join(lignes)


# =====================================================================
# 2. GARDE-FOUS et 3. DOUBLE CALCUL
# =====================================================================

def ecouter_alertes(fonction):
    """L'interface s'abonne pour afficher les alertes (notification discrète)."""
    _ECOUTEURS.append(fonction)


def alerte(message, details=""):
    a = {"date": _maintenant(), "message": str(message), "details": str(details or "")}
    if ALERTES and ALERTES[-1]["message"] == a["message"]:
        return a
    ALERTES.append(a)
    del ALERTES[:-MAX_JOURNAL]
    for f in list(_ECOUTEURS):
        try:
            f(a)
        except Exception:
            pass
    if not _ECOUTEURS:
        print("[Qualité] " + a["message"], file=sys.stderr)
    return a


def borne(valeur, mini=None, maxi=None, libelle="Valeur", unite=""):
    u = f" {unite}" if unite else ""
    if valeur is None:
        return valeur
    if not _nombre(valeur):
        alerte(f"{libelle} : calcul impossible ({valeur!r}).")
    elif mini is not None and valeur < mini:
        alerte(f"{libelle} = {_fr(valeur)}{u} : en dessous du minimum plausible ({_fr(mini)}{u}).")
    elif maxi is not None and valeur > maxi:
        alerte(f"{libelle} = {_fr(valeur)}{u} : au-dessus du maximum plausible ({_fr(maxi)}{u}).")
    return valeur


def double_calcul(libelle, a, b, tol_rel=0.02):
    if not _nombre(a) or not _nombre(b):
        alerte(f"{libelle} : un des deux calculs est impossible.")
        return False
    ref = max(abs(a), abs(b))
    if ref > 1e-9 and abs(a - b) / ref > tol_rel:
        alerte(f"{libelle} : les deux méthodes ne donnent pas le même résultat ({_fr(a)} contre {_fr(b)}, "
               f"écart {_fr(abs(a - b) / ref * 100, 1)} %). Vérifie avant d’utiliser ce chiffre.")
        return False
    return True


def surveiller(module, nom_fonction, controle):
    """Ajoute un contrôle après une fonction existante, sans toucher à son code.
    Remplace aussi la fonction dans les modules qui l'avaient déjà importée."""
    origine = getattr(module, nom_fonction, None)
    if not callable(origine) or getattr(origine, "_qualite", False):
        return False

    def enveloppe(*args, **kwargs):
        resultat = origine(*args, **kwargs)
        try:
            controle(resultat, args, kwargs)
        except Exception as e:
            alerte(f"Contrôle de {nom_fonction} impossible : {e}")
        return resultat

    enveloppe._qualite = True
    enveloppe.origine = origine
    enveloppe.__name__ = origine.__name__
    enveloppe.__doc__ = origine.__doc__
    for m in list(sys.modules.values()):
        try:
            if getattr(m, nom_fonction, None) is origine:
                setattr(m, nom_fonction, enveloppe)
        except Exception:
            pass
    return True


def brut(fonction):
    """La fonction d'origine, sans garde-fou (pour le banc d'essai)."""
    return getattr(fonction, "origine", fonction)


# =====================================================================
# 4 & 5. SOURCES ET FRAÎCHEUR
# =====================================================================

BADGES = {
    "verifie": ("✅", "Vérifié"),
    "source": ("📚", "Source"),
    "ia": ("🤖", "Estimation IA"),
    "a-confirmer": ("⚠️", "À confirmer"),
}


def fraicheur(source, aujourdhui=None):
    if not source.get("verifie_le"):
        return {"etat": "inconnu", "jours": None}
    jours = ((aujourdhui or date.today()) - date.fromisoformat(source["verifie_le"])).days
    maxi = source.get("revoir_apres", 365)
    return {"etat": "a-revoir" if jours > maxi else "ok", "jours": jours, "max": maxi}


def sources_a_revoir():
    return [s for s in CONF["sources"] if fraicheur(s)["etat"] != "ok"]


# =====================================================================
# 6. ERREURS ET SIGNALEMENT
# =====================================================================

def noter_erreur(message, ou=""):
    ERREURS.append({"date": _maintenant(), "message": str(message)[:500], "ou": str(ou)[:300]})
    del ERREURS[:-MAX_JOURNAL]


def installer_capture_erreurs():
    """Note les erreurs non rattrapées (sans changer le comportement habituel)."""
    precedent = sys.excepthook

    def crochet(type_, valeur, pile):
        try:
            derniere = traceback.extract_tb(pile)[-1] if pile else None
            noter_erreur(f"{type_.__name__} : {valeur}",
                         f"{derniere.filename.split('/')[-1]}:{derniere.lineno}" if derniere else "")
        except Exception:
            pass
        precedent(type_, valeur, pile)

    sys.excepthook = crochet


def texte_signalement(description=""):
    import platform
    l = [f"## {CONF['logiciel']} {CONF['version']}", "", "**Ce qui ne va pas :**",
         description.strip() or "(à décrire : écran, valeurs saisies, résultat obtenu, résultat attendu)", "",
         f"**Ordinateur :** {platform.system()} {platform.release()} — Python {platform.python_version()}",
         f"**Date :** {_maintenant()}"]
    r = DERNIER_RAPPORT
    if r:
        l.append(f"**Banc d’essai :** {'réussi' if r['ok'] else 'ÉCHEC'} ({r['reussis']}/{r['total']})")
    if ALERTES:
        l += ["", "**Dernières alertes :**"] + [f"- {a['date']} — {a['message']}" for a in ALERTES[-8:]]
    if ERREURS:
        l += ["", "**Dernières erreurs du programme :**"] + [
            f"- {e['date']} — {e['message']}" + (f" ({e['ou']})" if e["ou"] else "") for e in ERREURS[-8:]]
    return "\n".join(l)


def url_signalement(description=""):
    from urllib.parse import quote
    if not CONF["depot"]:
        return ""
    corps = texte_signalement(description)
    if len(corps) > 6000:
        corps = corps[:6000] + "\n…"
    titre = f"Erreur signalée — {CONF['logiciel']} {CONF['version']}"
    return (f"https://github.com/{CONF['depot']}/issues/new?labels={quote('erreur signalée')}"
            f"&title={quote(titre)}&body={quote(corps)}")


def ecrire_rapport_json(chemin, rapport=None):
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(rapport or DERNIER_RAPPORT, f, ensure_ascii=False, indent=2)
