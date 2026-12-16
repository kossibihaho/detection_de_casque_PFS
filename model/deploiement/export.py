"""
Export du modèle final au format NCNN pour le Raspberry Pi.

Usage : python model/deploiement/export.py models/helmet_yolo11n_final.pt
Produit helmet_yolo11n_544x960_ncnn_model à côté du fichier .pt (format 16:9, voir docs/resultats.md).
"""
import shutil
import sys
from pathlib import Path

from ultralytics import YOLO

poids = Path(sys.argv[1])
cible = poids.parent / "helmet_yolo11n_544x960_ncnn_model"

# 544 : 720 réduit dans le même rapport que 1280 vers 960 donne 540, arrondi au multiple de 32 exigé par le réseau
dossier = YOLO(str(poids)).export(format="ncnn", imgsz=[544, 960])
shutil.rmtree(cible, ignore_errors=True)   # chaque export écrit au même endroit : on remplace l'ancien
shutil.move(dossier, cible)
print("Modèle NCNN :", cible)
