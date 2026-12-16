# analyse_undefined.py : caractérise la classe "undefined" (recouvrement avec les conducteurs, taille)
# Usage : python model/evaluation/analyse_undefined.py <dossier_labels>   (ex. data/ai-city-clean/labels)
import sys
from pathlib import Path
from statistics import median

DOSSIER = Path(sys.argv[1])

def boite(l):
    """Convertit une ligne YOLO en (classe, x1, y1, x2, y2) en coordonnées relatives."""
    c, xc, yc, w, h = map(float, l.split())
    return int(c), xc - w / 2, yc - h / 2, xc + w / 2, yc + h / 2

def recouvrement(a, b):
    """Part de la boîte a couverte par la boîte b (0 = aucun, 1 = totalement)."""
    ix = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    iy = max(0, min(a[4], b[4]) - max(a[2], b[2]))
    aire_a = (a[3] - a[1]) * (a[4] - a[2])
    return ix * iy / aire_a if aire_a > 0 else 0

hauteurs = {0: [], 1: [], 3: []}   # hauteur relative des boîtes, par classe
sur_conducteur = 0                  # undefined qui chevauchent un conducteur à plus de 30 %
total_undef = 0
videos = set()                      # vidéos contenant au moins un undefined

for f in DOSSIER.glob("*.txt"):
    boites = [boite(l) for l in f.read_text().splitlines() if l.strip()]
    for b in boites:
        if b[0] in hauteurs:
            hauteurs[b[0]].append(b[4] - b[2])
        if b[0] == 3:
            total_undef += 1
            videos.add(f.name.split("_")[0])  # numéro de vidéo en tête du nom de fichier
            # Cherche un conducteur (classe 0 ou 1) qui recouvre cette boîte
            if any(recouvrement(b, d) > 0.3 for d in boites if d[0] in (0, 1)):
                sur_conducteur += 1

noms = {0: "DHelmet", 1: "DNoHelmet", 3: "undefined"}
for c, hs in hauteurs.items():
    print(f"{noms[c]:10s} : hauteur médiane {median(hs):.3f} de l'image ({len(hs)} boîtes)")
print(f"undefined chevauchant un conducteur : {sur_conducteur}/{total_undef} "
      f"({100 * sur_conducteur / total_undef:.0f} %)")
print(f"Vidéos contenant des undefined : {len(videos)}")
