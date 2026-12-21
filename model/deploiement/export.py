"""
Export d'un modèle au format NCNN pour le Raspberry Pi (détecteur ou classifieur de tête).

Usage :
  python model/deploiement/export.py models/helmet_yolo11n_final.pt                   # détecteur, 544x960
  python model/deploiement/export.py models/helmet_yolo11n_final.pt --imgsz 384 640   # détecteur réduit
  python model/deploiement/export.py models/helmet_tete_s96.pt                        # classifieur de tête

Le type de modèle est lu dans le fichier .pt. Le dossier NCNN est écrit à côté du .pt :
  détecteur   -> helmet_yolo11n_<h>x<w>_ncnn_model (544x960 par défaut, format 16:9, voir docs/resultats.md)
  classifieur -> <nom du .pt>_ncnn_model, à la taille d'entraînement (96 px pour helmet_tete_s96.pt)
Ce sont les chemins attendus par config/config.example.yaml (model.path et head_classifier.path).
"""
import argparse
import shutil
from pathlib import Path

from ultralytics import YOLO

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("poids", type=Path, help="fichier .pt du détecteur ou du classifieur")
parser.add_argument("--imgsz", type=int, nargs="+", help="taille d'entrée (détecteur : hauteur largeur)")
args = parser.parse_args()

modele = YOLO(str(args.poids))
if modele.task == "classify":
    imgsz = args.imgsz[0] if args.imgsz else int(modele.ckpt["train_args"]["imgsz"])
    cible = args.poids.parent / f"{args.poids.stem}_ncnn_model"
else:
    # 544 : 720 réduit dans le même rapport que 1280 vers 960 donne 540, arrondi au multiple de 32 exigé par le réseau
    imgsz = args.imgsz or [544, 960]
    cible = args.poids.parent / f"helmet_yolo11n_{imgsz[0]}x{imgsz[1]}_ncnn_model"

dossier = Path(modele.export(format="ncnn", imgsz=imgsz))
if dossier.resolve() != cible.resolve():       # Ultralytics écrit <nom du .pt>_ncnn_model : on renomme si besoin
    shutil.rmtree(cible, ignore_errors=True)   # chaque export écrit au même endroit : on remplace l'ancien
    shutil.move(str(dossier), cible)
print(f"Modèle NCNN ({modele.task}, entrée {imgsz}) :", cible)
