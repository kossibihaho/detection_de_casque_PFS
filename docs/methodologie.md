# Méthodologie d'entraînement

Ce document fixe les choix de la chaîne d'entraînement et leur justification. Toute modification passe par une expérience mesurée (voir `docs/resultats.md`).

## Données

- Dataset : AI City Challenge Track 5, copie Roboflow version 1 (voir `docs/dataset.md`).
- Nettoyage : vidéo 001 exclue, une boîte vide supprimée (`model/nettoyer_dataset.py`).
- Découpage : par vidéo, équilibré en classes et en contraste (`model/decouper_stratifie.py`, `model/decoupage.csv`).
  - `test` : 15 vidéos, réservées à l'évaluation finale, jamais utilisées avant.
  - `fold0` à `fold4` : 82 vidéos. Les expériences utilisent `fold0` en validation ; la validation croisée utilise les 5 plis.

## Choix de la référence

| Choix | Décision | Justification |
|---|---|---|
| Modèle | YOLO11n pré-entraîné sur COCO | Seule taille réaliste sur un Raspberry Pi 4 ; apprentissage par transfert |
| Résolution | 960 px, à confirmer | Hypothèse issue des essais préliminaires sur Colab (+0,066 de mAP50 par rapport à 640 px, ancien découpage). Revérifiée par un essai à 640 px sur le pli 0 |
| Format d'inférence | Carré ; format 16:9 évalué au déploiement | Le réseau est entièrement convolutif et accepte une entrée rectangulaire |
| Augmentations | Paramètres par défaut d'Ultralytics | La référence reste simple ; les augmentations ciblées sont évaluées séparément |
| Déséquilibre des classes | Non corrigé | La qualité d'image est la cause principale des erreurs observées ; rééquilibrage évalué séparément |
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
