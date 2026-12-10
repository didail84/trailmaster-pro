"""
🏔️ Survol 3D — le parcours d'une sortie rejoué sur le relief (MapLibre GL,
fourni dans interface/assets/maplibre), avec temps, distance, altitude, D+,
D−, allure et fréquence cardiaque qui défilent, le profil du dénivelé, les
photos de la sortie posées là où elles ont été prises, et l'export en MP4.

Ouvert depuis : le menu (Analyse > Survol 3D), la fiche d'une sortie, le
panneau de détail, le fil d'activité, le Duel sur un parcours (deux passages
sur le même relief) et le Jour de course (survol du parcours avant le départ).

Calculs : noyau/survol/donnees.py — film : noyau/survol/film.py.
"""

import json
import math
import tempfile
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QImage, QPixmap, QIcon
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
                               QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QProgressDialog, QPushButton, QVBoxLayout, QWidget)

from data.database import obtenir_parametre, definir_parametre
from noyau.survol import donnees as SD, film as SF

try:
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
    WEBENGINE = True
except ImportError:            # moteur web absent : le survol ne peut pas s'afficher
    WEBENGINE = False
    QWebEnginePage = object

ASSETS = Path(__file__).parent / "assets"
FONDS = [("satellite", "Satellite (IGN)"), ("plan", "Plan IGN")]
COULEURS = [("fc", "Couleur : fréquence cardiaque"), ("allure", "Couleur : allure"), ("pente", "Couleur : pente")]
CAMERAS = [("poursuite", "Caméra : poursuite"), ("dessus", "Caméra : vue du dessus")]
VITESSES = [(10, "×10"), (30, "×30"), (60, "×60"), (120, "×120"), (200, "×200")]
_FENETRES = []


# ------------------------------------------------------------------
# Réglages
# ------------------------------------------------------------------

def reglages():
    def p(c, d):
        v = obtenir_parametre(c, d)
        return d if v in (None, "") else v
    return {"fond": p("survol_fond", "satellite"), "couleur": p("survol_couleur", "fc"),
            "camera": p("survol_camera", "poursuite"), "relief": str(p("survol_relief", "1")) == "1",
            "leger": str(p("survol_leger", "0")) == "1", "vitesse": int(p("survol_vitesse", 60) or 60),
            "logo": str(p("survol_logo", "1")) == "1"}


def enregistrer_reglage(cle, valeur):
    definir_parametre(f"survol_{cle}", "1" if valeur is True else "0" if valeur is False else valeur)


# ------------------------------------------------------------------
# Page HTML
# ------------------------------------------------------------------

def html_survol(donnees, options):
    ml = ASSETS / "maplibre"
    return f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="{(ml / 'maplibre-gl.css').as_uri()}">
<style>html,body{{margin:0;height:100%;background:#0B1410}}#sv{{position:fixed;inset:0}}.sv{{border-radius:0!important}}</style>
<script src="{(ml / 'maplibre-gl.js').as_uri()}"></script>
<script src="{(ASSETS / 'survol' / 'survol.js').as_uri()}"></script>
</head><body><div id="sv"></div>
<script>
const DONNEES = {json.dumps(donnees, ensure_ascii=False)};
const OPTIONS = {json.dumps(options, ensure_ascii=False)};
OPTIONS.surPlacement = (id, lat, lon) => console.log("SURVOL|placer|" + id + "|" + lat + "|" + lon);
window.__svPret = -1;
window.__sv = Survol.creer(document.getElementById("sv"), DONNEES, OPTIONS);
console.log("SURVOL|mode|" + window.__sv.mode());
</script></body></html>"""


def _ecrire_html(html):
    d = Path(tempfile.gettempdir()) / "trailmaster_survol"
    d.mkdir(exist_ok=True)
    f = d / f"survol_{abs(hash(html)) % 10**8}.html"
    f.write_text(html, encoding="utf-8")
    return f


class _Page(QWebEnginePage):
    """Récupère les messages du survol (photo posée à la main, mode 2D/3D)."""

    def __init__(self, rappel, parent=None):
        super().__init__(parent)
        self._rappel = rappel

    def javaScriptConsoleMessage(self, niveau, message, ligne, source):
        if str(message).startswith("SURVOL|"):
            self._rappel(str(message).split("|")[1:])


def _vue_web(rappel):
    v = QWebEngineView()
    page = _Page(rappel, v)
    v.setPage(page)
    s = page.settings()
    for attr in ("LocalContentCanAccessFileUrls", "LocalContentCanAccessRemoteUrls", "WebGLEnabled",
                 "Accelerated2dCanvasEnabled"):
        a = getattr(QWebEngineSettings.WebAttribute, attr, None)
        if a is not None:
            s.setAttribute(a, True)
    return v


# ------------------------------------------------------------------
# Fenêtre
# ------------------------------------------------------------------

class SurvolFenetre(QWidget):
    """source = ("sortie", id) | ("duel", a, b) | ("parcours", id) | ("gpx", chemin)"""

    def __init__(self, source=None, athlete_id=None, parent=None):
        super().__init__(parent)
        self.setWindowFlag(Qt.WindowType.Window, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setWindowTitle("🏔️ Survol 3D")
        self.resize(1280, 820)
        self.athlete_id = athlete_id
        self.source = source
        self.donnees = None
        self.r = reglages()
        try:
            from interface.ecran_liste import obtenir_style_ecran
            self.setStyleSheet(obtenir_style_ecran())
        except Exception:
            pass

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        barre = QHBoxLayout()
        self.combo_sortie = QComboBox()
        self.combo_sortie.setMinimumWidth(320)
        self.combo_sortie.setToolTip("Sorties qui ont un tracé GPS")
        barre.addWidget(self.combo_sortie, 1)
        b_gpx = QPushButton("📂 Ouvrir un GPX…")
        b_gpx.setToolTip("Survol d'un parcours de course, avant le départ")
        b_gpx.clicked.connect(self._ouvrir_gpx)
        barre.addWidget(b_gpx)
        self.c_fond, self.c_couleur, self.c_camera, self.c_vitesse = QComboBox(), QComboBox(), QComboBox(), QComboBox()
        for c, liste, cle in ((self.c_fond, FONDS, "fond"), (self.c_couleur, COULEURS, "couleur"),
                              (self.c_camera, CAMERAS, "camera"), (self.c_vitesse, VITESSES, "vitesse")):
            for v, lib in liste:
                c.addItem(lib, v)
            i = c.findData(self.r[cle])
            c.setCurrentIndex(max(0, i))
            c.currentIndexChanged.connect(lambda _=None, c=c, cle=cle: self._changer(cle, c.currentData()))
            barre.addWidget(c)
        self.k_relief = QCheckBox("Relief")
        self.k_relief.setChecked(self.r["relief"])
        self.k_relief.toggled.connect(lambda v: self._changer("relief", v))
        self.k_leger = QCheckBox("Mode léger")
        self.k_leger.setToolTip("Pour un ordinateur ancien : sans relief, caméra moins inclinée, export 1280 × 720")
        self.k_leger.setChecked(self.r["leger"])
        self.k_leger.toggled.connect(lambda v: self._changer("leger", v))
        barre.addWidget(self.k_relief)
        barre.addWidget(self.k_leger)
        lay.addLayout(barre)

        corps = QHBoxLayout()
        self.zone = QFrame()
        zl = QVBoxLayout(self.zone)
        zl.setContentsMargins(0, 0, 0, 0)
        if WEBENGINE:
            self.vue = _vue_web(self._message)
            zl.addWidget(self.vue)
        else:
            self.vue = None
            zl.addWidget(QLabel("Le moteur web de Qt (QtWebEngine) manque : le survol ne peut pas s'afficher. "
                                "Relance l'installateur pour le réinstaller."))
        corps.addWidget(self.zone, 1)

        cote = QFrame()
        cote.setFixedWidth(300)
        cl = QVBoxLayout(cote)
        cl.setContentsMargins(10, 0, 0, 0)
        t = QLabel("Photos du parcours")
        t.setObjectName("titreCarte")
        cl.addWidget(t)
        self.info_photos = QLabel("")
        self.info_photos.setWordWrap(True)
        cl.addWidget(self.info_photos)
        self.liste = QListWidget()
        self.liste.setIconSize(QPixmap(64, 48).size())
        cl.addWidget(self.liste, 1)
        for lib, f in (("➕ Ajouter des photos…", self._ajouter_photos), ("📍 Placer sur la carte", self._placer),
                       ("↺ Placement automatique", self._auto), ("✏️ Légende…", self._legende),
                       ("👁 Masquer / afficher", self._masquer), ("🗑 Retirer de la sortie", self._retirer)):
            b = QPushButton(lib)
            b.clicked.connect(f)
            cl.addWidget(b)
        self.b_export = QPushButton("🎬 Exporter la vidéo…")
        self.b_export.setObjectName("boutonPrincipal")
        self.b_export.clicked.connect(self._exporter)
        cl.addWidget(self.b_export)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        cl.addWidget(self.etat)
        corps.addWidget(cote)
        lay.addLayout(corps, 1)

        self._remplir_sorties()
        self.combo_sortie.currentIndexChanged.connect(self._sortie_choisie)
        self.charger()

    # ---------- sources ----------
    def _remplir_sorties(self):
        self.combo_sortie.blockSignals(True)
        self.combo_sortie.clear()
        if self.athlete_id is not None:
            for aid, d, nom, typ, dist in SD.activites_avec_trace(self.athlete_id):
                self.combo_sortie.addItem(f"{str(d)[:10]} · {nom or typ or 'Sortie'} · {(dist or 0):.1f} km".replace(".", ","), aid)
        if self.source and self.source[0] == "sortie":
            i = self.combo_sortie.findData(self.source[1])
            if i >= 0:
                self.combo_sortie.setCurrentIndex(i)
        elif self.source is None and self.combo_sortie.count():
            self.source = ("sortie", self.combo_sortie.itemData(0))
        self.combo_sortie.blockSignals(False)

    def _sortie_choisie(self, *_):
        aid = self.combo_sortie.currentData()
        if aid is not None:
            self.source = ("sortie", aid)
            self.charger()

    def _ouvrir_gpx(self):
        f, _ = QFileDialog.getOpenFileName(self, "Parcours GPX", str(Path.home()), "Fichiers GPX (*.gpx)")
        if f:
            self.source = ("gpx", f)
            self.charger()

    def _donnees(self):
        s = self.source
        if not s:
            raise ValueError("Aucune sortie avec un tracé GPS : importe tes traces (FIT ou GPX) pour voir un survol.")
        if s[0] == "sortie":
            SD.assurer_vignettes(s[1])
            return SD.donnees_sortie(s[1])
        if s[0] == "duel":
            return SD.donnees_duel(s[1], s[2])
        if s[0] == "parcours":
            return SD.donnees_parcours(s[1])
        if s[0] == "roadbook":
            return SD.donnees_roadbook(s[1], s[2] if len(s) > 2 else None)
        return SD.donnees_gpx(s[1])

    # ---------- affichage ----------
    def _options(self, export=None):
        o = dict(self.r)
        o["vitesse"] = int(o["vitesse"])
        if export:
            o.update(export)
        return o

    def charger(self):
        if not self.vue:
            return
        try:
            self.donnees = self._donnees()
        except Exception as e:
            self.donnees = None
            self.vue.setHtml(f"<body style='background:#0B1410;color:#F2F5F1;font-family:sans-serif;padding:30px'>{e}</body>")
            self._remplir_photos()
            return
        self.setWindowTitle(f"🏔️ Survol 3D — {self.donnees['titre']}")
        self.vue.load(QUrl.fromLocalFile(str(_ecrire_html(html_survol(self.donnees, self._options())))))
        self._remplir_photos()

    def _changer(self, cle, valeur):
        self.r[cle] = valeur
        enregistrer_reglage(cle, valeur)
        self.charger()

    def _message(self, parties):
        if parties[0] == "placer" and len(parties) >= 4:
            try:
                SD.placer_a_la_main(int(parties[1]), float(parties[2]), float(parties[3]))
            except (ValueError, TypeError):
                return
            self.etat.setText("Photo placée.")
            self.charger()
        elif parties[0] == "mode" and parties[1:] == ["2d"]:
            self.etat.setText("Vue 2D : la carte graphique de cet ordinateur ne permet pas la 3D (WebGL).")

    # ---------- photos ----------
    def _remplir_photos(self):
        self.liste.clear()
        d = self.donnees
        is_sortie = bool(self.source and self.source[0] in ("sortie", "duel"))
        if not d or not is_sortie:
            self.info_photos.setText("Les photos se rattachent à une sortie." if d else "")
            return
        from data import photos_sorties as PH
        toutes = SD._photos_brutes(d["id"])
        placees = {p["id"]: p for p in d["photos"]}
        for ph in toutes:
            pp = placees.get(ph["id"])
            if ph.get("masquee"):
                etat = "masquée"
            elif pp:
                etat = {"main": "placée à la main", "gps": "placée par GPS", "heure": "placée par l'heure"}.get(pp["origine"], "placée")
            else:
                etat = "⚠️ à placer à la main"
            it = QListWidgetItem(f"{ph.get('legende') or 'Photo'}\n{etat}")
            pm = QPixmap(str(PH.chemin_photo(ph.get("fichier") or "")))
            if not pm.isNull():
                it.setIcon(QIcon(pm.scaled(64, 48, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)))
            it.setData(Qt.ItemDataRole.UserRole, ph["id"])
            self.liste.addItem(it)
        n_a = len(d.get("a_placer") or [])
        self.info_photos.setText(f"{len(d['photos'])} photo(s) sur le parcours" + (f", {n_a} à placer" if n_a else "") +
                                 ". Glisse-en d'autres avec « Ajouter » : elles se placent par leur GPS ou leur heure.")

    def _photo_choisie(self):
        it = self.liste.currentItem()
        if not it:
            self.etat.setText("Choisis une photo dans la liste.")
            return None
        return it.data(Qt.ItemDataRole.UserRole)

    def _id_sortie(self):
        return self.source[1] if self.source and self.source[0] in ("sortie", "duel") else None

    def _ajouter_photos(self):
        aid = self._id_sortie()
        if aid is None:
            self.etat.setText("Les photos s'ajoutent sur une sortie (pas sur un fichier GPX).")
            return
        fichiers, _ = QFileDialog.getOpenFileNames(self, "Photos de la sortie", str(Path.home()),
                                                   "Images (*.jpg *.jpeg *.png *.webp *.heic *.heif *.JPG *.HEIC)")
        if not fichiers:
            return
        from data import photos_sorties as PH
        ok, erreurs = 0, []
        for f in fichiers:
            r = PH.ajouter_photo(f, self.athlete_id, activite_id=aid, rattacher_auto=False, source="survol")
            if r.get("erreur"):
                erreurs.append(f"{Path(f).name} : {r['erreur']}")
            else:
                ok += 1
        self.etat.setText(f"{ok} photo(s) ajoutée(s)." + ("\n" + "\n".join(erreurs[:4]) if erreurs else ""))
        self.charger()

    def _placer(self):
        pid = self._photo_choisie()
        if pid is not None and self.vue:
            self.vue.page().runJavaScript(f"window.__sv && window.__sv.placer({int(pid)})")
            self.etat.setText("Clique sur la carte à l'endroit où la photo a été prise.")

    def _auto(self):
        pid = self._photo_choisie()
        if pid is not None:
            SD.remettre_automatique(pid)
            SD.masquer(pid, False)
            self.charger()

    def _legende(self):
        pid = self._photo_choisie()
        if pid is None:
            return
        txt, ok = QInputDialog.getText(self, "Légende", "Légende de la photo :")
        if ok:
            from data import photos_sorties as PH
            PH.modifier_photo(pid, legende=txt.strip())
            self.charger()

    def _masquer(self):
        pid = self._photo_choisie()
        if pid is None:
            return
        l = [p for p in SD._photos_brutes(self._id_sortie()) if p["id"] == pid]
        SD.masquer(pid, not (l and l[0].get("masquee")))
        self.charger()

    def _retirer(self):
        pid = self._photo_choisie()
        if pid is None:
            return
        if QMessageBox.question(self, "Retirer la photo", "Retirer cette photo de la sortie ? (Le fichier d'origine n'est pas touché.)") \
                == QMessageBox.StandardButton.Yes:
            from data import photos_sorties as PH
            PH.supprimer_photo(pid)
            self.charger()

    # ---------- export ----------
    def _exporter(self):
        if not self.donnees or not self.vue:
            return
        if not SF.ffmpeg_disponible():
            QMessageBox.warning(self, "Export vidéo", "Le module imageio-ffmpeg manque : relance l'installateur pour l'ajouter.")
            return
        dlg = DialogueExport(self.donnees, self.r["leger"], self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        reg = dlg.valeurs()
        Exporteur(self, reg).demarrer()


class DialogueExport(QDialog):
    def __init__(self, donnees, leger, parent=None):
        super().__init__(parent)
        self.setWindowTitle("🎬 Exporter la vidéo")
        self.donnees = donnees
        f = QFormLayout(self)
        self.format = QComboBox()
        for k, (w, h, lib) in SF.FORMATS.items():
            self.format.addItem(lib, k)
        self.format.setCurrentIndex(self.format.findData("paysage_leger" if leger else "paysage"))
        self.duree = QComboBox()
        for d in SF.DUREES:
            self.duree.addItem(f"{d} s" if d < 60 else f"{d // 60} min", d)
        self.duree.setCurrentIndex(1)
        self.titre = QLineEdit(donnees["titre"])
        self.logo = QCheckBox("Logo Trail Hub")
        self.logo.setChecked(True)
        self.musique = QLineEdit()
        self.musique.setPlaceholderText("aucune")
        bm = QPushButton("Choisir un MP3…")
        bm.clicked.connect(self._musique)
        hm = QHBoxLayout()
        hm.addWidget(self.musique, 1)
        hm.addWidget(bm)
        self.dossier = QLineEdit(str(SF.dossier_films()))
        f.addRow("Format", self.format)
        f.addRow("Durée", self.duree)
        f.addRow("Titre", self.titre)
        f.addRow("", self.logo)
        f.addRow("Musique", hm)
        f.addRow("Dossier", self.dossier)
        n = QLabel("Spotify ne permet pas de mettre ses morceaux dans une vidéo : prends un MP3 de ton ordinateur. "
                   "La fabrication prend quelques minutes (plus longtemps sur un ordinateur ancien).")
        n.setWordWrap(True)
        f.addRow(n)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.button(QDialogButtonBox.StandardButton.Ok).setText("Fabriquer la vidéo")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def _musique(self):
        m, _ = QFileDialog.getOpenFileName(self, "Musique", str(Path.home()), "Musique (*.mp3 *.m4a *.aac *.wav)")
        if m:
            self.musique.setText(m)

    def valeurs(self):
        fmt = self.format.currentData()
        w, h, _ = SF.FORMATS[fmt]
        dossier = Path(self.dossier.text().strip() or SF.dossier_films())
        if str(dossier) != str(SF.dossier_films()):
            definir_parametre("survol_dossier_films", str(dossier))
        return {"format": fmt, "largeur": w, "hauteur": h, "duree": self.duree.currentData(),
                "titre": self.titre.text().strip(), "logo": self.logo.isChecked(),
                "musique": self.musique.text().strip() or None,
                "chemin": dossier / SF.nom_fichier(self.titre.text().strip() or self.donnees["titre"], self.donnees.get("date"), fmt)}


class Exporteur:
    """Rejoue le survol image par image dans une vue cachée à la taille du film, et écrit le MP4."""

    def __init__(self, fenetre, reg, fps=None, sur_fin=None):
        self.f = fenetre
        self.reg = reg
        self.fps = fps or (SF.FPS_LEGER if fenetre.r.get("leger") else SF.FPS)
        self.sur_fin = sur_fin
        self.annule = False
        self.vue = None
        self.ecrivain = None
        self.i = 0
        self.n = 0
        self.essais = 0

    def demarrer(self):
        opts = self.f._options({"titre": self.reg["titre"], "logo": self.reg["logo"], "dureeCible": self.reg["duree"]})
        self.vue = _vue_web(lambda *_: None)
        self.vue.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        self.vue.resize(self.reg["largeur"], self.reg["hauteur"])
        self.vue.show()
        self.vue.load(QUrl.fromLocalFile(str(_ecrire_html(html_survol(self.f.donnees, opts)))))
        self.prog = QProgressDialog("Préparation du film…", "Annuler", 0, 100, self.f)
        self.prog.setWindowTitle("🎬 Export du survol")
        self.prog.setMinimumDuration(0)
        self.prog.canceled.connect(self._annuler)
        self.prog.show()
        QTimer.singleShot(1500, self._attendre_pret)

    def _annuler(self):
        self.annule = True

    def _attendre_pret(self):
        if self.annule:
            return self._fin(False)
        def suite(pret):
            if pret:
                self.vue.page().runJavaScript(f"window.__sv.modeExport(true, {self.reg['duree']}); window.__sv.duree()", self._commencer)
            else:
                self.essais += 1
                if self.essais > 60:
                    return self._fin(False, "La carte n'a pas pu se charger.")
                QTimer.singleShot(500, self._attendre_pret)
        self.vue.page().runJavaScript("!!(window.__sv && window.__sv.pret())", suite)

    def _commencer(self, duree):
        try:
            duree = float(duree)
        except (TypeError, ValueError):
            return self._fin(False, "Le survol n'a pas démarré.")
        self.n = max(1, int(math.ceil(duree * self.fps)))
        self.prog.setMaximum(self.n)
        self.ecrivain = SF.Ecrivain(self.reg["chemin"], self.reg["largeur"], self.reg["hauteur"], self.fps)
        self._suivante()

    def _suivante(self):
        if self.annule:
            return self._fin(False)
        if self.i >= self.n:
            return self._fin(True)
        tf = self.i / self.fps
        self.vue.page().runJavaScript(f"window.__sv.preparerImage({tf:.4f}).then(() => {{ window.__svPret = {self.i}; }})")
        self.essais = 0
        QTimer.singleShot(15, self._attendre_image)

    def _attendre_image(self):
        def suite(v):
            if v == self.i:
                self._capturer()
            else:
                self.essais += 1
                QTimer.singleShot(15 if self.essais < 400 else 200, self._attendre_image)
        self.vue.page().runJavaScript("window.__svPret", suite)

    def _capturer(self):
        w, h = self.reg["largeur"], self.reg["hauteur"]
        img = self.vue.grab().toImage()
        if img.width() != w or img.height() != h:
            img = img.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        img = img.convertToFormat(QImage.Format.Format_RGB888)
        octets = bytes(img.constBits())
        ligne = img.bytesPerLine()
        if ligne != w * 3:
            octets = b"".join(octets[y * ligne: y * ligne + w * 3] for y in range(h))
        try:
            self.ecrivain.ajouter(octets)
        except Exception as e:
            return self._fin(False, str(e))
        self.i += 1
        self.prog.setValue(self.i)
        self.prog.setLabelText(f"Image {self.i} sur {self.n}…")
        QTimer.singleShot(0, self._suivante)

    def _fin(self, ok, message=None):
        try:
            self.prog.close()
        except Exception:
            pass
        chemin = None
        if self.ecrivain:
            if ok:
                chemin, duree = self.ecrivain.terminer(self.reg.get("musique"))
                try:
                    SD.enregistrer_film(self.f.athlete_id, self.f._id_sortie(), self.reg["titre"], chemin, self.reg["format"], duree)
                except Exception:
                    pass
            else:
                self.ecrivain.annuler()
        if self.vue:
            self.vue.close()
            self.vue.deleteLater()
        if self.sur_fin:
            self.sur_fin(ok, chemin, message)
        elif ok:
            self.f.etat.setText(f"✓ Vidéo enregistrée : {chemin}")
            QMessageBox.information(self.f, "Vidéo prête", f"La vidéo est enregistrée :\n{chemin}")
        elif message:
            self.f.etat.setText(f"Export interrompu : {message}")


# ------------------------------------------------------------------
# Ouvertures depuis le reste du logiciel
# ------------------------------------------------------------------

def _athlete_de(activite_id):
    from noyau.donnees import base
    l = base.lire_un("SELECT athlete_id FROM activites WHERE id=?", (activite_id,))
    return l[0] if l else None


def _montrer(f):
    _FENETRES[:] = [x for x in _FENETRES if _vivante(x)]
    _FENETRES.append(f)
    f.show()
    f.raise_()
    f.activateWindow()
    return f


def _vivante(w):
    try:
        w.isVisible()
        return True
    except RuntimeError:
        return False


def ouvrir_survol(athlete_id=None):
    return _montrer(SurvolFenetre(None, athlete_id))


def ouvrir_survol_sortie(activite_id, parent=None):
    if not SD.a_une_trace(activite_id):
        QMessageBox.information(parent, "Survol 3D", "Cette sortie n'a pas de tracé GPS : importe son fichier (FIT ou GPX) pour la voir en 3D.")
        return None
    return _montrer(SurvolFenetre(("sortie", activite_id), _athlete_de(activite_id)))


def ouvrir_survol_duel(activite_a, activite_b, parent=None):
    return _montrer(SurvolFenetre(("duel", activite_a, activite_b), _athlete_de(activite_a)))


def ouvrir_survol_parcours(parcours_id, athlete_id=None):
    return _montrer(SurvolFenetre(("parcours", parcours_id), athlete_id))


def ouvrir_survol_roadbook(roadbook_id, duree_visee_h=None, athlete_id=None):
    return _montrer(SurvolFenetre(("roadbook", roadbook_id, duree_visee_h), athlete_id))


def ouvrir_survol_gpx(chemin, athlete_id=None):
    return _montrer(SurvolFenetre(("gpx", str(chemin)), athlete_id))
