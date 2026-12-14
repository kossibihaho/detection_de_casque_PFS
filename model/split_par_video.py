# split_par_video.py : refait le découpage train/valid/test par vidéo
# Pourquoi : Roboflow a découpé au hasard par image ; des images presque identiques
# d'une même vidéo se retrouvaient en train et en test, ce qui gonfle les résultats.
# Usage : python model/split_par_video.py <dataset_source> <dataset_destination>
import random, shutil, sys
from collections import defaultdict
from pathlib import Path

SOURCE = Path(sys.argv[1])        # dataset Roboflow d'origine (train/valid/test)
DESTINATION = Path(sys.argv[2])   # nouveau dataset découpé par vidéo
PARTS = {"train": 0.70, "valid": 0.15, "test": 0.15}  # parts en nombre de vidéos
GRAINE = 42                       # graine fixe : même découpage à chaque exécution
NOMS = ["DHelmet", "DNoHelmet", "motorbike", "undefined"]

if DESTINATION.exists():
    sys.exit(f"Erreur : {DESTINATION} existe déjà, supprime-le d'abord.")

# 1. Regroupe toutes les images par numéro de vidéo (préfixe avant le premier "_")
par_video = defaultdict(list)
for image in SOURCE.glob("*/images/*.jpg"):
    label = image.parent.parent / "labels" / (image.stem + ".txt")
    par_video[image.name.split("_")[0]].append((image, label))

# 2. Mélange les vidéos avec une graine fixe, puis les répartit selon les parts
videos = sorted(par_video)
random.Random(GRAINE).shuffle(videos)
n_train = round(len(videos) * PARTS["train"])
n_valid = round(len(videos) * PARTS["valid"])
affectation = {
    "train": videos[:n_train],
    "valid": videos[n_train:n_train + n_valid],
    "test": videos[n_train + n_valid:],
}

# 3. Copie les fichiers (l'original n'est pas modifié) et compte les classes
print(f"{len(videos)} vidéos trouvées\n")
for partie, vids in affectation.items():
    (DESTINATION / partie / "images").mkdir(parents=True)
    (DESTINATION / partie / "labels").mkdir(parents=True)
    compte, n_images = [0] * len(NOMS), 0
    for v in vids:
        for image, label in par_video[v]:
            shutil.copy2(image, DESTINATION / partie / "images" / image.name)
            n_images += 1
            if label.exists():
                shutil.copy2(label, DESTINATION / partie / "labels" / label.name)
                for ligne in label.read_text().splitlines():
                    if ligne.strip():
                        compte[int(ligne.split()[0])] += 1
    detail = ", ".join(f"{n} {c}" for n, c in zip(NOMS, compte))
    print(f"{partie:5s} : {len(vids):3d} vidéos, {n_images:4d} images | {detail}")

# 4. Écrit la liste des vidéos de chaque ensemble, pour la traçabilité
with open(DESTINATION / "videos_par_ensemble.txt", "w") as f:
    for partie, vids in affectation.items():
        f.write(f"{partie}: {' '.join(sorted(vids))}\n")

# 5. data.yaml avec un chemin absolu : Ultralytics le trouve où qu'on lance l'entraînement
(DESTINATION / "data.yaml").write_text(
    f'path: "{DESTINATION.resolve().as_posix()}"\n'
    "train: train/images\nval: valid/images\ntest: test/images\n\n"
    f"nc: {len(NOMS)}\nnames: {NOMS}\n"
)
print(f"\ndata.yaml écrit dans {DESTINATION}")
