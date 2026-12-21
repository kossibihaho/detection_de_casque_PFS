"""
Mesure de la vitesse sur le Raspberry Pi (processeur seul), avec les modèles et réglages de la configuration.

Usage : python model/deploiement/mesurer_vitesse_pi.py <video.mp4 ou dossier d'images> [--config config/config.yaml] [--images 100]

Deux mesures, image par image comme dans la boucle réelle :
  - détecteur seul (model.path) ;
  - pipeline à deux étapes : détecteur + classifieur de tête sur chaque personne (head_classifier.path).
Les 5 premières images servent de préchauffage. ENF1 du cahier des charges : au moins 3 images/s.
"""
import argparse
import glob
import statistics
import sys
import time
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # racine du dépôt
from common.config import load_config            # noqa: E402
from edge.detector import Detector               # noqa: E402
from edge.head_classifier import HeadClassifier  # noqa: E402


def lire_images(source, nombre):
    if Path(source).is_dir():
        for chemin in sorted(glob.glob(f"{source}/*.jpg"))[:nombre]:
            yield cv2.imread(chemin)
        return
    video = cv2.VideoCapture(source)
    for _ in range(nombre):
        ok, image = video.read()
        if not ok:
            break
        yield image


def resume(nom, temps):
    temps = temps[5:]
    med = statistics.median(temps) * 1000
    p95 = sorted(temps)[int(0.95 * (len(temps) - 1))] * 1000
    print(f"{nom:<32} {len(temps):>4} images | médiane {med:5.0f} ms | 95e centile {p95:5.0f} ms "
          f"| {1000 / med:5.1f} images/s | ENF1 (>= 3 images/s) : {'OK' if med <= 1000 / 3 else 'NON'}")


parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("source", help="vidéo ou dossier d'images .jpg")
parser.add_argument("--config", default="config/config.yaml")
parser.add_argument("--images", type=int, default=100)
args = parser.parse_args()

cfg = load_config(args.config)
m, h = cfg["model"], cfg["head_classifier"]
detecteur = Detector(m["path"], conf=m["conf"], imgsz=m["imgsz"], class_names=m.get("classes"))
tete = HeadClassifier(h["path"], imgsz=h["imgsz"], part=h["part"], min_prob=h["min_prob"],
                      min_head_px=h["min_head_px"])
personnes = set(h["person_classes"])

images = list(lire_images(args.source, args.images + 5))
if len(images) < 10:
    sys.exit(f"Pas assez d'images lues dans {args.source}")

seul, deux_etapes, nb_personnes = [], [], []
for image in images:
    t0 = time.perf_counter()
    detections = detecteur.detect(image)
    t1 = time.perf_counter()
    tete.relabel(image, detections, personnes)
    t2 = time.perf_counter()
    seul.append(t1 - t0)
    deux_etapes.append(t2 - t0)
    nb_personnes.append(sum("det_confidence" in d for d in detections))

print(f"Détecteur : {m['path']} {m['imgsz']} | classifieur : {h['path']} ({h['imgsz']} px)")
print(f"Personnes par image : moyenne {statistics.mean(nb_personnes[5:]):.1f}, maximum {max(nb_personnes)}")
resume("Détecteur seul", seul)
resume("Deux étapes (détecteur + têtes)", deux_etapes)
