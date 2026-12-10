"""
Survol 3D — écriture du film MP4 (H.264) à partir des images capturées,
avec une musique facultative (MP3 de l'ordinateur), coupée à la longueur
du film et adoucie sur les 3 dernières secondes.

ffmpeg vient du module imageio-ffmpeg (fourni, rien à installer à part).
"""

import subprocess
from pathlib import Path

FORMATS = {
    "paysage": (1920, 1080, "Paysage 16:9 (ordinateur, YouTube)"),
    "vertical": (1080, 1920, "Vertical 9:16 (stories du téléphone)"),
    "paysage_leger": (1280, 720, "Paysage léger 1280 × 720 (ordinateur ancien)"),
}
DUREES = (30, 60, 120)
FPS = 25
FPS_LEGER = 20


def ffmpeg_disponible():
    try:
        import imageio_ffmpeg
        return Path(imageio_ffmpeg.get_ffmpeg_exe()).exists()
    except Exception:
        return False


def dossier_films():
    from data.database import obtenir_parametre
    d = obtenir_parametre("survol_dossier_films", "") or str(Path.home() / "Documents" / "Trail Master Hub Pro" / "Films")
    p = Path(d)
    p.mkdir(parents=True, exist_ok=True)
    return p


def nom_fichier(titre, date="", format_="paysage"):
    import re
    base = re.sub(r"[^\w\- ]+", "", f"{str(date)[:10]} {titre}".strip(), flags=re.UNICODE).strip().replace(" ", "_")
    return f"Survol_{base or 'sortie'}{'_vertical' if format_ == 'vertical' else ''}.mp4"


class Ecrivain:
    """Reçoit les images une à une (octets RGB, largeur × hauteur × 3)."""

    def __init__(self, chemin, largeur, hauteur, fps=FPS):
        import imageio_ffmpeg
        self.chemin = Path(chemin)
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        self.taille = (largeur, hauteur)
        self.fps = fps
        self.n = 0
        self._tmp = self.chemin.with_suffix(".sans_son.mp4")
        self._gen = imageio_ffmpeg.write_frames(str(self._tmp), (largeur, hauteur), fps=fps, codec="libx264",
                                                quality=None, bitrate=None, pix_fmt_in="rgb24",
                                                pix_fmt_out="yuv420p",
                                                output_params=["-preset", "veryfast", "-crf", "20", "-movflags", "+faststart"],
                                                macro_block_size=2)
        self._gen.send(None)

    def ajouter(self, rgb):
        if len(rgb) != self.taille[0] * self.taille[1] * 3:
            raise ValueError("Image de mauvaise taille.")
        self._gen.send(rgb)
        self.n += 1

    def annuler(self):
        try:
            self._gen.close()
        finally:
            for f in (self._tmp, self.chemin):
                try:
                    f.unlink()
                except OSError:
                    pass

    def terminer(self, musique=None):
        self._gen.close()
        duree = self.n / self.fps
        if musique and Path(musique).exists():
            import imageio_ffmpeg
            fondu = max(0.0, duree - 3)
            cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(self._tmp), "-i", str(musique),
                   "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                   "-af", f"afade=t=out:st={fondu:.2f}:d=3", "-shortest", str(self.chemin)]
            r = subprocess.run(cmd, capture_output=True)
            if r.returncode == 0:
                self._tmp.unlink(missing_ok=True)
                return self.chemin, duree
        self._tmp.replace(self.chemin)
        return self.chemin, duree
