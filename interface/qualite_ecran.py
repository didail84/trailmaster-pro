"""
Écran « Contrôle qualité » de Trail Master Hub Pro (Ctrl+Maj+Q ou palette Ctrl+K).
Onglets : Banc d'essai · Garde-fous · Sources · Signaler une erreur.
"""

from html import escape

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
                               QTabWidget, QTextBrowser, QVBoxLayout, QWidget)

from interface import qualite as Q
from interface.outils_ui import notifier


def _ligne(icone, titre, sous=""):
    s = f"<br><span style='color:#8b93a1'>{escape(sous)}</span>" if sous else ""
    return f"<tr><td width='34' style='padding:4px 8px 4px 0;vertical-align:top'>{icone}</td><td width='100%' style='padding:4px 0'>{escape(titre)}{s}</td></tr>"


def html_banc():
    r = Q.DERNIER_RAPPORT
    if not r:
        return "<p>Le banc d’essai n’a pas encore tourné.</p>"
    coul, fond = ("#14532d", "#e8f5ee") if r["ok"] else ("#7f1d1d", "#fdecea")
    titre = "✔ Tous les cas de référence sont justes" if r["ok"] else f"✘ {r['echecs']} cas en échec — résultats à vérifier avant usage"
    h = [f"<p style='background:{fond};color:{coul};padding:8px;font-weight:600'>{titre} · {r['reussis']}/{r['total']} cas, {r['controles']} contrôles</p>",
         f"<p style='color:#8b93a1'>Lancé le {r['date']} — socle qualité {r['socleQualite']}</p><table width='100%'>"]
    groupe = None
    for x in r["resultats"]:
        if x["groupe"] != groupe:
            groupe = x["groupe"]
            h.append(f"<tr><td colspan=2 style='padding-top:10px'><b>{escape(groupe)}</b></td></tr>")
        ico = {"ok": "✅", "echec": "❌"}.get(x["statut"], "➖")
        sous = f"{x['controles']} contrôles" if x["statut"] == "ok" else x.get("message", "")
        h.append(_ligne(ico, x["nom"], sous))
    return "".join(h) + "</table>"


def html_alertes():
    h = ["<p>Les garde-fous surveillent chaque calcul pendant que tu utilises le logiciel "
         "(VMA ou VO2max impossible, charge aberrante…).</p><table width='100%'>"]
    if not Q.ALERTES:
        h.append(_ligne("✅", "Aucune alerte depuis l’ouverture."))
    for a in reversed(Q.ALERTES):
        h.append(_ligne("⚠️", a["message"], a["date"]))
    for e in reversed(Q.ERREURS[-30:]):
        h.append(_ligne("🐞", e["message"], f"{e['date']} — {e['ou']}"))
    return "".join(h) + "</table>"


def html_sources():
    h = ["<p>D’où viennent les formules et les données, et quand elles ont été vérifiées.<br>"
         "✅ vérifié par le banc d’essai · 📚 source reconnue · 🤖 estimation IA · ⚠️ à confirmer</p><table width='100%'>"]
    for s in Q.CONF["sources"]:
        f = Q.fraicheur(s)
        etat = ("vérifiée aujourd’hui" if f["jours"] == 0 else f"vérifiée il y a {f['jours']} j") if f["etat"] == "ok" \
            else (f"À REVOIR : vérifiée il y a {f['jours']} j" if f["etat"] == "a-revoir" else "date inconnue")
        ico = Q.BADGES.get(s.get("type"), Q.BADGES["source"])[0]
        h.append(_ligne(("🟢 " if f["etat"] == "ok" else "🟠 ") + ico, s["nom"], f"{s.get('origine', '')} — {etat}"))
    return "".join(h) + "</table>"


class DialogueQualite(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Contrôle qualité — {Q.CONF['logiciel']} {Q.CONF['version']}")
        self.resize(820, 620)
        racine = QVBoxLayout(self)
        self.onglets = QTabWidget()
        racine.addWidget(self.onglets)

        self.vue_banc = QTextBrowser()
        page_banc = QWidget(); lb = QVBoxLayout(page_banc); lb.addWidget(self.vue_banc)
        boutons = QHBoxLayout()
        b_relancer = QPushButton("Relancer le banc d’essai"); b_relancer.clicked.connect(self._relancer)
        b_copier = QPushButton("Copier le rapport"); b_copier.clicked.connect(lambda: self._copier(Q.texte_rapport()))
        boutons.addWidget(b_relancer); boutons.addWidget(b_copier); boutons.addStretch()
        lb.addLayout(boutons)
        self.onglets.addTab(page_banc, "Banc d’essai")

        self.vue_alertes = QTextBrowser()
        self.onglets.addTab(self.vue_alertes, "Garde-fous")
        self.vue_sources = QTextBrowser()
        self.onglets.addTab(self.vue_sources, "Sources")

        page_sig = QWidget(); ls = QVBoxLayout(page_sig)
        ls.addWidget(QLabel("Un résultat te paraît faux ? Décris-le (écran, valeurs, ce que tu obtiens, ce que tu attendais).\n"
                            "Le rapport est copié (à coller dans Claude) et un signalement s’ouvre sur GitHub."))
        self.description = QPlainTextEdit()
        self.description.setPlaceholderText(Q.CONF.get("exemple_erreur") or "Décris le problème…")
        ls.addWidget(self.description)
        bs = QHBoxLayout()
        b_sig = QPushButton("Signaler l’erreur"); b_sig.clicked.connect(self._signaler)
        b_cop = QPushButton("Copier seulement"); b_cop.clicked.connect(lambda: self._copier(Q.texte_signalement(self.description.toPlainText())))
        bs.addWidget(b_sig); bs.addWidget(b_cop); bs.addStretch()
        ls.addLayout(bs)
        self.onglets.addTab(page_sig, "Signaler une erreur")
        self._rafraichir()

    def _rafraichir(self):
        self.vue_banc.setHtml(html_banc())
        self.vue_alertes.setHtml(html_alertes())
        self.vue_sources.setHtml(html_sources())
        n = len(Q.ALERTES)
        self.onglets.setTabText(1, f"Garde-fous ({n})" if n else "Garde-fous")

    def _relancer(self):
        Q.lancer(complet=True)
        self._rafraichir()

    def _copier(self, texte):
        QGuiApplication.clipboard().setText(texte)
        notifier("Copié : colle-le dans Claude.", parent=self)

    def _signaler(self):
        desc = self.description.toPlainText()
        QGuiApplication.clipboard().setText(Q.texte_signalement(desc))
        url = Q.url_signalement(desc)
        if url:
            QDesktopServices.openUrl(QUrl(url))
        notifier("Rapport copié. Colle-le dans Claude ou complète le signalement GitHub.", parent=self)


def ouvrir(parent=None):
    DialogueQualite(parent).exec()


def demarrer(fenetre):
    """Au lancement : contrôle rapide + branchement des alertes sur les notifications."""
    Q.ecouter_alertes(lambda a: notifier("⚠️ " + a["message"], "alerte", parent=fenetre, duree_ms=7000))
    r = Q.lancer()
    if not r["ok"] and r["total"]:
        notifier(f"⚠️ Contrôle qualité : {r['echecs']} cas de référence en échec (Ctrl+Maj+Q pour le détail).",
                 "alerte", parent=fenetre, duree_ms=9000)
    a_revoir = Q.sources_a_revoir()
    if a_revoir:
        Q.alerte(f"{len(a_revoir)} source(s) de données à revérifier (Contrôle qualité › Sources).")
