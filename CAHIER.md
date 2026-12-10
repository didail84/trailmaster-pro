# Fiche projet — Trail Master Hub Pro

Suite **Trail** (couleur d'accent du thème « Trail » : orange #E8590C).
Dépôt : `didail84/trailmaster-pro` · licence MIT · version actuelle : voir `VERSION`.

## Ce qu'est le logiciel

TrailMaster Pro est devenu **Trail Master Hub Pro** : un seul logiciel modulaire, un noyau
de données commun et des espaces qu'on allume ou éteint dans Réglages (plan « Master Plan
Trail Hub », validé par Didier le 4 novembre 2026 : les 30 blocs gardés, appli de bureau
PySide6, même dépôt, licence MIT).

| Espace | Contenu |
|---|---|
| Noyau | Personnes et rôles, identifiants universels, migrations numérotées, modules activables, passeport coureur, imports (Garmin, Strava, FIT, GPX, USB), sauvegarde, mode serveur NAS, IA (règles hors ligne par défaut, Gemini/Claude en option) |
| Coureur | Aujourd'hui et Prêt à courir, sorties, calendrier, analyses, VMA/VO2max, récupération et santé, nutrition, matériel et alerte chaussures, fractionné, stratégie de course (roadbook, 3 scénarios, sacs, bracelet), parcours, jour de course, duel, Survol 3D, défis en famille, connecteurs Claude |
| Club | Adhérents, licences FFA, cotisations, agenda et présences, profils des licenciés, entraîneurs, Kids |
| Organisation | Événement, inscriptions, dossards, logistique, chrono, jour de course (PC course, incidents, Trail Live), photos par dossard |
| Analyse | Prévu ou réel, bilans du club et des événements, actualités du trail |
| Outils | Comptoir Outdoor intégré, annuaire, bibliothèque, mise en service et RGPD, mises à jour par Relais |

## Choix techniques

- Python 3.11+ et PySide6 (bureau Mac, Windows, Linux), base SQLite locale, mode serveur sur le NAS.
- Calculs dans `noyau/` (sans interface), écrans dans `interface/`, accès aux données dans `noyau/donnees/` ; plus aucune requête SQL dans les écrans. Les anciens modules `interface/vma.py`, `interface/coach.py`… sont gardés comme simples renvois.
- **Noms techniques volontairement inchangés** pour que la mise à jour se fasse sans perte : dossier de données `TrailMaster Pro` (Application Support, %APPDATA%, ~/.local/share), application installée `TrailMaster Pro.app` / `TrailMaster Pro.exe`, fichiers des releases `TrailMasterPro-<version>-…`, entrées du trousseau, dossier Drive « Trail Hub Center - Pont ».
- Installateurs fabriqués par GitHub Actions (`installateurs.yml`) seulement si les tests et le banc d'essai passent.
- Page Claude : `page_claude/trail_hub_center.html` (consultation de la sauvegarde, mode réduit).

## Contrôle qualité

- Banc d'essai : `python banc_essai.py` (cas dans `interface/qualite_cas.py`, groupes A formules publiées, B double calcul, C garde-fous, D modules du Hub, E jeux d'essai).
- Tests : `python -m pytest tests` ; série commune : `python tests/serie_commune.py` ; test du test : `node tests/test-du-test.js` (réglages dans `tests/serie.json`, seuil à cliquet, objectif 70 %).
- **Cas réels** : Didier n'en a pas fourni au 10/12/2026 ; le groupe E contient des jeux d'essai plausibles, à remplacer par de vraies courses (temps réel, D+, barrières) dès qu'il y en a.

## Historique

- v98–v101 (branche `main`) : fluidité, Garmin Connect, installateurs automatiques, contrôle qualité, série commune.
- v108 → étapes 1 à 8 du Master Plan, connecteurs Claude, LiveTrack, bibliothèque (branche `trail-hub-center`, novembre–décembre 2026).
- v109 : nouveau design « Trail Master Hub Pro » et 10 fonctions ; Survol 3D.
- v110 : réunion des deux branches, nom unique, banc d'essai étendu au Hub, cette fiche.

Le détail de chaque version est dans `CHANGELOG.md`.
