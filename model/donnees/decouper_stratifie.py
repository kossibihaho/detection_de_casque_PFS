# decouper_stratifie.py : découpage par vidéo, équilibré en classes et en conditions (phase 3)
# Usage : python model/donnees/decouper_stratifie.py <dataset_propre> <audit_videos.csv> <sortie.csv>
# Produit 6 groupes de vidéos : "test" (figé, 15 %) et 5 plis "fold0" à "fold4" pour
# l'entraînement, la validation et la validation croisée.
import csv, random, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np

DATASET, AUDIT, SORTIE = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
NOMS = ["DHelmet", "DNoHelmet", "motorbike", "undefined"]
GROUPES = ["test", "fold0", "fold1", "fold2", "fold3", "fold4"]
PART_TEST = 0.15          # 15 % des vidéos réservées au test final
ESSAIS = 50000            # nombre de découpages aléatoires évalués
GRAINE = 42

# 1. Statistiques par vidéo : nombre d'images et d'annotations par classe
stats = defaultdict(lambda: Counter())
for label in (DATASET / "labels").glob("*.txt"):
    video = label.stem.split("_")[0]
    stats[video]["images"] += 1
    for ligne in label.read_text().splitlines():
        if ligne.strip():
            stats[video][NOMS[int(float(ligne.split()[0]))]] += 1

# 2. Contraste moyen par vidéo (issu de l'audit) : repère les scènes délavées ou brumeuses
contraste = {}
with open(AUDIT) as f:
    for ligne in csv.DictReader(f):
        contraste[ligne["video"].zfill(3)] = float(ligne["contraste"])
videos = sorted(stats)
seuil_bas = np.percentile([contraste[v] for v in videos], 25)
for v in videos:
    stats[v]["contraste_bas"] = int(contraste[v] <= seuil_bas)   # quart le plus délavé

# 3. Nombre de vidéos par groupe : test d'abord, le reste réparti en 5 plis
n_test = round(len(videos) * PART_TEST)
reste = len(videos) - n_test
tailles = [n_test] + [reste // 5 + (1 if i < reste % 5 else 0) for i in range(5)]
criteres = ["images", *NOMS, "contraste_bas"]
totaux = {c: sum(stats[v][c] for v in videos) for c in criteres}
parts_cibles = np.array(tailles) / len(videos)

def ecart(affectation):
    """Somme des écarts relatifs entre la part réelle de chaque groupe et sa part cible."""
    score = 0.0
    for c in criteres:
        parts = np.array([sum(stats[v][c] for v in g) for g in affectation]) / totaux[c]
        poids = 3.0 if c == "DNoHelmet" else 1.0   # la classe la plus importante compte triple
        score += poids * np.sum(np.abs(parts - parts_cibles) / parts_cibles)
    return score

# 4. Recherche aléatoire : on garde le découpage le plus équilibré parmi ESSAIS tirages
rng = random.Random(GRAINE)
meilleur, meilleur_score = None, float("inf")
for _ in range(ESSAIS):
    ordre = videos[:]
    rng.shuffle(ordre)
    affectation, debut = [], 0
    for t in tailles:
        affectation.append(ordre[debut:debut + t])
        debut += t
    s = ecart(affectation)
    if s < meilleur_score:
        meilleur, meilleur_score = affectation, s

# 5. Enregistre l'affectation vidéo -> groupe (fichier versionné dans le dépôt)
SORTIE.parent.mkdir(parents=True, exist_ok=True)
with open(SORTIE, "w", newline="") as f:
    ecrivain = csv.writer(f)
    ecrivain.writerow(["video", "groupe"])
    for groupe, vids in zip(GROUPES, meilleur):
        ecrivain.writerows([v, groupe] for v in sorted(vids))

# 6. Bilan : chaque groupe doit avoir des parts proches de sa cible
print(f"Écart du meilleur découpage : {meilleur_score:.3f}\n")
print(f"{'groupe':6s} {'vidéos':>6s} {'cible':>6s} " + " ".join(f"{c[:10]:>10s}" for c in criteres))
for groupe, vids, cible in zip(GROUPES, meilleur, parts_cibles):
    parts = [100 * sum(stats[v][c] for v in vids) / totaux[c] for c in criteres]
    print(f"{groupe:6s} {len(vids):6d} {100 * cible:5.1f}% " + " ".join(f"{p:9.1f}%" for p in parts))
print(f"\nDécoupage enregistré : {SORTIE}")
