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
- Le fichier `model/dataset.yaml`
- Un tableau comparatif des modèles testés, dans `docs/resultats.md`

## Tâches

- [ ] État de l'art des approches de détection du casque
- [ ] Recherche et sélection de datasets publics
- [ ] Collecte et annotation d'images du campus
- [ ] Séparation du dataset en entraînement, validation et test
- [ ] Entraînement d'un premier modèle de référence
- [ ] Comparaison d'au moins deux architectures ou tailles de modèle
- [ ] Évaluation : précision, rappel, mAP, matrice de confusion
- [ ] Export et optimisation pour le Pi (quantification, format adapté)
- [ ] Mesure de la vitesse d'inférence sur le Pi

## Critères de validation (à valider en équipe)

- mAP@0.5 sur le jeu de test : objectif à fixer après le premier modèle
- Vitesse sur le Pi suffisante pour suivre un motard (ordre de grandeur visé : quelques images par seconde)
- Évaluation faite aussi sur des images du campus, pas seulement sur le dataset public

## Dépendances

- A besoin de : vidéos réelles du campus (accès à la caméra)
- Bloque : membre 2 pour l'intégration du modèle final

## Points ouverts

- Classe passager : oui ou non ?
- Résolution d'entrée du modèle
- Format d'export retenu
