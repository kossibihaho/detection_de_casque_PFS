# nettoyer_dataset.py : applique les décisions de nettoyage (phase 2) et regroupe tout le dataset
# Usage : python model/donnees/nettoyer_dataset.py <dataset_roboflow> <dataset_propre>
# Le découpage Roboflow (train/valid/test) est abandonné : toutes les images vont dans un seul
# ensemble, qui sera redécoupé par vidéo en phase 3.
import shutil, sys
from collections import Counter
from pathlib import Path

SOURCE = Path(sys.argv[1])
DESTINATION = Path(sys.argv[2])
VIDEOS_EXCLUES = {"001"}   # annotations incohérentes : motard non annoté, boîte mal placée
NOMS = ["DHelmet", "DNoHelmet", "motorbike", "undefined"]

if DESTINATION.exists():
    sys.exit(f"Erreur : {DESTINATION} existe déjà, supprime-le d'abord.")
(DESTINATION / "images").mkdir(parents=True)
(DESTINATION / "labels").mkdir(parents=True)

journal = Counter()   # compte chaque action de nettoyage, pour la documentation
classes = Counter()

for image_path in sorted(SOURCE.glob("*/images/*.jpg")):
    video = image_path.stem.split("_")[0]
    if video in VIDEOS_EXCLUES:
        journal["images exclues (vidéo 001)"] += 1
        continue

    label_path = image_path.parent.parent / "labels" / (image_path.stem + ".txt")
    texte = label_path.read_text() if label_path.exists() else ""
    lignes_gardees = []
    for ligne in texte.splitlines():
        if not ligne.strip():
            continue
        c, xc, yc, bw, bh = ligne.split()
        if float(bw) <= 0 or float(bh) <= 0:
            journal["boîtes vides supprimées"] += 1   # annotation sans surface : invalide
            continue
        lignes_gardees.append(ligne.strip())
        classes[NOMS[int(float(c))]] += 1

    shutil.copy2(image_path, DESTINATION / "images" / image_path.name)
    # Retour à la ligne final : évite que deux fichiers se collent lors d'un cat
    (DESTINATION / "labels" / label_path.name).write_text("\n".join(lignes_gardees) + "\n")
    journal["images conservées"] += 1

for action, n in journal.items():
    print(f"{action} : {n}")
print("Annotations conservées :", {n: classes[n] for n in NOMS})
