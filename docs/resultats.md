# Résultats expérimentaux (précision, FPS, fiabilité)

## Dataset : découpage par vidéo

Dataset AI City Challenge Track 5, version 1 de la copie Roboflow (voir `model/dataset.yaml`).
Découpage refait par vidéo avec `model/split_par_video.py` (graine 42), pour qu'aucune scène ne soit partagée entre deux ensembles.

| Ensemble | Vidéos | Images | DHelmet | DNoHelmet | motorbike | undefined |
|---|---|---|---|---|---|---|
| train | 69 | 2 781 | 4 502 | 1 894 | 6 645 | 1 166 |
| valid | 15 | 734 | 1 226 | 488 | 1 812 | 368 |
| test | 14 | 653 | 1 400 | 507 | 2 238 | 653 |
| **Total** | **98** | **4 168** | **7 128** | **2 889** | **10 695** | **2 187** |

Constats :
- La copie Roboflow contient 98 vidéos sur les 100 du challenge d'origine.
- Rapport conducteurs avec casque / sans casque : 2,38 en train, 2,51 en validation, 2,76 en test.
- L'ensemble de test contient davantage de `undefined` (13,6 % des boîtes contre 8,2 % en train) : il est légèrement plus difficile que l'entraînement. Le découpage n'est pas modifié pour autant, afin de ne pas biaiser l'évaluation.

## Modèle de référence : YOLO11n, 640 px (15/12/2026)

Entraînement sur Google Colab (Tesla T4), Ultralytics 8.4.239, PyTorch 2.14.1, Python 3.13.
Paramètres : `yolo11n.pt` pré-entraîné, imgsz 640, batch 16, epochs 50, patience 15, seed 0.
Arrêt anticipé à l'époque 33 (meilleure époque : 18), durée 35 min.

Résultats sur l'ensemble de validation (15 vidéos, 734 images) :

| Classe | Précision | Rappel | mAP50 | mAP50-95 |
|---|---|---|---|---|
| DHelmet | 0,715 | 0,750 | 0,765 | 0,463 |
| DNoHelmet | 0,416 | 0,514 | 0,428 | 0,251 |
| motorbike | 0,769 | 0,825 | 0,852 | 0,473 |
| undefined | 0,351 | 0,240 | 0,252 | 0,101 |
| **Toutes** | **0,563** | **0,582** | **0,574** | **0,322** |

Constats :
- Les deux-roues sont bien détectés ; la classe `DNoHelmet`, la plus importante pour la sensibilisation, est le point faible.
- Les pertes d'entraînement baissent jusqu'à la fin alors que le mAP de validation plafonne dès l'époque 6 : le modèle généralise mal aux vidéos qu'il n'a pas vues.
