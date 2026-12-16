# Résultats expérimentaux (précision, FPS, fiabilité)

## Dataset : découpage par vidéo

Dataset AI City Challenge Track 5, version 1 de la copie Roboflow (voir `model/donnees/dataset.yaml`).
Découpage refait par vidéo avec `model/split_par_video.py` (graine 42 ; ancien découpage des essais Colab, remplacé par model/donnees/decoupage.csv), pour qu'aucune scène ne soit partagée entre deux ensembles.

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

## Essai 2 : YOLO11n, 960 px (15/12/2026)

Un seul changement par rapport à la référence : `imgsz` passe de 640 à 960.
Arrêt anticipé à l'époque 30 (meilleure époque : 15), durée 54 min, mémoire GPU 5,4 Go.

| Classe | mAP50 à 640 | mAP50 à 960 | Écart |
|---|---|---|---|
| DHelmet | 0,765 | 0,805 | +0,040 |
| DNoHelmet | 0,428 | 0,480 | +0,052 |
| motorbike | 0,852 | 0,861 | +0,009 |
| undefined | 0,252 | 0,415 | +0,163 |
| **Toutes** | **0,574** | **0,640** | **+0,066** |

Constats :
- La résolution améliore toutes les classes, surtout les petits objets (`undefined`, rappel de `DHelmet` de 0,750 à 0,806).
- `DNoHelmet` reste la classe la plus faible ; sa précision ne bouge presque pas (0,416 à 0,427).
- Le coût de calcul est environ 2,25 fois plus élevé : le choix entre 640 et 960 dépendra de la vitesse mesurée sur le Raspberry Pi.

## Analyse des erreurs sur DNoHelmet (essai 2, 960 px)

Conducteurs sans casque annotés en validation, prédits `DHelmet` par le modèle : 165 sur 488 (34 %).

| Groupe de vidéos | Vidéos | Erreurs | Taux |
|---|---|---|---|
| Scènes dégradées (brume, flou, obscurité) | 027, 079, 091, 094, 096 | 143 / 236 | 61 % |
| Scènes nettes | 005, 029, 059, 073, 085, 090 | 22 / 252 | 9 % |

Constats :
- 5 vidéos concentrent 87 % des erreurs : la cause principale est la qualité de l'image, pas un biais vers la classe majoritaire.
- En bonnes conditions, les erreurs restantes ont une confiance faible (0,39 à 0,61) : une partie sera classée `uncertain` par le vote sur la piste.
- Cas réellement difficile : motard de dos aux cheveux noirs, confondu avec un casque noir.
- Les métriques par image surpondèrent les motards visibles longtemps (vidéo 027 : 38 erreurs pour un nombre réduit de passages). L'évaluation finale se fera par passage (exigence EF5).

## Export NCNN des essais 1 et 2 (15/12/2026)

Export réalisé avec Ultralytics 8.4.239, NCNN 1.0.20261020, PNNX 20260526. Modèles stockés sur le Drive de l'équipe (`PFS_casque/modeles/`), hors Git.

Fidélité de l'export (mAP50 sur la validation) :

| Modèle | PyTorch | NCNN | Écart |
|---|---|---|---|
| YOLO11n 640 px | 0,574 | 0,573 | -0,001 |
| YOLO11n 960 px | 0,640 | 0,635 | -0,005 |

Vitesse d'inférence NCNN sur le CPU de Colab (2 cœurs virtuels Intel Xeon), à titre indicatif :

| Modèle | Inférence | Images/s |
|---|---|---|
| 640 px | 239 ms | 4,2 |
| 960 px | 558 ms | 1,8 |

Constats :
- L'export NCNN conserve les performances (écart inférieur à 0,01).
- Les petites différences viennent de l'entrée carrée figée du modèle NCNN, alors que la validation d'Ultralytics travaille en format rectangulaire.
- Piste d'optimisation : exporter au format 16:9 (par exemple 960 x 544) pour éviter les calculs sur les bandes de remplissage, soit environ 40 % de calcul en moins.
- À mesurer sur le Raspberry Pi 4 : la vitesse réelle décidera entre 640 et 960 px.

## Phase 5 : modèle de référence sur le nouveau découpage (Kaggle)

Configuration : YOLO11n pré-entraîné COCO, 960 px, batch 16, 100 époques max, patience 20, seed 0, 1 GPU Tesla T4, images en mémoire vive. Ultralytics 8.4.239, PyTorch 2.11.
Données : pli 0 (2 723 images d'entraînement, 773 de validation). Arrêt à l'époque 34, meilleure époque 14, durée 25 min.

| Classe | Précision | Rappel | mAP50 | mAP50-95 |
|---|---|---|---|---|
| DHelmet | 0,560 | 0,798 | 0,719 | 0,455 |
| DNoHelmet | 0,531 | 0,513 | 0,570 | 0,350 |
| motorbike | 0,791 | 0,928 | 0,927 | 0,531 |
| undefined | 0,683 | 0,270 | 0,445 | 0,214 |
| **Toutes** | **0,641** | **0,627** | **0,665** | **0,388** |

Constats :
- Résultats non comparables aux essais Colab (validation différente). Cette référence sert de base aux expériences de la phase 6.
- Le mAP50 de validation varie de plus de 0,07 d'une époque à l'autre : une mesure du bruit entre deux entraînements est nécessaire avant de conclure sur un écart.
- `best.pt` est choisi par Ultralytics sur un score global, pas sur le mAP50 de `DNoHelmet` (notre métrique principale).

## Expérience E1 : pondération de la perte par classe (`cls_pw=0.5`)

Seul changement par rapport à la référence : `cls_pw=0.5` (poids calculés : DHelmet 0,77, DNoHelmet 1,20, motorbike 0,62, undefined 1,42). Même graine (0) que la référence. Arrêt à l'époque 46, meilleure époque 26.

| Classe | Référence | E1 | Écart |
|---|---|---|---|
| DHelmet | 0,719 | 0,711 | -0,008 |
| DNoHelmet | 0,570 | 0,561 | -0,009 |
| motorbike | 0,927 | 0,930 | +0,003 |
| undefined | 0,445 | 0,441 | -0,004 |
| **Toutes** | **0,665** | **0,661** | **-0,004** |

Décision : changement non retenu. Le rappel de `DNoHelmet` ne progresse pas (0,513 à 0,499). La confusion entre casque et cheveux noirs est visuelle ; pondérer la perte selon la fréquence des classes ne la corrige pas.

Reproductibilité : la graine 1 relancée deux fois donne le même mAP50 de `DNoHelmet` (0,633 et 0,634). Les écarts entre graines viennent donc du hasard de l'initialisation, pas d'un défaut technique.

## E2 : résolution 640 (pli 0, graine 0)

| Classe | mAP50 réf. 960 | mAP50 E2 640 |
|---|---|---|
| DNoHelmet | 0,570 | 0,491 |
| DHelmet | 0,719 | 0,614 |
| motorbike | 0,927 | 0,907 |
| undefined | 0,445 | 0,483 |
| all | 0,665 | 0,624 |

Meilleure époque : 16, durée 14 min. Baisse de 0,079 sur DNoHelmet (supérieure au bruit de 0,063) et de 0,041 au global.
Décision : rejeté. La résolution 960 est confirmée.

## E3 : dégradations hors ligne brume, flou, sombre (pli 0, graine 0, 960)

Copies ajoutées : sombre 935, brume 908, flou 880, soit 5446 images d'entraînement.

| Classe | mAP50 réf. | mAP50 E3 |
|---|---|---|
| DNoHelmet | 0,570 | 0,598 |
| DHelmet | 0,719 | 0,713 |
| motorbike | 0,927 | 0,926 |
| undefined | 0,445 | 0,453 |
| all | 0,665 | 0,672 |

Rappel DNoHelmet : 0,513 vers 0,629. Meilleure époque : 14, durée 47 min.
Gain de 0,028 sur DNoHelmet, inférieur au seuil de 0,06 pour une seule graine.
Biais possible : deux fois plus d'itérations par époque.
Décision : rejeté après la graine 1 (voir ci-dessous).

## E3 : confirmation avec la graine 1

| DNoHelmet mAP50 | Graine 0 | Graine 1 | Moyenne |
|---|---|---|---|
| Référence | 0,570 | 0,633 | 0,602 |
| E3 | 0,598 | 0,501 | 0,550 |

Global graine 1 : 0,643 contre 0,679 pour la référence. Rappel DNoHelmet : 0,380.
Meilleure époque : 28, durée 1 h 06 (cache disque désactivé faute de place, sans effet sur le résultat).
Décision : rejeté. Le gain observé avec la graine 0 était dû au hasard.

## Bilan des expériences sur le pli 0

E1 (poids de classes), E2 (640) et E3 (dégradations) n'apportent aucun gain mesurable.
L'écart entre graines atteint 0,10 sur DNoHelmet pour une même configuration : sur un seul pli, seul un changement important serait détectable.
Configuration retenue : la référence (YOLO11n, 960, augmentations par défaut).
Étape suivante : validation croisée sur les 5 plis pour estimer la performance et fixer le nombre d'époques de l'entraînement final.

## Validation croisée sur 5 plis (configuration de référence, graine 0)

| Pli | DHelmet | DNoHelmet | motorbike | undefined | all | Meilleure époque |
|---|---|---|---|---|---|---|
| 0 | 0,719 | 0,570 | 0,927 | 0,445 | 0,665 | 14 |
| 1 | 0,710 | 0,601 | 0,797 | 0,465 | 0,643 | 24 |
| 2 | 0,773 | 0,336 | 0,862 | 0,579 | 0,637 | 17 |
| 3 | 0,779 | 0,607 | 0,909 | 0,341 | 0,659 | 17 |
| 4 | 0,595 | 0,419 | 0,802 | 0,536 | 0,588 | 22 |
| Moyenne | 0,715 | 0,507 | 0,859 | 0,473 | 0,638 | |
| Écart-type | 0,074 | 0,122 | 0,060 | 0,091 | 0,030 | |

Performance estimée par image : DNoHelmet mAP50 = 0,51 ± 0,12, global 0,64 ± 0,03.
L'écart entre plis (0,12) dépasse l'écart entre graines (0,06 à 0,10) : la performance dépend d'abord des vidéos.
Plis 2 et 4 difficiles : précision DNoHelmet proche de 0,38 (faux « sans casque »).
Entraînement final : 82 vidéos, même plan (epochs=100), sans validation, checkpoint de l'époque choisie sur la courbe moyenne des plis.

## Évaluation finale sur le test (15 vidéos, une seule fois)

| Classe | P | R | mAP50 | Validation croisée |
|---|---|---|---|---|
| DHelmet | 0,816 | 0,681 | 0,777 | 0,715 ± 0,074 |
| DNoHelmet | 0,320 | 0,605 | 0,443 | 0,507 ± 0,122 |
| motorbike | 0,813 | 0,835 | 0,866 | 0,859 ± 0,060 |
| undefined | 0,588 | 0,370 | 0,454 | 0,473 ± 0,091 |
| all |  |  | 0,635 | 0,638 ± 0,031 |

Toutes les classes restent dans la fourchette de la validation croisée : l'estimation était fiable.
Matrice de confusion (par vraie classe) : 70 % des DNoHelmet bien détectés, 10 % pris pour DHelmet, 13 % manqués.
Point faible : 23 % des DHelmet et 40 % des undefined sont prédits DNoHelmet, d'où une précision DNoHelmet de 0,32 par image.
Les seuils de la règle de décision par passage seront réglés sur les prédictions des plis de validation, jamais sur le test.

## Évaluation par passage

Script : model/evaluation/evaluer_passages.py.
Suivi : boîtes reliées d'une image à la suivante par la distance entre centres (au plus 1 hauteur de boîte par image, rapport des hauteurs au plus 1,5, trou de 2 images toléré).
L'IoU a été abandonné : à 0,4 s d'intervalle, les boîtes étroites d'un même motard ne se recouvrent plus (IoU médian 0,08, distance médiane 0,42 hauteur).
Passage évaluable : au moins 5 images annotées (environ 2 s de présence). Les passages plus courts sont surtout des motards au bord de l'image (56 % manqués pour 1 image, 9 % pour 5 images et plus).

### Réglage sur les 5 plis de validation (modèle de chaque pli sur sa propre validation)

Critère fixé avant le réglage : fausses alertes au plus 5 % des passages casqués, puis taux d'alerte maximal.
Réglage retenu : conf 0,55, au moins 2 images classées, majorité 70 %.

| Indicateur | Validation | Test |
|---|---|---|
| Sans casque alertés | 38 % [29 à 48 %] (36/94) | 57 % [33 à 79 %] (8/14) |
| Casqués accusés à tort | 4,9 % [2,7 à 8,5 %] (11/226) | 6,2 % [2,1 à 17 %] (3/48) |
| Précision des alertes | 39 % | 35 % |

Intervalles de Wilson à 95 %. Le test confirme la validation, qui reste l'estimation la plus précise.
En validation, 34 % des vrais sans casque (passages longs) sont jugés casque sur tout le passage : l'erreur dépend de la personne (cheveux foncés vus de dos), le vote ne peut donc pas la corriger.
Les alertes orphelines (sans conducteur évaluable derrière) viennent probablement des passagers (40 % des undefined prédits DNoHelmet) et de passages coupés.

## Export NCNN pour le Raspberry Pi

| Version | Calcul | Accord avec PyTorch (test) | Temps CPU Kaggle |
|---|---|---|---|
| NCNN 960x960 | 14,9 GFLOPs | 92 % | 202 ms |
| NCNN 544x960 | 8,4 GFLOPs | 100 % | 115 ms |

Accord : part des détections (conf au moins 0,55) retrouvées avec la même classe et un IoU d'au moins 0,5.
PyTorch recadre déjà les images en 544x960 à la prédiction : la version 16:9 reproduit exactement le système validé.
Version déployée : NCNN 544x960 (fidélité totale, 44 % de calcul en moins). Choix fait sur ces critères, pas sur les taux d'alerte du test.
Les temps Kaggle (processeur Intel) ne prédisent pas ceux du Pi (ARM) : mesure à faire avec model/deploiement/mesurer_vitesse_pi.py.
Fichier : helmet_yolo11n_544x960_ncnn_model.zip, Release modele-v1.
