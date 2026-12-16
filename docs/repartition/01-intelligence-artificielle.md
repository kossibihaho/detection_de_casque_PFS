# 1. Intelligence artificielle

**Responsable :** à compléter
**Dossier :** `model/`

## Objectif

Fournir un modèle capable de détecter les motocyclistes et de déterminer s'ils portent un casque, assez léger pour tourner sur un Raspberry Pi 4 sans accélérateur.

## Entrées

- Datasets publics de détection du casque
- Images et vidéos du campus prises avec la caméra du projet
- Contraintes du Raspberry Pi 4 (8 Go RAM, processeur uniquement)

## Sorties

- Le modèle exporté pour le Pi (stocké hors Git : Releases ou Drive)
- Le fichier `model/donnees/dataset.yaml`
- Un tableau comparatif des modèles testés, dans `docs/resultats.md`

## Tâches

- [ ] État de l'art des approches de détection du casque
- [x] Recherche et sélection de datasets publics
- [ ] Collecte et annotation d'images du campus
- [x] Séparation du dataset en entraînement, validation et test
- [x] Entraînement d'un premier modèle de référence
- [ ] Comparaison d'au moins deux architectures ou tailles de modèle
- [x] Évaluation : précision, rappel, mAP, matrice de confusion
- [x] Export et optimisation pour le Pi (quantification, format adapté)
- [ ] Mesure de la vitesse d'inférence sur le Pi

## Critères de validation (à valider en équipe)

- mAP@0.5 sur le jeu de test : objectif à fixer après le premier modèle
- Vitesse sur le Pi suffisante pour suivre un motard (ordre de grandeur visé : quelques images par seconde)
- Évaluation faite aussi sur des images du campus, pas seulement sur le dataset public

## Dépendances

- A besoin de : vidéos réelles du campus (accès à la caméra)
- Bloque : membre 2 pour l'intégration du modèle final

## Décisions prises

- Classe passager : non jugée, rangée dans undefined (classes du dataset conservées, voir le contrat commun).
- Résolution d'entrée : 960 px à l'entraînement, 544x960 (16:9) au déploiement.
- Format d'export : NCNN, sans quantification (fidélité de 100 % avec PyTorch).

## Restant

- Mesure de la vitesse sur le Pi (model/deploiement/mesurer_vitesse_pi.py), dès que l'alimentation est réglée.
- Évaluation sur des images du campus, dès que la caméra est installée.
- Comparaison d'architectures : seul YOLO11n a été entraîné, les modèles plus gros étant trop lents pour un Pi 4 sans accélérateur ; à justifier dans le rapport.
