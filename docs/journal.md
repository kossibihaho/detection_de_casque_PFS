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
- Version 2 écartée : une seule classe `person`, 6 440 boîtes toutes de classe 0.
- Version 1 retenue : classes `DHelmet`, `DNoHelmet`, `motorbike`, `undefined`.
- Constats : les boîtes `DHelmet` et `DNoHelmet` couvrent le conducteur entier ; environ 2,4 conducteurs avec casque pour 1 sans casque.
- Analyse de `undefined` (`model/analyse_undefined.py`, `model/voir_undefined.py`) : 61 % de ces boîtes chevauchent un conducteur (passagers) ; le reste correspond à des conducteurs impossibles à classer ; présentes dans 54 vidéos sur 98.
- Décision : conserver les 4 classes ; `undefined` ne vote pas dans la décision de passage.
- Découpage refait par vidéo (`model/split_par_video.py`) pour éviter qu'une même scène apparaisse en entraînement et en test.
- Résultat : 69 vidéos en entraînement (2 781 images), 15 en validation (734), 14 en test (653) ; détail dans `docs/resultats.md`.
