"""
Onglet « 📊 Suivi trail » (Suivi) : le tableau de bord tenu chaque matin avec Claude, tel quel, dans le logiciel.

  - cartes : dernier poids, moyenne des 7 dernières pesées du matin, reprise du week-end, jambes et RPE du
    matin, tour de taille ;
  - voyants des règles de récupération (intensité si jambes ≤ 3/10, pas de jambes en salle la veille d'une
    sortie, 48 h après une séance de jambes, reprise du week-end < +0,5 kg, tour de taille le jeudi) ;
  - courbes : poids du matin et sa moyenne sur 7 pesées ; jambes et RPE ;
  - tableaux : journal (tous les relevés) et séances commentées, avec leur détail complet ;
  - « Importer le suivi Claude » lit directement journal.json et seances.json (ou l'export du logiciel, ou le
    CSV / Excel du journal) ; « Exporter » écrit les deux fichiers au même format, pour l'aller-retour.

Les relevés sont ceux de « Poids & récupération » (même table) : rien n'est saisi deux fois. Les règles sont
dans noyau/suivi_trail ; l'écran ne fait qu'afficher.
"""

import html
from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QFileDialog, QGridLayout, QLabel, QMessageBox, QSplitter, QTextBrowser

from noyau.suivi_trail import regles as R
from interface.forme_evolution import _EcranAthlete
from interface.calendrier_competitions import _bouton, _cadre, _table
from interface.organisation_logistique import _remplir, _ligne_choisie

VERT, ORANGE, ROUGE, BLEU, GRIS = "#66BB6A", "#FFA726", "#EF5350", "#42A5F5", "#8A949E"
COULEUR_NIVEAU = {"vert": VERT, "orange": ORANGE, "rouge": ROUGE, "gris": GRIS}
PERIODES = (("30 jours", 30), ("90 jours", 90), ("Tout", None))


def _fr(v, dec=1):
    return "—" if v is None else f"{v:.{dec}f}".replace(".", ",")


def _e(v):
    return html.escape(str(v if v is not None else ""))


def _jj_mm(iso):
    return f"{iso[8:10]}/{iso[5:7]}" if iso else ""


def html_seance(s):
    """Fiche d'une séance (aussi utilisée par les tests)."""
    if not s:
        return "<p style='color:#8A949E'>Choisis une séance dans la liste.</p>"
    chiffres = [x for x in (
        f"{_fr(s['distance_km'], 2)} km" if s["distance_km"] is not None else "",
        f"{s['dplus']} m D+" if s["dplus"] is not None else "",
        s["duree"] or "",
        f"FC moy. {s['fc_moy']}" if s["fc_moy"] is not None else "",
        f"charge {s['charge']}" if s["charge"] is not None else "") if x]
    return (f"<h3 style='margin:0 0 4px 0'>{_e(s['type'])}</h3>"
            f"<p style='color:#8A949E;margin:0 0 8px 0'>{_e(R._jour(s['date']))} {_e(s['date'][:4])}"
            + (f" · {_e(' · '.join(chiffres))}" if chiffres else "") + "</p>"
            f"<p>{_e(s['detail'] or 'Pas de détail.')}</p>")


class SuiviTrail(_EcranAthlete):

    def __init__(self, athlete_id_initial=None):
        super().__init__(
            "📊  Suivi trail",
            "Le tableau de bord tenu chaque matin avec Claude : poids du matin, jambes et RPE, tour de taille, "
            "séances commentées et tes règles de récupération. Les relevés sont ceux de « Poids & récupération » "
            "(rien n'est saisi deux fois). Seules les pesées du matin comptent pour le poids.",
            athlete_id_initial)
        self._journal, self._seances, self._vues_journal, self._vues_seances = [], [], [], []

        self.periode = QComboBox()
        for lib, j in PERIODES:
            self.periode.addItem(lib, j)
        self.periode.setCurrentIndex(1)
        self.b_importer = _bouton("📥 Importer le suivi Claude…", True)
        self.b_importer.clicked.connect(self._importer)
        self.b_exporter = _bouton("📤 Exporter (journal.json + seances.json)…")
        self.b_exporter.clicked.connect(self._exporter)
        for w in (QLabel("Courbes :"), self.periode):
            self.barre.insertWidget(self.barre.count() - 1, w)
        self.barre.addWidget(self.b_exporter)
        self.barre.addWidget(self.b_importer)

        grille = QGridLayout()
        grille.setSpacing(12)
        self.cartes = {}
        for i, (cle, titre) in enumerate((("poids", "Dernier poids (matin)"), ("moyenne", "Moyenne des 7 pesées"),
                                          ("reprise", "Reprise du week-end"), ("jambes", "Jambes / RPE du matin"),
                                          ("taille", "Tour de taille"))):
            c = self._carte(titre)
            self.cartes[cle] = c
            grille.addWidget(c, 0, i)
        self.principal.addLayout(grille)

        cadre_v, self.zone_voyants = _cadre("Tes règles de récupération")
        self.labels_voyants = []
        self.principal.addWidget(cadre_v)

        self.cadre_poids = self._cadre_courbe(
            "Poids du matin", "Poids de chaque matin et moyenne des 7 dernières pesées (la courbe à suivre).", 250)
        self.cadre_poids.courbe.echelle_ajustee = True
        self.cadre_forme = self._cadre_courbe(
            "Jambes et RPE du matin", "Notes sur 10 au réveil. Intensité seulement si les jambes sont à 3 ou moins.",
            210)
        self.cadre_forme.courbe.reperes = [(R.SEUIL_INTENSITE, "Seuil intensité (3/10)", VERT)]
        self.principal.addWidget(self.cadre_poids)
        self.principal.addWidget(self.cadre_forme)

        cadre_j, lj = _cadre("Journal (tous les relevés)")
        self.table_journal = _table(["Date", "Moment", "Poids", "Jambes /10", "RPE /10", "Taille", "Jambes (texte)",
                                     "Note"], 300)
        lj.addWidget(self.table_journal)
        self.principal.addWidget(cadre_j)

        cadre_s, ls = _cadre("Séances commentées")
        self.etat_seances = QLabel("")
        self.etat_seances.setObjectName("texteSecondaire")
        ls.addWidget(self.etat_seances)
        sp = QSplitter(Qt.Orientation.Horizontal)
        self.table_seances = _table(["Date", "Type", "Distance", "D+", "Durée", "FC moy.", "Charge"], 320)
        self.table_seances.itemSelectionChanged.connect(self._detail_seance)
        sp.addWidget(self.table_seances)
        self.lecteur = QTextBrowser()
        self.lecteur.setMinimumWidth(320)
        sp.addWidget(self.lecteur)
        sp.setSizes([700, 420])
        ls.addWidget(sp)
        self.principal.addWidget(cadre_s)

        self.periode.currentIndexChanged.connect(lambda _i: self._courbes())
        self._finaliser()

    # ------------------------------------------------------------
    def actualiser(self, *_):
        a = self.athlete_id
        self.b_importer.setEnabled(a is not None)
        self.b_exporter.setEnabled(a is not None)
        if a is None:
            self._journal, self._seances = [], []
        else:
            self._journal, self._seances = R.journal_de(a), R.seances_de(a)
        self._cartes()
        self._voyants()
        self._courbes()
        self._tables()

    def showEvent(self, ev):
        super().showEvent(ev)
        if getattr(self, "_vu", False):
            self.actualiser()
        self._vu = True

    def _cartes(self):
        c = R.cartes(self._journal, self._seances)
        k = self.cartes
        for carte in k.values():
            carte.valeur.setText("—")
            carte.detail.setText("")
        if c["dernier_poids"] is not None:
            k["poids"].valeur.setText(f"{_fr(c['dernier_poids'])} kg")
            k["poids"].detail.setText(f"le {_e(R._jour(c['date_poids']))} · plus bas : {_fr(c['plus_bas'])} kg")
        if c["moyenne_7"] is not None:
            k["moyenne"].valeur.setText(f"{_fr(c['moyenne_7'])} kg")
            ev = c["evolution_7"]
            if ev is not None:
                coul = VERT if ev < 0 else (ORANGE if ev > 0 else GRIS)
                k["moyenne"].detail.setText(f"<span style='color:{coul}'>{'+' if ev > 0 else ''}{_fr(ev, 2)} kg</span> "
                                            f"en une semaine ({c['nb_moyenne']} pesées)")
            else:
                k["moyenne"].detail.setText(f"sur {c['nb_moyenne']} pesée(s)")
        r = c["reprise"]
        if r:
            coul = VERT if r["ok"] else ORANGE
            k["reprise"].valeur.setText(f"{'+' if r['ecart'] > 0 else ''}{_fr(r['ecart'])} kg")
            k["reprise"].valeur.setStyleSheet(f"font-size: 24px; font-weight: 700; color: {coul};")
            k["reprise"].detail.setText(f"lundi {_jj_mm(r['lundi'])} / vendredi {_jj_mm(r['vendredi'])} · "
                                        "objectif : moins de +0,5 kg")
        if c["jambes"] is not None or c["rpe"] is not None:
            j = "—" if c["jambes"] is None else str(c["jambes"])
            rpe = "—" if c["rpe"] is None else str(c["rpe"])
            k["jambes"].valeur.setText(f"{j} / {rpe}")
            coul = GRIS if c["jambes"] is None else (VERT if c["jambes"] <= R.SEUIL_INTENSITE else
                                                     ORANGE if c["jambes"] <= 5 else ROUGE)
            k["jambes"].valeur.setStyleSheet(f"font-size: 24px; font-weight: 700; color: {coul};")
            k["jambes"].detail.setText(f"jambes / RPE sur 10, le {_e(R._jour(c['date_jambes']))}")
        if c["taille"] is not None:
            k["taille"].valeur.setText(f"{_fr(c['taille'])} cm")
            ev = ("" if c["taille_precedente"] is None else
                  f" · {'+' if c['taille'] - c['taille_precedente'] > 0 else ''}"
                  f"{_fr(c['taille'] - c['taille_precedente'])} cm depuis la mesure d'avant")
            k["taille"].detail.setText(f"le {_e(R._jour(c['date_taille']))}{ev}")

    def _voyants(self):
        for l in self.labels_voyants:
            l.deleteLater()
        self.labels_voyants = []
        if self.athlete_id is None:
            return
        for v in R.voyants(self._journal, self._seances):
            l = QLabel(f"<span style='color:{COULEUR_NIVEAU[v['niveau']]};font-size:15px'>●</span> "
                       f"<b>{_e(v['titre'])}</b> — {_e(v['texte'])}")
            l.setTextFormat(Qt.TextFormat.RichText)
            l.setWordWrap(True)
            l.setObjectName("voyant_" + v["cle"])
            self.zone_voyants.addWidget(l)
            self.labels_voyants.append(l)

    def _courbes(self):
        jours = self.periode.currentData()
        auj = date.today()

        def garde(iso):
            return jours is None or (auj - date.fromisoformat(iso)).days < jours
        moy = dict(R.moyennes_glissantes(self._journal))
        pts = [(d, v) for d, v in R.pesees_du_matin(self._journal) if garde(d)]
        self.cadre_poids.courbe.definir_series([
            {"nom": "Poids du matin", "couleur": BLEU, "valeurs": [(_jj_mm(d), v) for d, v in pts]},
            {"nom": "Moyenne 7 pesées", "couleur": ORANGE, "valeurs": [(_jj_mm(d), moy[d]) for d, _v in pts]},
        ] if pts else [])
        matins = [r for r in self._journal if r["moment"] == "matin" and garde(r["date"])
                  and (r["jambes_note"] is not None or r["fatigue"] is not None)]
        self.cadre_forme.courbe.definir_series([
            {"nom": "Jambes /10", "couleur": ORANGE, "valeurs": [(_jj_mm(r["date"]), r["jambes_note"]) for r in matins]},
            {"nom": "RPE /10", "couleur": BLEU, "valeurs": [(_jj_mm(r["date"]), r["fatigue"]) for r in matins]},
        ] if matins else [])

    def _tables(self):
        self._vues_journal = list(reversed(self._journal))
        coul = {}
        for i, r in enumerate(self._vues_journal):
            if r["jambes_note"] is not None:
                coul[(i, 3)] = VERT if r["jambes_note"] <= R.SEUIL_INTENSITE else (ORANGE if r["jambes_note"] <= 5 else ROUGE)
        _remplir(self.table_journal, [(f"{R._jour(r['date'])} {r['date'][:4]}", r["moment"], _fr(r["poids"]),
                                       "" if r["jambes_note"] is None else str(r["jambes_note"]),
                                       "" if r["fatigue"] is None else str(r["fatigue"]),
                                       "" if r["taille_cm"] is None else _fr(r["taille_cm"]),
                                       r["jambes"] or "", (r["note"] or "")[:120]) for r in self._vues_journal], coul)
        for c, maxi in ((6, 220), (7, 420)):
            if self.table_journal.columnWidth(c) > maxi:
                self.table_journal.setColumnWidth(c, maxi)
        garde = None
        s0 = _ligne_choisie(self.table_seances, self._vues_seances)
        if s0:
            garde = (s0["date"], s0["type"])
        self._vues_seances = list(reversed(self._seances))
        _remplir(self.table_seances, [(f"{R._jour(s['date'])} {s['date'][:4]}", s["type"],
                                       "" if s["distance_km"] is None else f"{_fr(s['distance_km'], 2)} km",
                                       "" if s["dplus"] is None else f"{s['dplus']} m", s["duree"] or "",
                                       "" if s["fc_moy"] is None else str(s["fc_moy"]),
                                       "" if s["charge"] is None else str(s["charge"])) for s in self._vues_seances])
        if self.table_seances.columnWidth(1) > 320:
            self.table_seances.setColumnWidth(1, 320)
        c = R.cartes(self._journal, self._seances)
        self.etat_seances.setText(f"{len(self._seances)} séance(s) · 7 derniers jours : {c['seances_7j']} séance(s), "
                                  f"charge {c['charge_7j']}" if self._seances else
                                  "Aucune séance : importe seances.json avec « Importer le suivi Claude ».")
        ligne = 0
        if garde:
            for i, s in enumerate(self._vues_seances):
                if (s["date"], s["type"]) == garde:
                    ligne = i
                    break
        if self._vues_seances:
            self.table_seances.selectRow(ligne)
        self._detail_seance()

    def _detail_seance(self):
        self.lecteur.setHtml(html_seance(_ligne_choisie(self.table_seances, self._vues_seances)))

    # ------------------------------------------------------------
    def _importer(self):
        a = self.athlete_id
        if a is None:
            return
        chemins, _ = QFileDialog.getOpenFileNames(
            self, "Importer le suivi Claude (journal.json, seances.json, ou le CSV / Excel du journal)", "",
            "Suivi trail (*.json *.csv *.xlsx);;Tous les fichiers (*)")
        if not chemins:
            return
        try:
            d = R.lire_fichiers(chemins)
            cr = R.importer(a, d)
        except R.ErreurSuiviTrail as e:
            QMessageBox.warning(self, "Import du suivi trail", str(e))
            return
        self.actualiser()
        QMessageBox.information(self, "Import du suivi trail",
                                "Fichiers lus : " + ", ".join(f"{n} ({s}, {k} lignes)" for n, s, k in d["fichiers"])
                                + "\n\n" + R.texte_compte_rendu(cr)
                                + "\n\nUn relevé déjà présent n'est que complété : aucune case remplie n'est écrasée.")

    def _exporter(self):
        a = self.athlete_id
        if a is None:
            return
        dossier = QFileDialog.getExistingDirectory(self, "Dossier où écrire journal.json et seances.json")
        if not dossier:
            return
        try:
            pj, ps = R.exporter(a, dossier)
        except OSError as e:
            QMessageBox.warning(self, "Export du suivi trail", f"Écriture impossible : {e}")
            return
        QMessageBox.information(self, "Export du suivi trail",
                                f"Écrits :\n{pj}\n{ps}\n\nMême format que le tableau de bord tenu avec Claude.")
