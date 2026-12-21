# Partie intelligence artificielle

Modèle de détection du port du casque en **deux étapes** :

1. un détecteur YOLO11n (960 px, déployé en 544x960) trouve les motos et les personnes ;
2. un classifieur `yolo11s-cls` (96 px) décide « casque » ou « sans casque » sur un carré découpé autour de la tête de chaque personne, dans l'image en pleine résolution.

La décision par passage combine ensuite les images d'un même motard (règle du §9 du cahier des charges, voir `docs/repartition/00-contrat-commun.md`).
Résultats chiffrés : `docs/resultats.md`. Justification des choix : `docs/methodologie.md`. Dataset : `docs/dataset.md`.

## Organisation

| Dossier | Contenu |
|---|---|
| `donnees/` | Téléchargement, audit, nettoyage et découpage par vidéo du dataset AI City Challenge |
| `notebooks/` | Les deux chaînes d'entraînement, à exécuter sur Kaggle (GPU T4) |
| `evaluation/` | Évaluation par passage (règle de décision) et analyses d'erreurs |
| `deploiement/` | Export NCNN et mesure de vitesse sur le Raspberry Pi |

| Notebook | Rôle |
|---|---|
| `notebooks/01_detecteur_kaggle.ipynb` | Détecteur : validation croisée, entraînement final, test, export |
| `notebooks/02_deux_etapes_kaggle.ipynb` | Classifieur de tête : comparaisons, réglage de bout en bout sur les 5 plis, test, temps, fiabilité (phases 0 à 16 ; sorties du run du 21/12/2026 incluses, 8 h 40 sur GPU T4) |

## Chaîne complète

| Étape | Commande ou cellule |
|---|---|
| 1. Téléchargement | `python model/donnees/telecharger_dataset.py` (clé `ROBOFLOW_API_KEY` requise) |
| 2. Audit | `python model/donnees/audit_dataset.py data/ai-city-v1 rapport_audit` |
| 3. Nettoyage | `python model/donnees/nettoyer_dataset.py data/ai-city-v1 data/ai-city-clean` |
| 4. Découpage (fait une fois) | `python model/donnees/decouper_stratifie.py data/ai-city-clean rapport_audit/videos.csv model/donnees/decoupage.csv` |
| 5. Construction d'un pli | `python model/donnees/construire_fold.py data/ai-city-clean model/donnees/decoupage.csv K data/foldK` |
| 6. Détecteur : validation croisée, choix de l'époque, entraînement final, test | notebook 01, sections 2 à 4 |
| 7. Classifieur de tête : recadrages, comparaison des variantes, réglage de la règle, test | notebook 02, phases 4 à 12 (`evaluation/evaluer_passages.py`) |
| 8. Export NCNN du détecteur | `python model/deploiement/export.py models/helmet_yolo11n_final.pt` (ajouter `--imgsz 384 640` pour la version réduite) |
| 9. Export NCNN du classifieur | `python model/deploiement/export.py models/helmet_tete_s96.pt` |
| 10. Vitesse sur le Pi | `python model/deploiement/mesurer_vitesse_pi.py <video.mp4 ou dossier_images>` (modèles et réglages lus dans `config/config.yaml`) |

Le découpage est figé dans `donnees/decoupage.csv` : l'étape 4 n'est pas à refaire, elle sert seulement à justifier le fichier.

## Analyses ponctuelles

- `evaluation/analyse_undefined.py <dossier_labels>` : nature de la classe `undefined` (à l'origine du choix de ne pas juger les passagers).
- `evaluation/analyse_erreurs.py <best.pt> <dossier_valid> <imgsz> <planche.jpg>` : confusions DNoHelmet vers DHelmet, par vidéo, avec une planche d'exemples.

## Livrables

Les poids ne sont pas dans Git. Ils sont publiés dans la Release `modele-v2` du dépôt :

```bash
gh release download modele-v2 -D models/
python -m zipfile -e models/modele-v2.zip models/
```

| Fichier | Usage |
|---|---|
| `helmet_yolo11n_final.pt` | Détecteur PyTorch final (82 vidéos, époque 17) |
| `helmet_yolo11n_544x960_ncnn_model/` | Détecteur déployé sur le Pi (NCNN, entrée 544x960) |
| `helmet_yolo11n_384x640_ncnn_model/` | Détecteur réduit, si le Pi est trop lent (deux fois moins de calcul) |
| `helmet_tete_s96.pt` | Classifieur de tête PyTorch final (yolo11s-cls, 96 px, 82 vidéos) |
| `helmet_tete_s96_ncnn_model/` | Classifieur de tête déployé sur le Pi (NCNN) |

La Release `modele-v1` (détecteur seul) reste disponible pour comparaison.

## Résultats principaux

Sur les 15 vidéos de test, avec la règle du §9 (détail et validation croisée : `docs/resultats.md`) :

| | Détecteur seul (v1) | Deux étapes (v2) |
|---|---|---|
| Motards sans casque alertés | 64 % | 64 % |
| Motards casqués alertés à tort | 6,2 % | 2,1 % |
| Précision des alertes | 56 % | 69 % |
| Exactitude hors incertains (EF5, cible 85 %) | 92 % | 98 % |
| Doublons (EF6, cible 5 %) | 10 % | 15 % |

- Classifieur de tête en validation croisée : AUC 0,90, contre 0,58 sur le corps entier.
- Temps (CPU Kaggle, NCNN) : 163 ms par image en deux étapes, contre 111 ms pour le détecteur seul. Vitesse sur le Pi : à mesurer.
