# construire_fold.py : assemble un dataset Ultralytics pour un pli donné, sans copier les images
# Usage : python model/donnees/construire_fold.py <dataset_propre> <decoupage.csv> <k> <destination>
# train = les 4 autres plis, valid = le pli k, test = le groupe "test" (toujours le même)
import csv, os, shutil, sys
from pathlib import Path

DATASET, DECOUPAGE, K, DESTINATION = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4])

with open(DECOUPAGE) as f:
    groupe_de = {ligne["video"].zfill(3): ligne["groupe"] for ligne in csv.DictReader(f)}

def partie(groupe):
    """Associe chaque groupe du découpage à son rôle pour le pli K."""
    if groupe == "test":
        return "test"
    return "valid" if groupe == f"fold{K}" else "train"

if DESTINATION.exists():
    shutil.rmtree(DESTINATION)   # reconstruit proprement à chaque appel
compte = {"train": 0, "valid": 0, "test": 0}
for image in sorted((DATASET / "images").glob("*.jpg")):
    p = partie(groupe_de[image.stem.split("_")[0]])
    for sous, fichier in [("images", image), ("labels", DATASET / "labels" / (image.stem + ".txt"))]:
        cible = DESTINATION / p / sous / fichier.name
        cible.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(fichier.resolve(), cible)   # lien symbolique : aucune copie, aucun espace disque
    compte[p] += 1

(DESTINATION / "data.yaml").write_text(
    f'path: "{DESTINATION.resolve().as_posix()}"\n'
    "train: train/images\nval: valid/images\ntest: test/images\n\n"
    "nc: 4\nnames: ['DHelmet', 'DNoHelmet', 'motorbike', 'undefined']\n"
)
print(f"Pli {K} : {compte['train']} images train, {compte['valid']} valid, {compte['test']} test")
