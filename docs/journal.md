# Journal de bord

Suivi chronologique des travaux et des décisions de l'équipe.

## 14/12/2026 : cadrage, dépôt et dataset

### Cadrage
- Analyse du sujet PFS et choix de la démarche : développement complet en simulation, avec tests matériels précoces sur les points à risque (vitesse du Raspberry Pi, contrôleur LED, images réelles de la caméra).
- Rédaction du cahier des charges (`docs/Cahier_des_charges_detection_port_du_casque.pdf`), à soumettre à l'encadrant.
- Répartition en 4 rôles, spécifiée dans `docs/repartition/`.

### Matériel reçu
| Élément | Référence |
|---|---|
| Ordinateur embarqué | Raspberry Pi 4 Model B, 8 Go |
| Alimentation PoE du Pi | Raspberry Pi PoE+ HAT |
| Caméra | Hikvision DS-2CD1083G2-LIU (8 MP, objectif 2,8 mm) |
| Switch | Dahua DH-PFS3008-8GT-L (sans PoE) |
| Stockage | microSD SanDisk Ultra 64 Go |

Points ouverts : le switch ne fournit pas de PoE, un injecteur est nécessaire pour la caméra ; le contrôleur du panneau LED reste à identifier.

### Dépôt GitHub
- Structure du projet, `.gitignore` (données, modèles, secrets) et `.gitattributes` (fins de ligne LF pour le Pi).
- Spécifications de répartition et contrat commun.

### Dataset
- Choix du dataset AI City Challenge Track 5 : images de caméras de circulation, proches de notre cas d'usage.
- Version utilisée : 1, avec les classes `DHelmet`, `DNoHelmet`, `motorbike`, `undefined`.
- Constats : les boîtes `DHelmet` et `DNoHelmet` couvrent le conducteur entier ; environ 2,4 conducteurs avec casque pour 1 sans casque.
- Analyse de `undefined` (`model/analyse_undefined.py`, `model/voir_undefined.py`) : 61 % de ces boîtes chevauchent un conducteur (passagers) ; le reste correspond à des conducteurs impossibles à classer ; présentes dans 54 vidéos sur 98.
- Décision : conserver les 4 classes ; `undefined` ne vote pas dans la décision de passage.
- Découpage refait par vidéo (`model/split_par_video.py`) pour éviter qu'une même scène apparaisse en entraînement et en test.
- Résultat : 69 vidéos en entraînement (2 781 images), 15 en validation (734), 14 en test (653) ; détail dans `docs/resultats.md`.

## 15/12/2026 : reprise sur Kaggle, phases 1 à 3

Reprise complète de la préparation des données sur Kaggle (2 x Tesla T4, Ultralytics 8.4.239, PyTorch 2.11).

- **Audit** (`model/audit_dataset.py`) : 4 168 images lisibles en 1280 x 720 ; une boîte vide, aucune autre anomalie technique. 29 vidéos sur 98 ne contiennent aucun conducteur sans casque, et 10 vidéos concentrent 35 % des `DNoHelmet`. Les images successives d'une même vidéo sont très proches (environ une image toutes les 0,4 s).
- **Nettoyage** (`model/nettoyer_dataset.py`) : vidéo 001 exclue (motard non annoté, boîte mal placée) ; boîte vide supprimée. Les vidéos 013, 080 et 099 sont conservées : leurs motos manquantes sont coupées par le bord ou masquées. Résultat : 4 118 images, 97 vidéos.
- **Découpage** (`model/decouper_stratifie.py`, `model/decoupage.csv`) : 15 vidéos de test figées, et 5 plis de 16 ou 17 vidéos pour l'entraînement, la validation et la validation croisée. Équilibre recherché sur les images, les 4 classes (poids triple pour `DNoHelmet`) et les vidéos à faible contraste ; écart maximal de 2 points sur `DNoHelmet`. Les vidéos difficiles (027, 079, 091, 094, 096) sont réparties entre plusieurs plis.
- Note : la vidéo 059, désormais dans le groupe `test`, avait été visualisée lors de l'analyse des erreurs sur Colab. Aucune décision n'a été tirée de cette vidéo en particulier ; le risque de biais sur l'évaluation finale est jugé négligeable.
