# analyse_erreurs.py : repère les conducteurs sans casque (DNoHelmet) prédits « avec casque » (DHelmet)
# Usage : python model/evaluation/analyse_erreurs.py <best.pt> <dossier_valid> <imgsz> <planche.jpg>
# Affiche les erreurs par vidéo et enregistre une planche de vignettes (2 au plus par vidéo).
import sys
from collections import Counter
from pathlib import Path
import cv2
import numpy as np
from ultralytics import YOLO

MODELE, VALID, IMGSZ, SORTIE = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
MAX_PAR_VIDEO = 2         # au plus 2 vignettes par vidéo, pour voir toutes les scènes
TAILLE = 200              # taille des vignettes en pixels

def iou(a, b):
    """Recouvrement entre deux boîtes (x1, y1, x2, y2) : 0 = disjointes, 1 = identiques."""
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0

model = YOLO(MODELE)
vignettes = []
erreurs = Counter()       # DNoHelmet prédits DHelmet, par vidéo
annotes = Counter()       # DNoHelmet annotés, par vidéo
rates = Counter()         # DNoHelmet non détectés du tout, par vidéo

for image_path in sorted((VALID / "images").glob("*.jpg")):
    video = image_path.stem.split("_")[0]
    img = cv2.imread(str(image_path))
    h, w = img.shape[:2]

    # Conducteurs sans casque annotés (classe 1), convertis en coins en pixels
    verites = []
    for ligne in (VALID / "labels" / (image_path.stem + ".txt")).read_text().splitlines():
        if ligne.strip() and int(float(ligne.split()[0])) == 1:
            _, xc, yc, bw, bh = map(float, ligne.split())
            verites.append(((xc - bw / 2) * w, (yc - bh / 2) * h, (xc + bw / 2) * w, (yc + bh / 2) * h))
    if not verites:
        continue
    annotes[video] += len(verites)

    pred = model.predict(img, imgsz=IMGSZ, conf=0.25, verbose=False)[0]
    boites = pred.boxes.xyxy.cpu().numpy()
    classes = pred.boxes.cls.cpu().numpy().astype(int)
    confiances = pred.boxes.conf.cpu().numpy()

    for v in verites:
        scores = [iou(v, b) for b in boites]
        if not scores or max(scores) < 0.5:
            rates[video] += 1          # aucune prédiction ne recouvre ce conducteur
            continue
        i = int(np.argmax(scores))
        if classes[i] != 0:
            continue                   # bien classé (ou classé autrement que DHelmet)
        erreurs[video] += 1
        if erreurs[video] > MAX_PAR_VIDEO:
            continue
        # Vignette agrandie du conducteur, avec une marge de contexte
        x1, y1, x2, y2 = map(int, v)
        marge = int(0.2 * max(x2 - x1, y2 - y1))
        crop = img[max(0, y1 - marge):min(h, y2 + marge), max(0, x1 - marge):min(w, x2 + marge)]
        crop = cv2.resize(crop, (TAILLE, TAILLE), interpolation=cv2.INTER_CUBIC)
        cv2.putText(crop, f"{video} DHelmet {confiances[i]:.2f}", (5, 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
        vignettes.append(crop)

total_err, total_ann = sum(erreurs.values()), sum(annotes.values())
print(f"DNoHelmet prédits DHelmet : {total_err} / {total_ann} ({100 * total_err / total_ann:.0f} %)")
print(f"DNoHelmet non détectés    : {sum(rates.values())} / {total_ann}\n")
print("Vidéo : erreurs / annotés (taux)")
for video in sorted(annotes, key=lambda v: -erreurs[v]):
    print(f"  {video} : {erreurs[video]:3d} / {annotes[video]:3d} ({100 * erreurs[video] / annotes[video]:3.0f} %)")

# Planche de 6 colonnes ; cases vides en noir
if vignettes:
    while len(vignettes) % 6:
        vignettes.append(np.zeros((TAILLE, TAILLE, 3), np.uint8))
    lignes = [np.hstack(vignettes[i:i + 6]) for i in range(0, len(vignettes), 6)]
    cv2.imwrite(SORTIE, np.vstack(lignes))
    print(f"\nPlanche enregistrée : {SORTIE}")
