# 3. Données et tableau de bord

**Responsable :** à compléter
**Dossiers :** `edge/database.py`, `dashboard/`

## Objectif

Enregistrer les événements de passage et les présenter dans une interface Web locale, lisible par une personne non technique.

## Entrées

- Les événements définis dans le contrat commun

## Sorties

- Une base SQLite locale
- Un tableau de bord Web accessible depuis le réseau local

## Tâches

- [ ] Schéma de la base SQLite
- [ ] Fonctions d'écriture et de lecture des événements
- [ ] Générateur de faux événements pour développer en autonomie
- [ ] API de statistiques : total des passages, taux de port du casque, répartition par heure et par jour
- [ ] Pages Web : vue d'ensemble, graphiques, filtre par période
- [ ] Indicateur d'état du système (dernier événement reçu)
- [ ] Export des données (CSV) pour le rapport

## Critères de validation (à valider en équipe)

- Le dashboard fonctionne sans connexion Internet (aucune bibliothèque chargée depuis un site externe)
- Les statistiques affichées correspondent exactement au contenu de la base
- Page lisible sur ordinateur et sur téléphone

## Dépendances

- A besoin de : contrat commun
- Bloque : rien, peut avancer en parallèle dès le début

## Points ouverts

- Framework Web retenu
- Accès protégé par mot de passe ou non
- Durée de conservation des données
