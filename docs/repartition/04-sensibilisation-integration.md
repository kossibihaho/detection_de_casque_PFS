# 4. Sensibilisation, intégration et qualité

**Responsable :** à compléter
**Dossiers :** `led/`, `deploy/`, `tests/`, `docs/`

## Objectif

Afficher les bons messages au bon moment sur le panneau LED, rendre le prototype autonome sur le Raspberry Pi et mesurer ses performances globales.

## Entrées

- Les événements définis dans le contrat commun
- La documentation du contrôleur du panneau LED

## Sorties

- Un module LED fonctionnant en simulation puis sur le vrai panneau
- Un Raspberry Pi qui lance le système seul au démarrage
- Les résultats de mesures pour le rapport

## Tâches

**Panneau LED**
- [ ] Identification du contrôleur et de son mode de communication
- [ ] Simulateur de panneau (fenêtre ou page Web)
- [ ] Règles d'affichage : message par statut, durée, message par défaut au repos
- [ ] Pilote du vrai contrôleur (selon compatibilité)

**Intégration**
- [ ] Script d'installation `deploy/setup_pi.sh`
- [ ] Démarrage automatique des services au lancement du Pi
- [ ] Redémarrage automatique en cas de plantage

**Qualité**
- [ ] Tests des modules (comptage, base, messages)
- [ ] Protocole de mesure : vidéos de test, comptage manuel de référence
- [ ] Campagne de mesures finale : précision, temps de traitement, fiabilité sur une longue durée
- [ ] Coordination du rapport et de `docs/`

## Critères de validation (à valider en équipe)

- Le message change dans un délai court après un passage (délai à fixer)
- Après une coupure de courant, le système redémarre seul
- Résultats reproductibles et documentés dans `docs/resultats.md`

## Dépendances

- A besoin de : contrat commun, accès au panneau et au Pi
- Bloque : démonstration finale

## Points ouverts

- Compatibilité du contrôleur LED (plan B si protocole fermé)
- Liste définitive des messages
- Durée du test de fiabilité
