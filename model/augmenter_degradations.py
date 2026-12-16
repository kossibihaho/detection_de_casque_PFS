# augmenter_degradations.py : ajoute à l'entraînement d'un pli une copie dégradée de chaque image
# Usage : python model/augmenter_degradations.py <dossier_pli>
# Dégradations simulées : brume, flou, obscurité (causes d'erreurs observées à l'analyse).
# Seul train/ est modifié : valid/ et test/ restent de vraies images.
import random, sys
from collections import Counter
from pathlib import Path
import cv2
import numpy as np

PLI = Path(sys.argv[1])
random.seed(42)      # même tirage des dégradations à chaque exécution
np.random.seed(42)   # même bruit de capteur à chaque exécution

def brume(img):
    """Mélange l'image avec un voile gris clair : contraste écrasé, comme dans la brume."""
    force = random.uniform(0.35, 0.6)
    voile = np.full_like(img, random.randint(170, 220))
    return cv2.addWeighted(img, 1 - force, voile, force, 0)

def flou(img):
    """Flou gaussien ou flou de mouvement horizontal, au hasard."""
    if random.random() < 0.5:
        k = random.choice([5, 7, 9])
        return cv2.GaussianBlur(img, (k, k), 0)
    k = random.choice([7, 9, 11])
    noyau = np.zeros((k, k), np.float32)
    noyau[k // 2, :] = 1.0 / k   # ligne horizontale : simule un déplacement latéral
    return cv2.filter2D(img, -1, noyau)

def obscurite(img):
    """Assombrit l'image par correction gamma, plus un léger bruit de capteur."""
    gamma = random.uniform(1.8, 2.8)
    table = ((np.arange(256) / 255.0) ** gamma * 255).astype(np.uint8)
    sombre = cv2.LUT(img, table)
    bruit = np.random.normal(0, 6, img.shape).astype(np.int16)
    return np.clip(sombre.astype(np.int16) + bruit, 0, 255).astype(np.uint8)

DEGRADATIONS = {"brume": brume, "flou": flou, "sombre": obscurite}
images = sorted(p for p in (PLI / "train/images").glob("*.jpg") if "_deg-" not in p.stem)
compte = Counter()

for image_path in images:
    label_path = PLI / "train/labels" / (image_path.stem + ".txt")
    nom, fonction = random.choice(list(DEGRADATIONS.items()))
    nouveau = f"{image_path.stem}_deg-{nom}"   # le préfixe vidéo reste en tête du nom
    # Les originaux sont des liens symboliques : les copies dégradées sont de vrais fichiers
    cv2.imwrite(str(PLI / "train/images" / f"{nouveau}.jpg"), fonction(cv2.imread(str(image_path))))
    (PLI / "train/labels" / f"{nouveau}.txt").write_text(label_path.read_text())  # mêmes annotations
    compte[nom] += 1

# Le cache d'Ultralytics décrit l'ancien contenu de train : on le supprime pour qu'il soit recréé
(PLI / "train/labels.cache").unlink(missing_ok=True)
print("Copies dégradées :", dict(compte))
print("Images d'entraînement :", len(list((PLI / "train/images").glob("*.jpg"))))
