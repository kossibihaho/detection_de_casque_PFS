"""
Mesure du temps d'inférence du modèle NCNN sur le Raspberry Pi (processeur seul).

Usage : python model/deploiement/mesurer_vitesse_pi.py models/helmet_yolo11n_544x960_ncnn_model dossier_images [nombre]
Les 5 premières images servent de préchauffage et ne sont pas comptées.
"""
import glob
import statistics
import sys

from ultralytics import YOLO

modele_dir, dossier = sys.argv[1], sys.argv[2]
nombre = int(sys.argv[3]) if len(sys.argv) > 3 else 50

images = sorted(glob.glob(f"{dossier}/*.jpg"))[:nombre + 5]
modele = YOLO(modele_dir, task="detect")

# Une image à la fois, comme dans la boucle réelle de la caméra
temps = [modele.predict(img, imgsz=[544, 960], device="cpu", verbose=False)[0].speed for img in images]
inference = [t["inference"] for t in temps[5:]]
total = [t["preprocess"] + t["inference"] + t["postprocess"] for t in temps[5:]]

print(f"images mesurées : {len(inference)}")
print(f"inférence médiane : {statistics.median(inference):.0f} ms")
print(f"total médian (pré + inférence + post) : {statistics.median(total):.0f} ms")
print(f"cadence possible : {1000 / statistics.median(total):.1f} images/s")
