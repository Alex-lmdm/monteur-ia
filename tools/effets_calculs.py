#!/usr/bin/env python3
"""EFFETS, CALCULS D'IMAGE : ce que certains effets de la bibliothèque calculent image par image avant
le montage. Lancé par tools/effets.py avec le Python de .effets-venv/ (numpy, OpenCV, Pillow), jamais
à la main.

    <python de .effets-venv> tools/effets_calculs.py plaque|gravure|trame|ascii|deux|poussiere <dossier> [instant]

<dossier> = le petit projet de l'effet (work/effets/NN-slug/ du Reel) : il lit assets/passage.mp4 (et
assets/passage-detoure.webm, la personne détourée) et écrit à côté :
  plaque    assets/passage-plaque.jpg : la pièce vide, sans la personne (décor réellement filmé là où
            elle bouge, rempli en douceur là où elle ne bouge jamais) ;
  gravure   assets/passage-gravure.mp4 : portrait gravé (billet de banque) ;
  trame     assets/passage-trame.mp4 : trame d'imprimerie (une de journal) ;
  ascii     assets/passage-ascii.mp4 : l'image en caractères de code ;
  deux      assets/passage-deux.mp4 : tramage en deux couleurs de la marque ;
  poussiere assets/passage-poussiere.webm : la personne part en poussière à partir de <instant> s.
Tout passe image par image (lecture et écriture en flux) : un passage long ne remplit pas la mémoire.
Aucun hasard libre : les graines sont fixes, deux calculs donnent la même vidéo.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
MAISON = Path(__file__).resolve().parent.parent


def flux(chemin: Path, alpha: bool = False, rgba: bool = False):
    """Images d'une vidéo, une à une : BGR, canal alpha (gris) ou RGBA d'une vidéo transparente."""
    if alpha or rgba:
        cmd = ["ffmpeg", "-v", "error", "-c:v", "libvpx-vp9", "-i", str(chemin)]
        cmd += (["-vf", "alphaextract,format=gray", "-pix_fmt", "gray"] if alpha else ["-pix_fmt", "rgba"])
        taille = W * H * (1 if alpha else 4)
    else:
        cmd, taille = ["ffmpeg", "-v", "error", "-i", str(chemin), "-map", "0:v:0", "-pix_fmt", "bgr24"], W * H * 3
    p = subprocess.Popen([*cmd, "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    forme = (H, W) if alpha else (H, W, 4 if rgba else 3)
    while True:
        brut = p.stdout.read(taille)
        if len(brut) < taille:
            break
        yield np.frombuffer(brut, np.uint8).reshape(forme)
    p.stdout.close()
    p.wait()


class Ecriture:
    """Encode les images au fil de l'eau : MP4 (BGR) ou WebM VP9 transparent (RGBA)."""

    def __init__(self, sortie: Path, rgba: bool = False):
        enc = (["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "6M", "-auto-alt-ref", "0"] if rgba else
               ["-c:v", "libx264", "-crf", "16", "-keyint_min", "30", "-pix_fmt", "yuv420p"])
        self.sortie = sortie
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba" if rgba else "bgr24",
                                   "-s", f"{W}x{H}", "-r", "30", "-i", "-", *enc, "-g", "30", str(sortie)], stdin=subprocess.PIPE)

    def image(self, im) -> None:
        self.p.stdin.write(np.clip(im, 0, 255).astype(np.uint8).tobytes())

    def fin(self) -> None:
        self.p.stdin.close()
        if self.p.wait():
            sys.exit(f"ERREUR : ffmpeg n'a pas pu écrire {self.sortie.name}.")
        print(f"• {self.sortie.name} écrit")


def hexa(c: str):
    c = c.lstrip("#")
    return np.array([int(c[4:6], 16), int(c[2:4], 16), int(c[0:2], 16)], np.float32)  # BGR


def marque(d: Path):
    """Fond et accent de la marque, lus dans le brand/tokens.css du projet de l'effet (jamais en dur)."""
    css = (d / "brand/tokens.css").read_text(encoding="utf-8")

    def var(n):
        i = css.index(f"--{n}:")
        return css[i:].split(":", 1)[1].split(";")[0].strip()
    return var("brand-bg"), var("brand-accent")


def plaque(d: Path) -> None:
    a = d / "assets"
    noyau = np.ones((5, 5), np.uint8)
    somme = np.zeros((H, W, 3), np.float32)
    nb = np.zeros((H, W), np.float32)
    premiere = None
    for i, (f, al) in enumerate(zip(flux(a / "passage.mp4"), flux(a / "passage-detoure.webm", alpha=True))):
        if premiere is None:
            premiere = f.copy()
        if i % 2:
            continue
        # chaque pixel du décor est pris dans les images où la personne ne le cache pas
        cache = cv2.dilate((al > 4).astype(np.uint8), noyau, iterations=18)
        vis = (cache == 0).astype(np.float32)
        somme += f.astype(np.float32) * vis[..., None]
        nb += vis
    if premiere is None:
        sys.exit("ERREUR : passage illisible pour la plaque.")
    vu = nb > 0
    img = np.where(vu[..., None], somme / np.maximum(nb, 1)[..., None], premiere).astype(np.uint8)
    masque = cv2.dilate((~vu).astype(np.uint8) * 255, noyau, iterations=2)
    # ce que la personne cache toujours : inpainting à 1/6 de la taille (remplissage doux, sans motif)
    k = 6
    petit = cv2.resize(img, (W // k, H // k), interpolation=cv2.INTER_AREA)
    pm = cv2.resize(masque, (W // k, H // k), interpolation=cv2.INTER_NEAREST)
    rempli = cv2.GaussianBlur(cv2.inpaint(petit, pm, 25, cv2.INPAINT_NS), (0, 0), 2.5)
    grand = cv2.resize(rempli, (W, H), interpolation=cv2.INTER_CUBIC)
    bord = cv2.GaussianBlur(masque, (0, 0), 18).astype(np.float32)[..., None] / 255.0
    out = (img.astype(np.float32) * (1 - bord) + grand.astype(np.float32) * bord).astype(np.uint8)
    cv2.imwrite(str(a / "passage-plaque.jpg"), out, [cv2.IMWRITE_JPEG_QUALITY, 94])
    print("• passage-plaque.jpg écrit (la pièce sans la personne)")


yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)


def gravure(d: Path) -> None:
    a = d / "assets"
    papier, encre = hexa("#efe8d4"), hexa("#24513a")
    phase1 = (yy + 0.00045 * (xx - 480) ** 2) / 9.0         # lignes légèrement courbes, comme un burin
    phase2 = (0.5 * xx + 0.866 * yy) / 7.0                  # hachures croisées des ombres profondes
    l1, l2 = 0.5 + 0.5 * np.cos(2 * np.pi * phase1), 0.5 + 0.5 * np.cos(2 * np.pi * phase2)
    e = Ecriture(a / "passage-gravure.mp4")
    for f, al in zip(flux(a / "passage.mp4"), flux(a / "passage-detoure.webm", alpha=True)):
        g = cv2.GaussianBlur(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255, (0, 0), 1.2)
        sombre = np.clip((1 - g - 0.08) * 1.5, 0, 1) * (al.astype(np.float32) / 255)
        ink = (l1 < sombre) | ((sombre > 0.62) & (l2 < (sombre - 0.62) * 1.6))
        e.image(np.where(ink[..., None], encre, papier))
    e.fin()


def trame(d: Path) -> None:
    a = d / "assets"
    papier, encre, s = hexa("#ece6d6"), hexa("#151515"), 11.0
    u, v = (xx + yy) / (s * 1.4142), (xx - yy) / (s * 1.4142)
    dist = np.sqrt((u - np.floor(u) - 0.5) ** 2 + (v - np.floor(v) - 0.5) ** 2)
    e = Ecriture(a / "passage-trame.mp4")
    for f in flux(a / "passage.mp4"):
        g = cv2.GaussianBlur(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255, (0, 0), 4)
        r = 0.62 * np.sqrt(1 - np.clip((g - 0.12) * 1.25, 0, 1))
        e.image(np.where((dist < r)[..., None], encre, papier))
    e.fin()


def police_code():
    """Menlo gras sur Mac (le rendu de la galerie) ; ailleurs, Courier Prime livrée avec Monteur IA."""
    for chemin, index in (("/System/Library/Fonts/Menlo.ttc", 1), (str(MAISON / "assets/fonts/CourierPrime-Bold.ttf"), 0)):
        if Path(chemin).exists():
            return ImageFont.truetype(chemin, 21, index=index)
    return ImageFont.load_default()


def ascii_(d: Path) -> None:
    a = d / "assets"
    fond = hexa(marque(d)[0])
    rampe = " .,:;i1tfLCG08@"
    police, cw, ch = police_code(), 12, 20
    glyphes = []
    for c in rampe:
        im = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(im).text((0, -2), c, font=police, fill=255)
        glyphes.append(np.array(im, np.float32) / 255)
    glyphes = np.stack(glyphes)
    cols, lignes = W // cw, H // ch
    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(6, 6))
    e = Ecriture(a / "passage-ascii.mp4")
    for f in flux(a / "passage.mp4"):
        petit = cv2.resize(f, (cols, lignes), interpolation=cv2.INTER_AREA).astype(np.float32)
        lum = clahe.apply(cv2.cvtColor(petit.astype(np.uint8), cv2.COLOR_BGR2GRAY)).astype(np.float32) / 255
        idx = np.clip(lum * (len(rampe) - 1), 0, len(rampe) - 1).round().astype(int)
        masque = glyphes[idx].transpose(0, 2, 1, 3).reshape(lignes * ch, cols * cw)
        couleur = np.repeat(np.repeat(np.clip(petit * 1.45 + 25, 0, 255), ch, 0), cw, 1)
        img = np.zeros((H, W, 3), np.float32) + fond
        img[: lignes * ch, : cols * cw] = fond * (1 - masque[..., None]) + couleur * masque[..., None]
        e.image(img)
    e.fin()


def deux(d: Path) -> None:
    a = d / "assets"
    fond, accent = (hexa(c) for c in marque(d))
    bayer = np.array([[0, 32, 8, 40, 2, 34, 10, 42], [48, 16, 56, 24, 50, 18, 58, 26], [12, 44, 4, 36, 14, 46, 6, 38],
                      [60, 28, 52, 20, 62, 30, 54, 22], [3, 35, 11, 43, 1, 33, 9, 41], [51, 19, 59, 27, 49, 17, 57, 25],
                      [15, 47, 7, 39, 13, 45, 5, 37], [63, 31, 55, 23, 61, 29, 53, 21]], np.float32) / 64
    p = 4
    h, w = H // p, W // p
    seuil = np.tile(bayer, (h // 8 + 1, w // 8 + 1))[:h, :w]
    e = Ecriture(a / "passage-deux.mp4")
    for f in flux(a / "passage.mp4"):
        g = cv2.cvtColor(cv2.resize(f, (w, h), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
        clair = (np.clip((g - 0.15) * 1.3, 0, 1) > seuil).astype(np.float32)
        clair = cv2.resize(clair, (W, H), interpolation=cv2.INTER_NEAREST)
        e.image(fond * (1 - clair[..., None]) + accent * clair[..., None])
    e.fin()


def poussiere(d: Path, t0: float) -> None:
    """Chaque bloc de 3 px de la silhouette part à son instant (de droite à gauche, un peu de désordre
    tiré d'une graine fixe) ; avant, il vit avec la vidéo, ensuite il s'envole en s'effaçant."""
    a = d / "assets"
    b, balayage, vie = 3, 1.0, 1.25
    union = None
    for al in flux(a / "passage-detoure.webm", alpha=True):       # 1er passage : où la personne passe
        union = al > 20 if union is None else (union | (al > 20))
    if union is None:
        sys.exit("ERREUR : personne détourée illisible.")
    gh, gw = H // b, W // b
    ublocs = cv2.resize(union.astype(np.uint8), (gw, gh), interpolation=cv2.INTER_AREA) > 0
    ys, xs = np.nonzero(ublocs)
    rng = np.random.default_rng(1234)
    xn = (xs - xs.min()) / max(1, xs.max() - xs.min())
    yn = (ys - ys.min()) / max(1, ys.max() - ys.min())
    depart = t0 + balayage * (1 - xn) * 0.85 + 0.15 * yn + rng.random(len(xs)) * 0.35
    vx, vy = 650 + rng.random(len(xs)) * 700, -(150 + rng.random(len(xs)) * 380)
    phase = rng.random(len(xs)) * 6.28
    couleur = np.zeros((len(xs), 4), np.float32)
    capte = np.zeros(len(xs), bool)
    depart_px = np.full((gh, gw), 99.0, np.float32)
    depart_px[ys, xs] = depart
    depart_plein = cv2.resize(depart_px, (W, H), interpolation=cv2.INTER_NEAREST)
    e = Ecriture(a / "passage-poussiere.webm", rgba=True)
    for i, im in enumerate(flux(a / "passage-detoure.webm", rgba=True)):  # 2e passage : l'envol
        t = i / 30
        img = im.astype(np.float32)
        vivant = img.copy()
        vivant[..., 3] *= (depart_plein > t)
        neufs = (~capte) & (depart <= t)
        if neufs.any():                                     # ils gardent la couleur de cette image-là
            couleur[neufs] = img[ys[neufs] * b + 1, xs[neufs] * b + 1]
            capte |= neufs
        actifs = capte & (t - depart < vie) & (couleur[:, 3] > 60)
        acc = np.zeros((H, W, 4), np.float32)
        if actifs.any():
            tau = t - depart[actifs]
            px = xs[actifs] * b + vx[actifs] * tau ** 1.6 + 18 * np.sin(phase[actifs] + tau * 6)
            py = ys[actifs] * b + vy[actifs] * tau ** 1.3 + 14 * np.cos(phase[actifs] + tau * 5)
            c = couleur[actifs].copy()
            c[:, 3] *= np.clip(1 - tau / vie, 0, 1) ** 1.3
            ix, iy = px.astype(int), py.astype(int)
            for dx in range(2):
                for dy in range(2):
                    xx_, yy_ = ix + dx, iy + dy
                    ok = (xx_ >= 0) & (xx_ < W) & (yy_ >= 0) & (yy_ < H)
                    acc[yy_[ok], xx_[ok]] = np.maximum(acc[yy_[ok], xx_[ok]], c[ok])
        a_p = acc[..., 3:4] / 255
        rgb = acc[..., :3] * a_p + vivant[..., :3] * (vivant[..., 3:4] / 255) * (1 - a_p)
        alpha = np.clip(acc[..., 3:4] + vivant[..., 3:4] * (1 - a_p), 0, 255)
        rgb = np.where(alpha > 0, rgb / np.maximum(alpha / 255, 1e-3), 0)
        e.image(np.concatenate([rgb, alpha], -1))
    e.fin()


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    quoi, dossier = sys.argv[1], Path(sys.argv[2])
    calculs = {"plaque": plaque, "gravure": gravure, "trame": trame, "ascii": ascii_, "deux": deux}
    if quoi == "poussiere":
        poussiere(dossier, float(sys.argv[3]) if len(sys.argv) > 3 else 1.0)
    elif quoi in calculs:
        calculs[quoi](dossier)
    else:
        sys.exit(f"calcul inconnu : {quoi}")
