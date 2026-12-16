# Partie intelligence artificielle

Entraînement, évaluation et export du modèle de détection du port du casque (YOLO11n), puis réglage de la règle de décision par passage.
Résultats chiffrés : `docs/resultats.md`. Justification des choix : `docs/methodologie.md`. Dataset : `docs/dataset.md`.

## Organisation

| Dossier | Contenu |
|---|---|
| `donnees/` | Téléchargement, audit, nettoyage et découpage par vidéo du dataset AI City Challenge |
| `evaluation/` | Évaluation par passage (règle de décision) et analyses d'erreurs |
| `deploiement/` | Export NCNN et mesure de vitesse sur le Raspberry Pi |
| `entrainement_kaggle.ipynb` | La chaîne complète, à exécuter sur Kaggle (GPU T4) |

## Chaîne complète

| Étape | Commande ou cellule |
|---|---|
| 1. Téléchargement | `python model/donnees/telecharger_dataset.py` (clé `ROBOFLOW_API_KEY` requise) |
| 2. Audit | `python model/donnees/audit_dataset.py data/ai-city-v1 rapport_audit` |
| 3. Nettoyage | `python model/donnees/nettoyer_dataset.py data/ai-city-v1 data/ai-city-clean` |
| 4. Découpage (fait une fois) | `python model/donnees/decouper_stratifie.py data/ai-city-clean rapport_audit/videos.csv model/donnees/decoupage.csv` |
| 5. Construction d'un pli | `python model/donnees/construire_fold.py data/ai-city-clean model/donnees/decoupage.csv K data/foldK` |
| 6. Validation croisée, choix de l'époque, entraînement final, test | notebook, sections 2 à 4 |
| 7. Réglage de la règle de décision, mesure par passage | notebook, section 5 (`evaluation/evaluer_passages.py`) |
| 8. Export NCNN 544x960 | `python model/deploiement/export.py models/helmet_yolo11n_final.pt` |
| 9. Vitesse sur le Pi | `python model/deploiement/mesurer_vitesse_pi.py models/helmet_yolo11n_544x960_ncnn_model <dossier_images>` |

Le découpage est figé dans `donnees/decoupage.csv` : l'étape 4 n'est pas à refaire, elle sert seulement à justifier le fichier.

## Analyses ponctuelles

- `evaluation/analyse_undefined.py <dossier_labels>` : nature de la classe `undefined` (à l'origine du choix de ne pas juger les passagers).
- `evaluation/analyse_erreurs.py <best.pt> <dossier_valid> <imgsz> <planche.jpg>` : confusions DNoHelmet vers DHelmet, par vidéo, avec une planche d'exemples.

## Livrables

Les poids ne sont pas dans Git. Ils sont publiés dans la Release `modele-v1` du dépôt :

```bash
gh release download modele-v1 -D models/
cd models && unzip -o helmet_yolo11n_544x960_ncnn_model.zip
```

| Fichier | Usage |
|---|---|
| `helmet_yolo11n_final.pt` | Modèle PyTorch final (82 vidéos, époque 17) |
| `helmet_yolo11n_544x960_ncnn_model.zip` | Modèle déployé sur le Pi (NCNN, entrée 544x960) |

## Résultats principaux

- Par image, sur le test : mAP50 global 0,635, DNoHelmet 0,443 (validation croisée : 0,64 ± 0,03 et 0,51 ± 0,12).
- Par passage d'au moins 2 s, sur la validation croisée : environ 38 % des motards sans casque reçoivent le message, environ 5 % des motards casqués le reçoivent à tort.
