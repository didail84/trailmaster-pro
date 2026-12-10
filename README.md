# Trail Master Hub Pro

Logiciel gratuit et open source de **suivi d'entraînement trail running** pour Mac, Windows et Linux.
Tes données restent **sur ton ordinateur** : pas de compte, pas de serveur, pas d'abonnement.

> Interface en français · Python 3 + PySide6 · licence MIT

## Ce que fait le logiciel

- **Tableau de bord** : forme du jour, charge d'entraînement, fatigue, dernière sortie.
- **Sorties** : liste mois par mois, jours de repos automatiques, saisie manuelle, détail de chaque sortie (carte, profil, allure, FC).
- **Calendrier** à la semaine, au mois ou à l'année, avec le détail d'une sortie au clic.
- **Analyses** : forme et fatigue, records et prédictions de temps, VO2max, évolution des performances sur 2 ans.
- **VMA & circuits** : VMA estimée à partir de tes sorties, allures conseillées, évolution de ton chrono, de ton allure et de ta vitesse sur chaque circuit.
- **Suivi** : poids, état des jambes, fatigue, blessures, soins, matériel, nutrition, objectifs.
- **Plans d'entraînement** et séances structurées, parcours GPX, cartes, secteurs d'entraînement.
- **Import** : Strava (synchronisation), export Garmin Connect, fichiers .FIT / .GPX, copie depuis la montre en USB.
- **Mode « Affichage simplifié »** pour ne voir que l'essentiel.

## Installation

Va dans **[Releases](https://github.com/didail84/trailmaster-pro/releases/latest)** et télécharge le fichier qui correspond à ton ordinateur (rubrique *Assets*) :

| Ordinateur | Fichier |
|---|---|
| Windows 10 ou 11 | `TrailMasterPro-xx-windows-x64.exe` |
| Mac Intel (jusqu'à 2020, macOS 12 Monterey ou plus récent) | `TrailMasterPro-xx-mac-x64.dmg` |
| Mac Apple Silicon (M1, M2, M3, M4…) | `TrailMasterPro-xx-mac-arm64.dmg` |
| Linux (toutes distributions) | `TrailMasterPro-xx-linux-x64.AppImage` |
| Linux Ubuntu, Debian, Mint | `TrailMasterPro-xx-linux-amd64.deb` |

Pas besoin d'installer Python.

### Windows
1. Double-clique sur le fichier `.exe`.
2. Si Windows affiche « Windows a protégé votre ordinateur » : **Informations complémentaires** → **Exécuter quand même** (l'appli n'est pas signée par un certificat payant).
3. Suis l'installation : Trail Master Hub Pro apparaît dans le menu Démarrer (et sur le Bureau si tu as coché la case).

### Mac
1. Ouvre le `.dmg` et fais glisser **Trail Master Hub Pro** dans **Applications** (remplace l'ancienne version s'il y en a une).
2. La première fois : dans Applications, **clic droit (ou Ctrl-clic) → Ouvrir** → **Ouvrir**.
3. Si macOS dit que l'app est « endommagée » : ouvre le Terminal et tape
   `xattr -cr "/Applications/TrailMaster Pro.app"`, puis relance.

### Linux
1. **AppImage** (toutes distributions) : rends le fichier exécutable (clic droit → Propriétés → *Autoriser l'exécution*, ou `chmod +x`), puis double-clique dessus.
2. **.deb** (Ubuntu, Debian, Mint) : double-clic pour l'ouvrir dans la logithèque, ou `sudo apt install ./TrailMasterPro-xx-linux-amd64.deb`. Trail Master Hub Pro apparaît dans le menu des applications.
3. Depuis les sources : `./Installer_Linux.sh` (environnement Python à part, commande `trailhub-center` et entrée de menu).
4. Les mots de passe (serveur du club, e-mails) vont dans le trousseau GNOME ou KDE.

### Depuis le code source (développeurs)
Python 3.11 ou plus récent :

```bash
pip install -r requirements.txt
python3 main.py
```

Les scripts `Installer_MacBook.command`, `Installer_Windows.bat` et `Installer_Linux.sh` installent ou fabriquent aussi l'application directement sur ton ordinateur.

## Premiers pas

1. Crée ton profil d'athlète depuis l'écran Athlètes du menu.
2. Importe tes sorties : Strava (écran Strava du logiciel), un export Garmin Connect, ou des fichiers .FIT/.GPX.
3. Ouvre *Analyses & Forme* pour voir ta forme, ta VMA estimée et tes circuits.

### Connecter Strava

Strava demande à chaque utilisateur sa propre « application » (gratuit) :
crée-la sur <https://www.strava.com/settings/api>, puis recopie l'identifiant client et le code secret dans l'écran Strava du logiciel.
Ils sont enregistrés uniquement dans ta base locale.

## Où sont mes données ?

Dans un seul fichier, `trailmaster.db` :

| Façon de lancer | Emplacement |
|---|---|
| Application installée | Mac : `~/Library/Application Support/TrailMaster Pro/` · Windows : `%APPDATA%\TrailMaster Pro\` · Linux : `~/.local/share/TrailMaster Pro/` |
| `python3 main.py` | `data/trailmaster.db` (ou le dossier ci-dessus si le dossier `data/` n'en contient pas) |

Fais des sauvegardes de ce fichier. **Il contient tes données de santé et tes clés : ne le publie jamais.**
Si le logiciel s'ouvre vide après une mise à jour, lance `Retrouver_ma_base.command` : il retrouve tes bases sur l'ordinateur et remet la bonne en service.

## Mises à jour

Au démarrage, le logiciel cherche une version plus récente par **Relais** : d'abord sur le NAS du club (adresse dans Réglages), puis dans les *Releases* de ce dépôt (fichier `relais.json`). Le manifeste est signé et chaque fichier vérifié par son empreinte avant l'installation ; sous Linux, l'AppImage se remplace toute seule et l'ancienne est gardée pour revenir en arrière. Ta base n'est pas touchée.

Canaux : *stable* (versions publiées) ou *test* (pré-versions). Pour signer les versions : `python packaging/relais_manifeste.py --creer-cles` une fois sur ton ordinateur, puis copie la clé privée dans le secret GitHub `RELAIS_CLE_PRIVEE` et publie la clé publique (`noyau/relais/cle_publique.pem`).

## Pour les développeurs

- Code : `interface/` (écrans PySide6), `data/` (base SQLite et références), `packaging/` (fabrication des installateurs).
- Chaque écran de liste repose sur `interface/ecran_liste.py`.
- Lancer en test : `python3 main.py`. Vérifier la syntaxe : `python3 -m compileall interface data`.
- Voir `CONTRIBUTING.md`. Les nouveautés sont notées dans `CHANGELOG.md`.

## Publier une version (mainteneur)

1. Augmente le nombre dans `VERSION` et ajoute une ligne dans `CHANGELOG.md`.
2. Sur GitHub : *Releases → Draft a new release*, étiquette `V100` (le même nombre que `VERSION`), puis **Publish release**.
3. GitHub fabrique tout seul les installateurs Windows, Mac et Linux (`.github/workflows/installateurs.yml`, environ 20 minutes), le manifeste Relais `relais.json` (signé si le secret `RELAIS_CLE_PRIVEE` existe), et les ajoute à la release. Une *pre-release* va sur le canal test.

Ne joins jamais ta base (`trailmaster.db`) ni tes exports : le fichier `.gitignore` les exclut déjà.

## Licence

MIT, voir `LICENSE`. Composants tiers : `THIRD_PARTY_NOTICES.md`.

## Contrôle qualité

Trail Master Hub Pro embarque le module **Contrôle qualité** du socle commun (`interface/qualite.py`, cas dans `interface/qualite_cas.py`).

- **Dans le logiciel** : **Ctrl+Maj+Q** (ou palette Ctrl+K › « Qualité »). Onglets : banc d'essai, garde-fous (VMA, VO2max ou charge impossibles signalés pendant l'utilisation), sources des formules avec date de vérification, **Signaler une erreur** (rapport copié pour Claude + signalement GitHub pré-rempli).
- **Banc d'essai complet** : `python banc_essai.py` (formules comparées aux tables publiées, double calcul, limites humaines). Écrit `controle-qualite.json`.
- **Sur GitHub** : le banc tourne à chaque envoi (onglet *Actions*) et avant la fabrication des installateurs : un seul cas faux bloque la version.
