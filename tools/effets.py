#!/usr/bin/env python3
"""EFFETS : pose un effet de la bibliothèque (80 effets, galerie de la formation, module Templates) sur
une section du Reel. Fiche de l'IA : skill motion-design, references/effets.md.

    python3 tools/effets.py liste [mot]                         # les effets (ou ceux qui contiennent « mot »)
    python3 tools/effets.py preparer <N|nom> --section <id>     # ou --debut <s> --fin <s>
            [--cadrage decor|plein] [--instant <s>] [--avatar <image>] [--remplacer]
    python3 tools/effets.py rendre <N|nom> [--qualite standard|high]

preparer : work/effets/NN-slug/ devient un petit projet HyperFrames autonome : le modèle de l'effet
(templates/effets/, testé et rendu tel quel dans la galerie), le passage du Reel (assets/passage.mp4,
cadré comme la vidéo filmée) et ce que l'effet calcule avant le montage (personne détourée, pièce
vide, suivi de la tête, vidéo stylisée, forme d'onde, rampe de vitesse, photo de profil). Affiche
les mots du passage avec leurs instants : on recale ensuite les instants et les textes du modèle.
rendre : rendu du petit projet, ré-encodé pour le montage (une image clé par seconde), dans
assets/video/effet-NN-vK.mp4, une planche de contrôle à regarder, et la ligne de la table des
sections qui pose le clip ({"media": …} : une vidéo native du master, comme un b-roll).

Les calculs d'image (pièce vide, styles, poussière) tournent dans .effets-venv/ de la maison
(numpy, OpenCV, Pillow), installé tout seul au premier effet qui en a besoin.
"""
from __future__ import annotations

import argparse
import array
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lieux import MAISON, config, reel  # noqa: E402

CATALOGUE = MAISON / "templates" / "effets.json"
MODELES = MAISON / "templates" / "effets"
VENV = MAISON / ".effets-venv"
CALCULS = Path(__file__).resolve().parent / "effets_calculs.py"
FPS = 30
ENCODE = ["-c:v", "libx264", "-crf", "12", "-preset", "medium", "-g", "30", "-keyint_min", "30", "-pix_fmt", "yuv420p"]
# MONTEUR_HYPERFRAMES : une autre commande hyperframes (tests, installation à part), comme build_faces.py.
HF = shlex.split(os.environ.get("MONTEUR_HYPERFRAMES") or "npx --no-install hyperframes")
TEMOIN = 5.2   # durée de la vidéo témoin de la galerie : les instants des modèles s'y réfèrent


def arret(msg: str) -> None:
    sys.exit(f"ERREUR : {msg}")


def lancer(cmd, quoi: str, cwd=None) -> subprocess.CompletedProcess:
    r = subprocess.run([str(c) for c in cmd], capture_output=True, encoding="utf-8", errors="replace", cwd=cwd)
    if r.returncode:
        print((r.stderr or r.stdout)[-1500:])
        arret(f"{quoi} a échoué.")
    return r


def binaire(cmd, quoi: str) -> bytes:
    r = subprocess.run([str(c) for c in cmd], capture_output=True)
    if r.returncode:
        print(r.stderr.decode("utf-8", "replace")[-1500:])
        arret(f"{quoi} a échoué.")
    return r.stdout


def plat(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def catalogue() -> list:
    if not CATALOGUE.exists():
        arret("templates/effets.json introuvable : mets Monteur IA à jour (MISE-A-JOUR.md).")
    return json.loads(CATALOGUE.read_text(encoding="utf-8"))["effets"]


def trouver(quoi: str) -> dict:
    effets = catalogue()
    if quoi.strip().isdigit():
        for e in effets:
            if e["n"] == int(quoi):
                return e
        arret(f"aucun effet n° {quoi} (1 à {len(effets)}).")
    cle = plat(quoi)
    exacts = [e for e in effets if plat(e["nom"]) == cle or e["slug"] == cle]
    proches = exacts or [e for e in effets if cle in plat(e["nom"]) or cle in e["slug"]]
    if len(proches) == 1:
        return proches[0]
    if not proches:
        arret(f"aucun effet ne s'appelle « {quoi} » : python3 tools/effets.py liste")
    arret(f"« {quoi} » peut être : " + ", ".join(f"{e['n']} ({e['nom']})" for e in proches))


def nom_dossier(e: dict) -> str:
    return f"{e['n']:02d}-{e['slug']}"


# ------------------------------------------------------------------------------------------- liste
def liste(mot: str | None) -> None:
    effets = catalogue()
    famille = None
    for e in effets:
        texte = plat(f"{e['nom']} {e['famille']} {e['voit']}")
        if mot and plat(mot) not in texte:
            continue
        if e["famille"] != famille:
            famille = e["famille"]
            print(f"\n{famille}")
        prepa = f"  [{', '.join(e['prepa'])}]" if e["prepa"] else ""
        print(f"  {e['n']:>2}  {e['nom']} : {e['voit']}{prepa}")


# ---------------------------------------------------------------------------------------- preparer
def bornes(r: Path, args) -> dict:
    """Début et fin du passage en images du rendu, depuis une section du Reel ou des instants."""
    info = {}
    if args.section:
        try:
            import sections  # noqa: E402  (la table des sections de CE Reel)
        except SystemExit:
            raise
        except Exception as e:  # noqa: BLE001
            arret(f"table des sections illisible (tools/sections.py) : {e}")
        trouvees = [s for s in sections.sections() if s["id"] == args.section]
        if not trouvees:
            arret(f"aucune section « {args.section} » dans tools/sections.py ("
                  + ", ".join(s["id"] for s in sections.sections()) + ").")
        s = trouvees[0]
        debut, fin = s["start"], s["end"]
        info = {"section": s["id"], "prises": s["takes"]}
    elif args.debut is not None and args.fin is not None:
        debut, fin = args.debut, args.fin
    else:
        arret("dis sur quel passage poser l'effet : --section <id> (tools/sections.py), ou --debut <s> --fin <s>.")
    a, b = round(debut * FPS), round(fin * FPS)
    if b - a < 15:
        arret("passage trop court pour un effet (une demi-seconde au moins).")
    return {**info, "image_debut": a, "images": b - a, "debut": a / FPS, "duree": (b - a) / FPS}


def source_et_zone(r: Path, cadrage: str):
    """La vidéo filmée la plus nette (dérush pleine résolution, sinon base.mp4) et la zone à garder."""
    import cadrage as cd  # noqa: E402
    base = r / "assets/video/base.mp4"
    if not base.exists():
        arret("assets/video/base.mp4 introuvable : fais d'abord le dérush.")
    src, k = base, 1.0
    try:
        import sections  # noqa: E402
        src, k, _ = cd.face_source(r, base, sections.CUTS, sections.DURATION)
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001  (table des sections pas encore remplie : base.mp4 suffit)
        pass
    montage = config().get("montage") or {}
    crop = cd.crops(montage)[1] if cadrage == "plein" else cd.crop_decor(montage)
    w, h = round(1080 * k), round(1920 * k)
    zone = cd.scale_crop(crop, k, w, h) if crop else f"{w}:{h}:0:0"
    return src, zone


def couper(src: Path, zone: str, debut: float, images: int, sortie: Path, son: bool = True) -> None:
    cmd = ["ffmpeg", "-y", "-v", "error", "-ss", f"{debut:.4f}", "-i", src, "-map", "0:v:0"]
    if son:
        cmd += ["-map", "0:a:0?", "-c:a", "aac", "-b:a", "160k"]
    cmd += ["-vf", f"crop={zone},scale=1080:1920:flags=lanczos,setsar=1,fps=30", "-frames:v", str(images),
            "-t", f"{images / FPS:.4f}", *ENCODE, sortie]
    lancer(cmd, "la découpe du passage (ffmpeg)")


def python_calculs() -> Path:
    py = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if py.exists():
        return py
    print("• première fois : installation des outils de calcul d'image (numpy, OpenCV, Pillow), une à deux minutes…")
    lancer([sys.executable, "-m", "venv", VENV], "la création de .effets-venv/")
    lancer([py, "-m", "pip", "install", "-q", "--disable-pip-version-check", "numpy", "opencv-python-headless", "pillow"],
           "l'installation de numpy, OpenCV et Pillow (connexion internet ?)")
    return py


def calcul(d: Path, quoi: str, *extra) -> None:
    print(f"• calcul : {quoi}…")
    r = subprocess.run([str(python_calculs()), str(CALCULS), quoi, str(d), *map(str, extra)],
                       encoding="utf-8", errors="replace", capture_output=True)
    print((r.stdout or "").strip())
    if r.returncode:
        print((r.stderr or "")[-1500:])
        arret(f"le calcul « {quoi} » a échoué.")


def detourer(d: Path) -> None:
    out = d / "assets/passage-detoure.webm"
    print("• détourage de la personne (environ 8 s de calcul par seconde de passage ; la première fois, "
          "téléchargement du modèle de 170 Mo)…")
    r = subprocess.run([*HF, "remove-background", str(d / "assets/passage.mp4"), "-o", str(out), "--quality", "best"],
                       capture_output=True, encoding="utf-8", errors="replace", cwd=MAISON)
    if r.returncode or not out.exists():
        print((r.stderr or r.stdout)[-1500:])
        arret("le détourage a échoué (hyperframes remove-background). Relance ; si ça persiste, choisis un effet "
              "sans détourage.")


def suivi(d: Path) -> list:
    """Le haut du crâne et le centre de la tête, 15 fois par seconde, lus dans la personne détourée."""
    w, h, k = 270, 480, 4
    brut = binaire(["ffmpeg", "-v", "error", "-c:v", "libvpx-vp9", "-i", d / "assets/passage-detoure.webm",
                    "-vf", f"alphaextract,format=gray,fps=15,scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                   "le suivi de la tête")
    images = [brut[i:i + w * h] for i in range(0, len(brut) - w * h + 1, w * h)]
    if not images:
        arret("suivi de la tête : personne détourée illisible.")
    # le centre de la personne (moitié haute de la 1re image) : la tête est au-dessus, les mains sur les côtés
    xs = [x for y in range(int(h * 0.4)) for x in range(w) if images[0][y * w + x] > 128]
    centre = sorted(xs)[len(xs) // 2] if xs else w // 2
    g, dr = max(0, centre - 47), min(w, centre + 48)
    points = []
    for im in images:
        haut = next((y for y in range(h) if max(im[y * w + g:y * w + dr]) > 128), points[-1][1] if points else h // 4)
        zone = [x for y in range(haut, min(h, haut + 40)) for x in range(g, dr) if im[y * w + x] > 128]
        cx = sum(zone) / len(zone) if zone else (points[-1][0] if points else centre)
        points.append([cx, haut])
    lisses = []
    for i in range(len(points)):
        voisins = points[max(0, i - 2):i + 3]
        lisses.append([round(i / 15, 3), round(k * sum(p[0] for p in voisins) / len(voisins)),
                       round(k * sum(p[1] for p in voisins) / len(voisins))])
    return lisses


def onde(d: Path, n: int) -> list:
    """La vraie forme d'onde de la voix du passage : n barres de 0 à 1."""
    pcm = binaire(["ffmpeg", "-v", "error", "-i", d / "assets/passage.mp4", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                  "la forme d'onde")
    a = array.array("h", pcm[: len(pcm) // 2 * 2])
    if sys.byteorder == "big":
        a.byteswap()
    pas = max(1, len(a) // n)
    v = [sum(abs(x) for x in a[i * pas:(i + 1) * pas]) / pas for i in range(n)]
    m = max(v) or 1
    return [round(max(0.12, (x / m) ** 0.8), 3) for x in v]


def rampe(src: Path, zone: str, debut: float, duree: float, images: int, sortie: Path) -> str:
    """Accéléré puis ralenti, dans les proportions de la galerie : normal, ×3, ×0,35, normal."""
    s1, s2, s3 = 0.2308 * duree, 0.4615 * duree, 0.0942 * duree
    s4 = duree - s1 - s2 / 3 - s3 / 0.35
    total = s1 + s2 + s3 + s4
    b, c, e = s1 + s2, s1 + s2 + s3, total
    filtre = (f"[0:v]crop={zone},scale=1080:1920:flags=lanczos,setsar=1,fps=30,split=4[a][b][c][d];"
              f"[a]trim=0:{s1:.4f},setpts=PTS-STARTPTS[s1];"
              f"[b]trim={s1:.4f}:{b:.4f},setpts=(PTS-STARTPTS)/3[s2];"
              f"[c]trim={b:.4f}:{c:.4f},setpts=(PTS-STARTPTS)/0.35,minterpolate=fps=30:mi_mode=blend[s3];"
              f"[d]trim={c:.4f}:{e:.4f},setpts=PTS-STARTPTS[s4];"
              "[s1][s2][s3][s4]concat=n=4:v=1:a=0,fps=30")
    lancer(["ffmpeg", "-y", "-v", "error", "-ss", f"{debut:.4f}", "-t", f"{total + 0.2:.4f}", "-i", src, "-an",
            "-filter_complex", filtre, "-frames:v", str(images), *ENCODE, sortie], "la rampe de vitesse (ffmpeg)")
    t2, t3 = s1 + s2 / 3, s1 + s2 / 3 + s3 / 0.35
    return f"normal jusqu'à {s1:.2f} s, accéléré ×3 jusqu'à {t2:.2f} s, ralenti jusqu'à {t3:.2f} s, puis normal"


def marque(d: Path) -> tuple[str, str]:
    css = (d / "brand/tokens.css").read_text(encoding="utf-8") if (d / "brand/tokens.css").exists() else ""

    def var(n, defaut):
        m = re.search(rf"--{n}:\s*([^;]+);", css)
        return m.group(1).strip() if m else defaut
    return var("brand-bg", "#202022"), var("brand-accent", "#FFEE00")


def avatar(d: Path, image: str | None, nom: str) -> tuple[str, bool]:
    """La photo de profil des interfaces (commentaire, post, note vocale) : celle du client, sinon un rond
    à son initiale aux couleurs de la marque."""
    candidats = [Path(image).expanduser()] if image else [
        MAISON / "assets" / dossier / f"{base}.{ext}" for dossier in ("logos", "images")
        for base in ("avatar", "photo-profil", "profil") for ext in ("png", "jpg", "jpeg", "webp")]
    for c in candidats:
        if c.is_file():
            dest = d / "assets/medias" / f"avatar{c.suffix.lower()}"
            shutil.copy2(c, dest)
            return dest.name, True
    if image:
        arret(f"photo introuvable : {image}")
    fond, accent = marque(d)
    lettre = (nom.strip()[:1] or "T").upper()
    (d / "assets/medias/avatar.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        f'<rect width="100" height="100" fill="{accent}"/><text x="50" y="67" text-anchor="middle" '
        f'font-family="Arial, Helvetica, sans-serif" font-weight="700" font-size="50" fill="{fond}">{lettre}</text></svg>',
        encoding="utf-8")
    return "avatar.svg", False


def identite() -> dict:
    b = config().get("brand") or {}
    handle = (b.get("handle") or "").lstrip("@").strip()
    nom = (b.get("name") or b.get("firstName") or "").strip()
    return {"HANDLE": handle or "toncompte", "NOM": nom or handle or "Ton nom", "NICHE": (b.get("niche") or "").strip()
            or "Créateur de contenu"}


def mots_du_passage(debut: float, fin: float) -> list | None:
    try:
        import sections  # noqa: E402
        f = sections.CUTS_PATH.with_name(sections.CUTS_PATH.name.replace("_cuts.json", "_words.json"))
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001
        return None
    if not f.exists():
        return None
    brut = json.loads(f.read_text(encoding="utf-8"))
    brut = brut.get("words", brut) if isinstance(brut, dict) else brut
    out = []
    for m in brut:
        t, mot = float(m.get("start", 0)), m.get("w") or m.get("word") or m.get("text") or ""
        if debut - 0.01 <= t < fin:
            out.append({"mot": mot.strip(), "debut": round(t - debut, 3), "fin": round(float(m.get("end", t)) - debut, 3)})
    return out


def preparer(args) -> None:
    r = reel()
    e = trouver(args.effet)
    d = r / "work" / "effets" / nom_dossier(e)
    if d.exists() and not args.remplacer:
        arret(f"{d.relative_to(r)} existe déjà (retouches en cours ?). Pour repartir du modèle : --remplacer.")
    b = bornes(r, args)
    src, zone = source_et_zone(r, args.cadrage)
    if d.exists():
        shutil.rmtree(d)
    (d / "assets/vendor").mkdir(parents=True)
    shutil.copytree(MODELES / "medias", d / "assets/medias")
    shutil.copytree(r / "brand" if (r / "brand/tokens.css").exists() else MAISON / "brand", d / "brand")
    gsap = next((p for p in (r / "assets/vendor/gsap.min.js", MAISON / "assets/vendor/gsap.min.js") if p.exists()), None)
    if gsap is None:
        arret("gsap.min.js introuvable (assets/vendor/) : lance node scripts/sync.mjs dans le dossier Monteur IA.")
    shutil.copy2(gsap, d / "assets/vendor/gsap.min.js")
    if (MAISON / "hyperframes.json").exists():
        shutil.copy2(MAISON / "hyperframes.json", d / "hyperframes.json")

    print(f"• effet {e['n']} · {e['nom']} : passage de {b['debut']:.2f} s, {b['duree']:.2f} s"
          + (f" (section {b['section']})" if b.get("section") else ""))
    couper(src, zone, b["debut"], b["images"], d / "assets/passage.mp4")
    html = (MODELES / f"{nom_dossier(e)}.html").read_text(encoding="utf-8")
    notes = []
    prepa = e["prepa"]
    if "detourage" in prepa:
        detourer(d)
    if "plaque" in prepa:
        calcul(d, "plaque")
    if "suivi" in prepa:
        points = suivi(d)
        html = re.sub(r"const SUIVI = \[.*?\];", "const SUIVI = " + json.dumps(points) + ";", html, count=1)
        notes.append(f"suivi de la tête : {len(points)} positions (haut du crâne vers y={min(p[2] for p in points)})")
    if "poussiere" in prepa:
        t0 = args.instant if args.instant is not None else round(b["duree"] * 0.5, 2)
        calcul(d, "poussiere", t0)
        notes.append(f"la personne part en poussière à {t0:.2f} s (puis environ 2 s d'envol)")
    for style in ("gravure", "trame", "ascii", "deux"):
        if style in prepa:
            calcul(d, style)
    if "arret" in prepa:
        t = args.instant if args.instant is not None else round(b["duree"] * 0.4, 2)
        lancer(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", d / "assets/passage.mp4", "-frames:v", "1",
                "-update", "1", "-q:v", "2", d / "assets/passage-arret.jpg"], "l'image figée")
        notes.append(f"image figée prise à {t:.2f} s (--instant pour une autre)")
    if "sticker" in prepa:
        t = args.instant if args.instant is not None else round(b["duree"] * 0.25, 2)
        lancer(["ffmpeg", "-v", "error", "-y", "-c:v", "libvpx-vp9", "-ss", f"{t:.3f}", "-i", d / "assets/passage-detoure.webm",
                "-frames:v", "1", "-update", "1", d / "assets/passage-sticker.png"], "l'autocollant (image détourée figée)")
        notes.append(f"autocollant pris à {t:.2f} s : mets FIGE du modèle à cet instant (--instant pour un autre)")
    if "rampe" in prepa:
        notes.append("rampe : " + rampe(src, zone, b["debut"], b["duree"], b["images"], d / "assets/passage-rampe.mp4"))
    if "onde" in prepa:
        m = re.search(r"const BARRES = \[([^\]]*)\]", html)
        barres = onde(d, len(m.group(1).split(",")) if m else 46)
        html = re.sub(r"const BARRES = \[[^\]]*\]", "const BARRES = " + json.dumps(barres), html, count=1)
    ident = identite()
    fichier_avatar, vrai = None, True
    if "avatar" in prepa:
        fichier_avatar, vrai = avatar(d, args.avatar, ident["NOM"])
        if not vrai:
            notes.append("photo de profil : un rond à l'initiale (la vraie : --avatar <photo>, ou "
                         "assets/logos/avatar.png dans le dossier Monteur IA)")

    # le modèle devient le projet de l'effet : chemins du petit projet, durée du passage, identité du client
    dur = f"{b['duree']:.5f}".rstrip("0").rstrip(".")
    html = html.replace("../assets/temoin", "assets/passage")
    if fichier_avatar:
        html = html.replace("../assets/logos/avatar.png", f"assets/medias/{fichier_avatar}")
    for avant in ("../assets/logos/", "../assets/fonts/", "../assets/baked/"):
        html = html.replace(avant, "assets/medias/")
    html = html.replace("../assets/vendor/", "assets/vendor/").replace("../brand/", "brand/")
    racine = re.search(r'id="root"[^>]*data-duration="([\d.]+)"', html)
    if racine:   # toute la composition dure ce que dure le passage (5,2 s dans la galerie, 5 s pour l'effet 9)
        html = html.replace(f'data-duration="{racine.group(1)}"', f'data-duration="{dur}"')
    for cle, val in ident.items():
        html = html.replace("{{" + cle + "}}", val)
    if "../" in html:
        arret("le modèle garde un chemin vers la galerie (../) : signale-le, ce modèle est à corriger.")
    (d / "index.html").write_text(html, encoding="utf-8")

    mots = mots_du_passage(b["debut"], b["debut"] + b["duree"])
    (d / "effet.json").write_text(json.dumps({"n": e["n"], "slug": e["slug"], "nom": e["nom"], **b,
                                              "cadrage": args.cadrage, "mots": mots}, ensure_ascii=False, indent=1),
                                  encoding="utf-8")
    reglages = re.search(r"Réglages[^\n]*(?:\n  [^\n]+)*", html)
    print(f"• projet de l'effet prêt : {d.relative_to(r)}/index.html")
    for n in notes:
        print(f"  {n}")
    if reglages:
        print("  " + " ".join(reglages.group(0).split()))
    print(f"  Les instants du modèle suivent la vidéo témoin de la galerie ({TEMOIN} s) : recale-les sur les mots "
          "du passage, et mets ses textes à ceux de la vidéo.")
    if mots is None:
        print("  ⚠️ mots du passage introuvables : lance d'abord python3 tools/build_words.py.")
    elif mots:
        print("  Mots du passage (s) : " + " · ".join(f"{m['debut']:.2f} {m['mot']}" for m in mots))
    print(f"Ensuite : python3 tools/effets.py rendre {e['n']}")


# ------------------------------------------------------------------------------------------ rendre
def rendre(args) -> None:
    r = reel()
    e = trouver(args.effet)
    d = r / "work" / "effets" / nom_dossier(e)
    if not (d / "index.html").exists():
        arret(f"effet {e['n']} pas encore préparé : python3 tools/effets.py preparer {e['n']} --section <id>")
    info = json.loads((d / "effet.json").read_text(encoding="utf-8"))
    brut = d / "rendu.mp4"
    print(f"• rendu de l'effet {e['n']} · {e['nom']} ({info['duree']:.2f} s, qualité {args.qualite})…")
    rr = subprocess.run([*HF, "render", "-c", "index.html", "-o", str(brut), "--quality", args.qualite],
                        capture_output=True, encoding="utf-8", errors="replace", cwd=d)
    if rr.returncode or not brut.exists():
        print((rr.stdout + rr.stderr)[-2500:])
        arret("le rendu de l'effet a échoué : lis les erreurs ci-dessus (npx hyperframes lint dans "
              f"{d.relative_to(r)} pour le détail), corrige index.html, relance.")
    videos = r / "assets/video"
    videos.mkdir(parents=True, exist_ok=True)
    k = 1
    while (videos / f"effet-{e['n']:02d}-v{k}.mp4").exists():
        k += 1
    clip = videos / f"effet-{e['n']:02d}-v{k}.mp4"
    lancer(["ffmpeg", "-y", "-v", "error", "-i", brut, "-map", "0:v:0", "-an", "-vf", "fps=30", "-frames:v",
            str(info["images"]), *ENCODE, "-movflags", "+faststart", clip], "le ré-encodage du clip")
    n = lancer(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                "stream=nb_read_frames", "-of", "csv=p=0", clip], "le contrôle du clip").stdout.strip()
    if n.isdigit() and int(n) != info["images"]:
        print(f"  ⚠️ {n} images au lieu de {info['images']} : le clip ne couvre pas tout le passage.")
    planche = d / "controle.jpg"
    pas = max(1, info["images"] // 6)
    choix = "+".join(f"eq(n\\,{min(info['images'] - 1, pas // 2 + i * pas)})" for i in range(6))
    lancer(["ffmpeg", "-y", "-v", "error", "-i", clip, "-vf", f"select='{choix}',scale=270:-1,tile=6x1",
            "-frames:v", "1", "-update", "1", "-q:v", "3", planche], "la planche de contrôle")
    brut.unlink(missing_ok=True)
    print(f"• clip prêt : {clip.relative_to(r)} ({info['duree']:.2f} s)")
    print(f"• planche de contrôle à regarder AVANT de poser le clip : {planche.relative_to(r)}")
    if info.get("section"):
        print("Pose-le : dans tools/sections.py, la ligne de cette section devient")
        print(f'    ("{info["section"]}", "full", {info["prises"]}, {{"media": "{clip.name}"}}),')
    else:
        print("Pose-le : une section {\"media\": \"" + clip.name + "\"} qui couvre exactement ce passage "
              "(tools/sections.py, prises entières).")
    print("puis python3 tools/build_master.py --write et npm run check.")


def main() -> None:
    ap = argparse.ArgumentParser(description="Bibliothèque d'effets : liste, préparation et rendu d'un effet.")
    sp = ap.add_subparsers(dest="action", required=True)
    p = sp.add_parser("liste")
    p.add_argument("mot", nargs="?")
    p = sp.add_parser("preparer")
    p.add_argument("effet")
    p.add_argument("--section")
    p.add_argument("--debut", type=float)
    p.add_argument("--fin", type=float)
    p.add_argument("--cadrage", choices=("decor", "plein"), default="decor",
                   help="decor = la vidéo telle que filmée (réglage des sections decor) ; plein = cadrage du visage plein écran")
    p.add_argument("--instant", type=float, help="image figée (effet 8), départ de la désintégration (18) ou autocollant (85), en s")
    p.add_argument("--avatar", help="photo de profil des interfaces (commentaire, post, note vocale)")
    p.add_argument("--remplacer", action="store_true", help="repartir du modèle (efface les retouches)")
    p = sp.add_parser("rendre")
    p.add_argument("effet")
    p.add_argument("--qualite", choices=("standard", "high"), default="high")
    args = ap.parse_args()
    {"liste": lambda: liste(args.mot), "preparer": lambda: preparer(args), "rendre": lambda: rendre(args)}[args.action]()


if __name__ == "__main__":
    main()
