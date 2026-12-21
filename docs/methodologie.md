# Méthodologie d'entraînement

Ce document fixe les choix de la chaîne d'entraînement et leur justification. Toute modification passe par une expérience mesurée (voir `docs/resultats.md`).

## Données

- Dataset : AI City Challenge Track 5, copie Roboflow version 1 (voir `docs/dataset.md`).
- Nettoyage : vidéo 001 exclue, une boîte vide supprimée (`model/donnees/nettoyer_dataset.py`).
- Découpage : par vidéo, équilibré en classes et en contraste (`model/donnees/decouper_stratifie.py`, `model/donnees/decoupage.csv`).
  - `test` : 15 vidéos, réservées à l'évaluation finale, jamais utilisées avant.
  - `fold0` à `fold4` : 82 vidéos. Les expériences utilisent `fold0` en validation ; la validation croisée utilise les 5 plis.

## Choix de la référence

| Choix | Décision | Justification |
|---|---|---|
| Modèle | YOLO11n pré-entraîné sur COCO | Seule taille réaliste sur un Raspberry Pi 4 ; apprentissage par transfert |
| Résolution | 960 px | Confirmée par E2 : à 640 px, DNoHelmet perd 0,079 et le global 0,041 sur le pli 0 |
| Format d'inférence | 16:9 (544x960) au déploiement | Fidélité de 100 % avec PyTorch, 44 % de calcul en moins que 960x960 |
| Augmentations | Paramètres par défaut d'Ultralytics | La référence reste simple ; augmentations ciblées testées en E3, sans gain |
| Déséquilibre des classes | Non corrigé | La qualité d'image est la cause principale des erreurs observées ; rééquilibrage testé en E1, sans gain |
| Durée | 100 époques maximum, arrêt après 20 époques sans progrès | Les essais préliminaires culminaient vers l'époque 15 à 18 |
| Matériel | 1 GPU Tesla T4 (Kaggle), images en mémoire vive | Reproductibilité et vitesse |
| Graine | 0 | Reproductibilité |

## Règle de sélection

Métrique principale : mAP50 de la classe `DNoHelmet` sur la validation.
Contrainte : le mAP50 global ne doit pas baisser de plus de 0,02 par rapport à la référence.

## Règles des expériences

- Un seul changement par expérience.
- Chaque expérience est consignée dans `docs/resultats.md` : configuration, durée, métriques par classe.
- L'ensemble `test` n'est utilisé qu'une fois, pour le modèle final.

## Suite de la démarche

- Bruit entre graines mesuré sur le pli 0 (jusqu'à 0,10 sur DNoHelmet) : un gain sur une seule graine doit dépasser 0,06, sinon il est confirmé avec une seconde graine.
- Validation croisée sur les 5 plis pour estimer la performance (DNoHelmet 0,51 ± 0,12) et choisir l'époque de l'entraînement final (époque 17, maximum de la courbe moyenne lissée).
- Entraînement final sur les 82 vidéos avec le même plan (100 époques prévues, sans validation), checkpoint de l'époque 17.
- Règle de décision par passage réglée sur les prédictions des 5 modèles de validation croisée, chacun sur son propre pli, avec un critère fixé à l'avance (fausses alertes au plus 5 %).
- Test utilisé une seule fois pour le modèle (par image), puis une seule fois pour la règle (par passage). Aucune décision n'a été prise à partir de ses résultats.

## Deuxième étape : classifieur de tête (modèle v2)

Constat sur le modèle v1 : les erreurs portent sur la classe `DNoHelmet` et sont visuelles (tête petite, floue, vue de dos). Le détecteur doit à la fois trouver la personne et juger un détail qui occupe quelques pixels de son image réduite à 544x960.

| Choix | Décision | Justification |
|---|---|---|
| Architecture | Deux étapes : le détecteur v1 trouve les personnes, un classifieur juge la tête | Le classifieur voit la tête dans l'image en pleine résolution. AUC 0,89 sur la tête contre 0,58 sur le corps entier (validation croisée, vraies boîtes) |
| Recadrage | Carré de côté 40 % de la hauteur de la boîte, en haut de la boîte | Un recadrage à 50 % a fait moins bien (AUC 0,87) |
| Classifieur | `yolo11s-cls`, 96 px, 20 époques | Comparé à yolo11n-cls 96 px, yolo11n-cls 128 px et à une 3e classe « inconnu » : meilleur rappel des sans casque de bout en bout. Coût : 0,27 GFLOP par tête |
| Données | Les 9 966 boîtes `DHelmet` / `DNoHelmet` déjà annotées, même découpage par vidéo | Aucune nouvelle photo |
| Règle par passage | §9 du cahier des charges : vote pondéré confiance x surface, 5 images minimum, seuil 0,6, probabilité minimale 0,5 | Réglée en validation croisée de bout en bout, avec un détecteur entraîné par pli |
| Critère de sélection | Fausses alertes au plus 5 % et précision des alertes au moins 85 % ; à défaut, meilleure précision | Fixé avant de regarder le test |

Le test (15 vidéos) n'a été utilisé qu'une fois, après le choix de toutes les variantes.

La chaîne du détecteur est dans `model/notebooks/01_detecteur_kaggle.ipynb`, celle du classifieur de tête dans `model/notebooks/02_deux_etapes_kaggle.ipynb` (ordre des étapes : `model/README.md`).
