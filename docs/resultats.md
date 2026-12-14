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
