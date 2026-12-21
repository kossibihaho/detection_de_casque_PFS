"""
Export du classifieur de tête au format NCNN pour le Raspberry Pi.

Usage : python model/deploiement/export_tete.py <last.pt du classifieur final> <imgsz> [nom]
Exemple : python model/deploiement/export_tete.py models/helmet_tete_s96.pt 96
Produit models/helmet_tete_s96_ncnn_model (chemin attendu par head_classifier.path dans config.yaml).
"""
import shutil
import sys
from pathlib import Path

from ultralytics import YOLO

poids, imgsz = Path(sys.argv[1]), int(sys.argv[2])
nom = sys.argv[3] if len(sys.argv) > 3 else f"helmet_tete_r{imgsz}_ncnn_model"
cible = Path("models") / nom
dossier = YOLO(str(poids)).export(format="ncnn", imgsz=imgsz)
shutil.rmtree(cible, ignore_errors=True)
shutil.move(dossier, cible)
print("Classifieur NCNN :", cible)
