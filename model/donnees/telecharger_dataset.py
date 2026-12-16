# telecharger_dataset.py : télécharge la version 1 du dataset depuis Roboflow
# Usage : définir ROBOFLOW_API_KEY, puis lancer python model/donnees/telecharger_dataset.py
import os, sys
from pathlib import Path
from roboflow import Roboflow

DESTINATION = Path("data/ai-city-v1")  # emplacement attendu par nettoyer_dataset.py

# La clé API est lue dans une variable d'environnement : elle ne doit jamais être dans Git
cle = os.environ.get("ROBOFLOW_API_KEY")
if not cle:
    sys.exit("Erreur : définis d'abord la variable ROBOFLOW_API_KEY (voir docs/dataset.md).")

if DESTINATION.exists():
    sys.exit(f"Erreur : {DESTINATION} existe déjà, rien à télécharger.")

# Projet public AI City Challenge, version 1 (4 classes), au format YOLOv11
projet = Roboflow(api_key=cle).workspace("thesis-dataset-dxaoy").project("ai-city-challenge")
projet.version(1).download("yolov11", location=str(DESTINATION))
print(f"Dataset téléchargé dans {DESTINATION}")
print("Étape suivante : python model/donnees/nettoyer_dataset.py data/ai-city-v1 data/ai-city-clean")
