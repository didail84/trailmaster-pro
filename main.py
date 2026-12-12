import sys

# Avant toute connexion internet : évite les erreurs « certificats SSL » sur Mac.
from interface.certificats_ssl import configurer_certificats_ssl
configurer_certificats_ssl()

from PySide6.QtCore import Qt, QCoreApplication
from PySide6.QtWidgets import QApplication

# Doit être fait AVANT la création de QApplication : bonne pratique Qt
# pour la carte réelle (QtWebEngine), évite des soucis de partage de
# contexte OpenGL sur certaines configurations.
QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)

# Contrôle qualité : chaque VMA, VO2max et charge calculée est vérifiée
# pendant l'utilisation (valeur impossible = alerte). Jamais bloquant.
try:
    from interface.qualite_cas import installer_garde_fous
    installer_garde_fous()
except Exception as erreur:
    print("Contrôle qualité indisponible :", erreur)

from interface.accueil import Accueil
from interface.theme import appliquer_mode_couleur_enregistre


app = QApplication(sys.argv)

# Applique le mode sombre/clair mémorisé (Réglages > Apparence) avant
# d'ouvrir la moindre fenêtre — sinon le logiciel démarrerait toujours
# en sombre puis basculerait au premier changement d'écran.
appliquer_mode_couleur_enregistre()

fenetre = Accueil()
fenetre.resize(1200, 800)
fenetre.show()

# Sauvegarde automatique de la base (une fois par jour, au démarrage et à la fermeture) :
# Documents/Didail/Sauvegardes/TrailMaster_Pro — les 14 plus récentes sont gardées.
def _sauvegarde_auto(ecart=20):
    try:
        from data.database import CHEMIN_BDD
        from interface.partage_qt import sauvegarde_sqlite
        sauvegarde_sqlite("TrailMaster Pro", CHEMIN_BDD, ecart_heures=ecart)
    except Exception:  # la sauvegarde ne doit jamais empêcher le logiciel de démarrer
        pass

_sauvegarde_auto()
app.aboutToQuit.connect(lambda: _sauvegarde_auto(ecart=6))

sys.exit(app.exec())