"""
Modules activables de Trail Master Hub Pro (étape 2.3, bloc 6 du Master Plan).

Chaque espace (Coureur, Club, Organisation, Analyse) est fait de modules
qu'on allume ou qu'on éteint dans Réglages > Modules : un coureur seul ne
voit pas le Club, un organisateur peut masquer ce qui ne lui sert pas.
Éteindre un module ne supprime aucune donnée : ses écrans disparaissent
du menu et de la palette de commandes, et reviennent quand on le rallume.

Ce registre est la seule liste des modules : le menu, la palette, les
Réglages et la page Claude la lisent. Ajouter un futur module = ajouter
une entrée ici (avec `disponible=False` tant qu'il n'est pas construit).
"""

from dataclasses import dataclass, field

from data.database import obtenir_parametre, definir_parametre
from noyau.outils.evenements import emettre, MODULES_MODIFIES

ESPACES = ("Noyau", "Coureur", "Club", "Organisation", "Analyse")


@dataclass(frozen=True)
class Module:
    code: str
    nom: str
    espace: str
    description: str
    ecrans: tuple = ()              # méthodes du menu principal (ouvrir_…) qui lui appartiennent
    obligatoire: bool = False       # ne peut pas être éteint
    disponible: bool = True         # False : prévu au Master Plan, pas encore construit
    etape: str = ""                 # étape du Master Plan où il arrive (si pas encore disponible)
    blocs: tuple = field(default=())  # numéros des blocs du Master Plan
    actif_par_defaut: bool = True


MODULES = (
    Module("noyau", "Noyau", "Noyau",
           "Personnes, profils coureurs, imports et synchro, réglages, sauvegardes.",
           ("ouvrir_athletes", "ouvrir_personnes", "ouvrir_reglages", "ouvrir_import_et_synchro",
            "ouvrir_mise_en_service"),
           obligatoire=True, blocs=(1, 2, 3, 7, 9)),
    Module("serveur", "Serveur et comptes", "Noyau",
           "Une seule base pour le bureau, les entraîneurs et les bénévoles (sur le NAS) : comptes et rôles par "
           "association ou par événement, pages téléphone (chrono, appel, mon poste), journal des accès, "
           "consentements ; ou brancher ce logiciel sur le serveur du club.",
           ("ouvrir_serveur",), blocs=(5, 8), actif_par_defaut=False),
    Module("entrainement", "Entraînement", "Coureur",
           "Aujourd'hui, fil d'activité, tableau de bord, journal, sorties, plans, renforcement, "
           "analyses, performance trail, bilans.",
           ("ouvrir_aujourdhui", "ouvrir_fil_activite", "ouvrir_tableau_de_bord", "ouvrir_journal",
            "ouvrir_historique_activites", "ouvrir_planification", "ouvrir_renforcement",
            "ouvrir_analyses_et_forme", "ouvrir_performance_trail", "ouvrir_bilans_objectifs", "ouvrir_duel", "ouvrir_survol_3d"),
           obligatoire=True, blocs=(10,)),
    Module("suivi", "Récupération, santé et matériel", "Coureur",
           "Poids, IMC, sommeil, blessures, carte du corps, soins, matériel, nutrition du quotidien, zones, objectifs.",
           ("ouvrir_suivi",), blocs=(11, 13)),
    Module("courses", "Courses et stratégie", "Coureur",
           "Courses à venir, résultats, roadbook, matériel obligatoire d'une course.",
           ("ouvrir_courses_calendrier", "ouvrir_resultats_courses", "ouvrir_materiel_course", "ouvrir_jour_de_course"),
           blocs=(15,)),
    Module("parcours", "Cartes, traces et photos", "Coureur",
           "Bibliothèque de traces GPX, cartes, création de parcours, photos des sorties.",
           ("ouvrir_cartes_et_traces", "ouvrir_photos"), blocs=(16,)),
    Module("direct", "Suivi en direct", "Coureur",
           "Ta position en direct par téléphone sur le Wi-Fi de la maison (premier pas vers Trail Live).",
           ("ouvrir_suivi_direct",)),
    Module("livetrack_coach", "LiveTrack coach", "Coureur",
           "Suivre en direct, avec le lien Garmin LiveTrack, la sortie de ses coureurs : fiches coureurs, liens collés "
           "et affichés dans l'appli, historique des suivis, sortie rattachée (analyse automatique), message "
           "à envoyer au coureur et test de configuration. Ne lit pas les données de la page LiveTrack.",
           ("ouvrir_livetrack_coach",)),
    Module("defis_famille", "Défis en famille", "Coureur",
           "Des kilomètres ou des sorties à faire ensemble sur une période, la part de chacun (sorties enregistrées "
           "ou notées à la main pour les enfants), badges et grand affichage simple.",
           ("ouvrir_defis_famille",)),
    Module("connecteurs", "Connecteurs Claude", "Coureur",
           "Ce que Claude rapporte de tes connecteurs chaque matin, par un dossier Google Drive partagé : sorties "
           "Strava et Garmin, récupération, records, usure des chaussures, charge de la semaine, agenda (journées "
           "chargées), courses trouvées dans tes mails, parcours AllTrails, sécurité des trajets (TrailSync) ; et en "
           "retour, tes demandes : séance sur la montre, événement d'agenda, playlist Spotify.",
           ("ouvrir_connecteurs",)),
    Module("nutrition", "Alimentation", "Coureur",
           "Produits de course et Nutri-Score, fait maison (barres, gels, boissons), comparatif, tolérances "
           "et besoins par heure, fiches aliments.",
           ("ouvrir_alimentation",), blocs=(12,)),
    Module("calendrier", "Calendrier des courses", "Coureur",
           "Compétitions de stade, hors stade, cross, trail, montagne, ultra-trail en PACA, Occitanie et "
           "Auvergne-Rhône-Alpes : flux .ics relus tout seuls, tableaux collés depuis les calendriers en ligne, "
           "imports ; une course s'ajoute à tes courses à venir ou à l'agenda du club.",
           ("ouvrir_calendrier_competitions",)),
    Module("annuaire", "Annuaire trail", "Coureur",
           "Clubs d'athlétisme et de trail, écoles et sections trail, organisateurs, magasins et marques (base "
           "PACA livrée, à compléter) ; marques et magasins proposés dans ton matériel.",
           ("ouvrir_annuaire",)),
    Module("bibliotheque", "Bibliothèque trail", "Coureur",
           "Livres et documents de référence (entraînement, VMA, charge, récupération, nutrition, renforcement, "
           "blessures, mental, récits, organisation de courses), rattachés aux écrans du logiciel ; à lire, lus.",
           ("ouvrir_bibliotheque",)),
    Module("meteo", "Météo", "Coureur", "Prévisions pour tes sorties (connexion Internet nécessaire).",
           ("ouvrir_meteo",)),
    Module("fractionne", "Fractionné", "Coureur",
           "Court ou long, à plat ou en côte : cibles depuis ta VMA, minuteur à bips, envoi à la montre, "
           "fractionnés faits choisis dans le suivi d'une sortie, analyse et progression.",
           ("ouvrir_fractionne",), blocs=(14,)),
    Module("club", "Gestion du club", "Club",
           "Adhérents et licences FFA par saison, catégories, dossiers, cotisations et reçus, groupes, "
           "import HelloAsso ou SI-FFA.",
           ("ouvrir_club",), etape="4", blocs=(17, 18, 19), actif_par_defaut=False),
    Module("kids", "Kids", "Club",
           "École d'athlé : groupes par catégorie, carnet de progression, badges, espace parents.",
           disponible=False, etape="7", blocs=(20,), actif_par_defaut=False),
    Module("organisation", "Organisation de courses", "Organisation",
           "Ton événement : épreuves, tarifs, inscriptions contrôlées selon la réglementation FFA (âge et distance, "
           "licence ou Pass Prévention Santé, mineurs), import Njuko ou CSV, dossards et retrait, chrono et classements, "
           "démarches et rétroplanning (déclarations, autorisations, secours), bénévoles, ravitaillements, matériel, "
           "partenaires et budget, tableau de bord.",
           ("ouvrir_organisation",), etape="4", blocs=(21, 22, 23, 24, 26, 27), actif_par_defaut=False),
    Module("trail_live", "Trail Live et jour de course", "Organisation",
           "Tableau de commandement du PC course, points de contrôle, incidents (aussi sans réseau), bénévoles à "
           "leur poste, page publique de suivi pour les proches, positions importées d'un traceur. Dans la fenêtre "
           "Organisation (onglet Jour de course) ; les téléphones passent par le serveur.",
           (), blocs=(25, 26, 27), actif_par_defaut=True),
    Module("photos_dossard", "Photos par dossard", "Organisation",
           "Photos d'une course retrouvées par numéro de dossard (lu sur l'ordinateur, sans Internet), droit à l'image "
           "respecté, page publique par dossard et code, zip par coureur, e-mail, photos sur le profil du licencié. "
           "Dans la fenêtre Organisation (onglet Photos) ; les téléphones des bénévoles envoient par le serveur.",
           (), blocs=(28,), actif_par_defaut=True),
    Module("actualites", "Actualités du trail", "Coureur",
           "Les nouvelles du trail en France et dans le monde (flux RSS des sites : titre, date, extrait et lien), "
           "coureurs connus français et étrangers avec leur palmarès vérifié, coureurs suivis.",
           ("ouvrir_actualites",), actif_par_defaut=True),
    Module("analyse", "Analyse transversale", "Analyse",
           "Prévu ou réel de tes courses (avec correction des estimations), bilans du club saison par saison, "
           "bilans des événements et comparaison des éditions.",
           ("ouvrir_analyse",), blocs=(29, 30), actif_par_defaut=True),
)

PAR_CODE = {m.code: m for m in MODULES}
_PAR_ECRAN = {e: m.code for m in MODULES for e in m.ecrans}


def _cle(code):
    return f"module_{code}"


def module(code):
    return PAR_CODE[code]


def est_actif(code):
    """Un module obligatoire est toujours actif ; un module pas encore construit, jamais."""
    m = PAR_CODE.get(code)
    if m is None:
        return False
    if m.obligatoire:
        return True
    if not m.disponible:
        return False
    valeur = obtenir_parametre(_cle(code))
    if valeur is None:
        return m.actif_par_defaut
    return valeur == "1"


def definir_actif(code, actif):
    m = PAR_CODE.get(code)
    if m is None:
        raise ValueError(f"Module inconnu : {code}")
    if m.obligatoire and not actif:
        raise ValueError(f"Le module « {m.nom} » ne peut pas être éteint.")
    if not m.disponible:
        raise ValueError(f"Le module « {m.nom} » arrive à l'étape {m.etape} : il n'est pas encore disponible.")
    definir_parametre(_cle(code), "1" if actif else "0")
    emettre(MODULES_MODIFIES, code=code, actif=bool(actif))


def module_de_l_ecran(nom_methode):
    """Code du module d'un écran du menu (méthode ouvrir_…), ou None s'il n'est rattaché à rien."""
    return _PAR_ECRAN.get(nom_methode)


def ecran_visible(nom_methode):
    """Un écran rattaché à aucun module reste toujours visible."""
    code = module_de_l_ecran(nom_methode)
    return code is None or est_actif(code)


def actifs():
    return [m.code for m in MODULES if est_actif(m.code)]


def par_espace():
    """[(espace, [modules])] dans l'ordre d'ESPACES."""
    return [(e, [m for m in MODULES if m.espace == e]) for e in ESPACES]
