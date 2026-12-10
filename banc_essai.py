"""
Banc d'essai complet de Trail Master Hub Pro — à lancer avant chaque version :

    python banc_essai.py

Lance tous les cas de référence (formules, double calcul, garde-fous),
affiche le rapport et l'écrit dans controle-qualite.json.
Code de sortie : 0 = tout est juste ; 1 = au moins un cas faux.
GitHub le lance automatiquement : un seul cas faux bloque la fabrication
des installateurs.
"""

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")   # pas d'écran nécessaire

from interface import qualite as Q
import interface.qualite_cas  # noqa: F401  (enregistre les cas)


def principal():
    rapport = Q.lancer(complet=True)
    print(Q.texte_rapport(rapport))
    Q.ecrire_rapport_json("controle-qualite.json", rapport)
    print()
    print(("✔ BANC D’ESSAI RÉUSSI" if rapport["ok"] else "✘ BANC D’ESSAI EN ÉCHEC — la version ne doit pas être livrée")
          + f" — Trail Master Hub Pro {rapport['version']}")
    return 0 if rapport["ok"] else 1


if __name__ == "__main__":
    sys.exit(principal())
