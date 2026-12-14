# Répartition des tâches

Ce dossier décrit le travail logiciel de chaque membre de l'équipe. La partie matériel (câblage, alimentation, installation de la caméra) est traitée à part.

## Rôles

| N° | Rôle | Responsable | Dossiers du dépôt | Spécification |
|---|---|---|---|---|
| 1 | Intelligence artificielle | À compléter | model/ | [01](01-intelligence-artificielle.md) |
| 2 | Traitement embarqué | À compléter | camera/, edge/, simulation/ | [02](02-traitement-embarque.md) |
| 3 | Données et tableau de bord | À compléter | edge/database.py, dashboard/ | [03](03-donnees-dashboard.md) |
| 4 | Sensibilisation, intégration et qualité | À compléter | led/, deploy/, tests/, docs/ | [04](04-sensibilisation-integration.md) |

Le [contrat commun](00-contrat-commun.md) doit être validé par les 4 membres avant le début du développement.

## Dépendances
Membre 1 (modèle) ──► Membre 2 (détection, comptage) ──► Membre 3 (dashboard)
                                                    └──► Membre 4 (panneau LED)


Pour que personne n'attende :
- le membre 2 démarre avec un modèle YOLO pré-entraîné générique ;
- les membres 3 et 4 travaillent avec de faux événements respectant le contrat commun.

## Travail collectif

- Validation du contrat commun : début du projet
- Choix des classes du modèle : début du projet
- Intégration sur le matériel : fin du projet
- Rapport et démonstration : fin du projet, chacun rédige sa partie

## Règles

- Toute modification du contrat commun passe par une Pull Request relue par les 4 membres.
- Chaque tâche d'une spécification correspond à une Issue GitHub.
- Une spécification évolue avec le projet : la mettre à jour quand une décision change.
