# audit_dataset.py : vérifie l'intégrité du dataset YOLO et produit des statistiques par vidéo
# Usage : python model/donnees/audit_dataset.py <dossier_dataset> <dossier_rapport>
# Le dossier dataset contient train/, valid/, test/ (découpage Roboflow, regroupé ici)
import csv, sys
from collections import Counter, defaultdict
from pathlib import Path
import cv2
import numpy as np

SOURCE = Path(sys.argv[1])
RAPPORT = Path(sys.argv[2])
RAPPORT.mkdir(parents=True, exist_ok=True)
NOMS = ["DHelmet", "DNoHelmet", "motorbike", "undefined"]
PETITE_BOITE_PX = 12      # hauteur en pixels sous laquelle une boîte est jugée trop petite
SEUIL_DOUBLON = 3         # écart d'empreinte sous lequel deux images consécutives sont quasi identiques

def empreinte(gris):
    """Empreinte perceptuelle (dHash 8x8) : deux images presque identiques ont des empreintes proches."""
    petit = cv2.resize(gris, (9, 8), interpolation=cv2.INTER_AREA)
    return (petit[:, 1:] > petit[:, :-1]).flatten()

def iou(a, b):
    """Recouvrement de deux boîtes YOLO (xc, yc, w, h) relatives."""
    ax1, ay1, ax2, ay2 = a[0] - a[2] / 2, a[1] - a[3] / 2, a[0] + a[2] / 2, a[1] + a[3] / 2
    bx1, by1, bx2, by2 = b[0] - b[2] / 2, b[1] - b[3] / 2, b[0] + b[2] / 2, b[1] + b[3] / 2
    ix, iy = max(0, min(ax2, bx2) - max(ax1, bx1)), max(0, min(ay2, by2) - max(ay1, by1))
    union = a[2] * a[3] + b[2] * b[3] - ix * iy
    return ix * iy / union if union > 0 else 0

problemes = defaultdict(list)          # type de problème -> liste de fichiers concernés
tailles = Counter()                    # résolutions d'image rencontrées
petites = Counter()                    # petites boîtes par classe
videos = defaultdict(lambda: {"images": 0, "classes": Counter(), "luminance": [], "contraste": [], "frames": []})

images = sorted(SOURCE.glob("*/images/*.jpg"))
noms_images = {p.stem for p in images}
for label in SOURCE.glob("*/labels/*.txt"):
    if label.stem not in noms_images:
        problemes["annotation_sans_image"].append(label.name)

for image_path in images:
    video, frame = image_path.stem.split("_")[0], int(image_path.stem.split("_")[1])
    img = cv2.imread(str(image_path))
    if img is None:
        problemes["image_illisible"].append(image_path.name)
        continue
    h, w = img.shape[:2]
    tailles[f"{w}x{h}"] += 1
    gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    v = videos[video]
    v["images"] += 1
    v["luminance"].append(float(gris.mean()))   # luminosité moyenne : repère les scènes sombres
    v["contraste"].append(float(gris.std()))    # contraste : repère la brume et les images délavées
    v["frames"].append((frame, empreinte(gris)))

    label_path = image_path.parent.parent / "labels" / (image_path.stem + ".txt")
    if not label_path.exists():
        problemes["image_sans_annotation"].append(image_path.name)
        continue
    boites = []
    for num, ligne in enumerate(label_path.read_text().splitlines(), 1):
        if not ligne.strip():
            continue
        champs = ligne.split()
        if len(champs) != 5:
            problemes["ligne_mal_formee"].append(f"{label_path.name}:{num}")
            continue
        c, xc, yc, bw, bh = int(float(champs[0])), *map(float, champs[1:])
        if c not in range(len(NOMS)):
            problemes["classe_inconnue"].append(f"{label_path.name}:{num}")
            continue
        if bw <= 0 or bh <= 0:
            problemes["boite_vide"].append(f"{label_path.name}:{num}")
            continue
        # Tolérance de 1 % : les arrondis d'export peuvent dépasser très légèrement du cadre
        if xc - bw / 2 < -0.01 or yc - bh / 2 < -0.01 or xc + bw / 2 > 1.01 or yc + bh / 2 > 1.01:
            problemes["boite_hors_image"].append(f"{label_path.name}:{num}")
        if bh * h < PETITE_BOITE_PX:
            petites[NOMS[c]] += 1
        if any(c == bc and iou((xc, yc, bw, bh), bb) > 0.9 for bc, bb in boites):
            problemes["boite_en_double"].append(f"{label_path.name}:{num}")
        boites.append((c, (xc, yc, bw, bh)))
        v["classes"][NOMS[c]] += 1
    if not boites:
        problemes["image_sans_objet"].append(image_path.name)

# Images quasi identiques : on compare chaque image à la précédente de la même vidéo
quasi_doublons = 0
for v in videos.values():
    v["frames"].sort(key=lambda f: f[0])
    v["doublons"] = sum(
        int(np.count_nonzero(a[1] != b[1]) <= SEUIL_DOUBLON) for a, b in zip(v["frames"], v["frames"][1:])
    )
    quasi_doublons += v["doublons"]

# Statistiques par vidéo, enregistrées pour le découpage de la phase 3
with open(RAPPORT / "videos.csv", "w", newline="") as f:
    ecrivain = csv.writer(f)
    ecrivain.writerow(["video", "images", *NOMS, "luminance", "contraste", "quasi_doublons"])
    for nom, v in sorted(videos.items()):
        ecrivain.writerow([nom, v["images"], *[v["classes"][n] for n in NOMS],
                           round(np.mean(v["luminance"]), 1), round(np.mean(v["contraste"]), 1), v["doublons"]])

# Liste détaillée des problèmes, pour le nettoyage de la phase 2
with open(RAPPORT / "problemes.csv", "w", newline="") as f:
    ecrivain = csv.writer(f)
    ecrivain.writerow(["type", "fichier"])
    for type_, fichiers in problemes.items():
        ecrivain.writerows([type_, x] for x in fichiers)

total = Counter()
for v in videos.values():
    total.update(v["classes"])
print(f"Images : {len(images)} | vidéos : {len(videos)} | résolutions : {dict(tailles)}")
print("Annotations :", {n: total[n] for n in NOMS})
print(f"Boîtes de moins de {PETITE_BOITE_PX} px de haut :", {n: petites[n] for n in NOMS})
print(f"Images quasi identiques à la précédente : {quasi_doublons} / {len(images)}")
print("Problèmes :", {k: len(x) for k, x in problemes.items()} or "aucun")
print(f"Rapports : {RAPPORT / 'videos.csv'} et {RAPPORT / 'problemes.csv'}")
