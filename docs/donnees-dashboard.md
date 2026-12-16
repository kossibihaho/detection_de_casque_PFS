# Partie 3 : données et tableau de bord

Compte rendu du travail réalisé sur la partie 3 (`docs/repartition/03-donnees-dashboard.md`) : base SQLite, API de statistiques et tableau de bord Web. Le tableau de bord fonctionne entièrement hors-ligne : aucune bibliothèque, police ou image n'est chargée depuis un site externe.

## Résumé

| Élément | Réalisation |
|---|---|
| Stockage | Base SQLite locale `data/events.db`, une table `events` |
| Serveur | Flask, lecture seule sur la base |
| Graphiques | Chart.js 4.6.3, fichier embarqué dans le dépôt (licence MIT) |
| Accès | Page de connexion, affichage sur ordinateur et téléphone |
| Développement autonome | Faux événements et faux état système, avec un mode en continu |
| Tests | 89 tests automatiques (bibliothèque standard `unittest`) |

Fichiers produits :

| Rôle | Fichier |
|---|---|
| Événement et validation | `common/events.py` |
| Base et statistiques | `edge/database.py` |
| Serveur, API, export CSV | `dashboard/app.py` |
| Pages | `dashboard/templates/index.html`, `login.html` |
| Page de connexion : images et script | `dashboard/static/img/` (photo de fond, logos GreenUCA et ENSA), `dashboard/static/login.js` |
| Style et graphiques | `dashboard/static/style.css`, `dashboard.js` |
| Chart.js | `dashboard/static/vendor/chart.umd.js`, `LICENSE-chartjs.md` |
| Faux événements, faux état | `dashboard/fake_events.py`, `fake_status.py` |
| Import des événements de la partie 2 | `dashboard/import_events.py` |
| Format de l'état système | `docs/etat-systeme.md` |
| Tests | `tests/test_database.py`, `test_stats.py`, `test_dashboard.py`, `test_dashboard_pages.py`, `test_dashboard_auth.py`, `test_import_events.py` |

## Décisions

| Sujet | Décision | Raison |
|---|---|---|
| Framework | Flask | Hors-ligne, léger, suffisant pour une lecture seule |
| Graphiques | Chart.js embarqué | Exigence du cahier des charges, fonctionne sans Internet |
| Doublons | Ignorés par `event_id` | Un passage ne doit être compté qu'une fois |
| Passages incertains | Hors du taux de casque, dans le total | Ne pas fausser le pourcentage |
| État du système | Fichier `status.json` séparé | Ne pas modifier le contrat commun |
| Accès | Mot de passe | Demande de l'équipe ; `admin` / `admin` à changer avant tout usage réseau |
| Base | Une connexion par opération, mode WAL | Un programme écrit, un autre lit |
| Serveur | Serveur Flask intégré, hôte `127.0.0.1` par défaut | Usage local ; `0.0.0.0` pour le réseau local |

## Vérifications

| Vérification | Résultat |
|---|---|
| Tests automatiques (6 modules) | 89 tests, tous réussis, sans avertissement de ressource non fermée |
| Cohérence API et base | Chiffres identiques |
| Aucune ressource externe | Test des gabarits et des fichiers statiques ; aucune requête hors du serveur local observée dans un navigateur |
| Navigateur (Chrome) | Graphiques, infobulles, clavier, périodes, période sans passage, export, mode sombre, 360 px sans défilement horizontal, connexion et déconnexion : conformes |
| Données de démonstration | 45 jours à environ 80 passages par jour ; relance sans doublon |

## Utilisation

Depuis la racine du projet :

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install flask pyyaml
cp config/config.example.yaml config/config.yaml

python -m dashboard.fake_events --jours 45 --par-jour 80 --graine 42 --base data/events.db
python -m dashboard.app
```

Puis ouvrir http://127.0.0.1:5000 (identifiants de `config/config.yaml`). Pour voir les chiffres évoluer, ajouter `--direct` à la commande `fake_events` dans un second terminal. Pour afficher le tableau de bord sur un téléphone du même réseau, mettre `dashboard.host: 0.0.0.0` dans `config/config.yaml`, changer le mot de passe, puis ouvrir `http://<adresse de la machine>:5000`.

Réglages de `config/config.yaml` utilisés par cette partie :

| Clé | Rôle | Défaut |
|---|---|---|
| `database.path` | Fichier de la base | `data/events.db` |
| `dashboard.host`, `dashboard.port` | Adresse et port du serveur | `127.0.0.1`, `5000` |
| `dashboard.status_file` | Fichier d'état système | `data/status.json` |
| `dashboard.login.enabled`, `username`, `password` | Connexion | activée, `admin` / `admin` |
| `dashboard.login.secret_key` | Clé de session (facultative) | aléatoire à chaque démarrage |

Tests :

```bash
python -m unittest tests.test_database tests.test_stats tests.test_dashboard tests.test_dashboard_pages tests.test_dashboard_auth tests.test_import_events
```

## Interfaces avec les autres parties

La partie 3 ne communique avec les autres parties que par le contrat commun et deux fichiers.

| Avec | Ce que la partie 3 fournit | Ce qu'elle lit |
|---|---|---|
| Partie 2 (traitement embarqué) | `edge.database.init_db()` et `add_event(Event)` ; `dashboard/import_events.py` ; un simulateur de passages | `data/events.jsonl` (via l'import), ou directement `data/events.db`, et `data/status.json` |
| Partie 1 (IA) | Rien directement | Rien directement ; la qualité du modèle se voit dans la part de passages incertains |
| Partie 4 (LED, déploiement, tests) | Une API JSON (`/api/summary`) utilisable par le panneau, l'export CSV pour les mesures, les tests | Rien |

Aujourd'hui, `edge/main.py` écrit chaque passage dans `data/events.jsonl` (un objet JSON par ligne, produit par `common.events.make_event`). Le programme `dashboard/import_events.py` les copie dans la base du tableau de bord, sans doublon et sans modifier le code de la partie 2 :

```bash
python -m dashboard.import_events            # importe le fichier une fois
python -m dashboard.import_events --suivre   # reste actif et importe les nouveaux passages
```

Les lignes illisibles ou invalides sont comptées et ignorées. Une ligne en cours d'écriture est reprise à la lecture suivante, et un fichier remplacé est relu depuis le début.

Autre possibilité, si la partie 2 préfère écrire directement dans la base, appel attendu une fois par passage validé :

```python
from datetime import datetime
from common.events import Event, make_event_id
from edge import database

database.init_db()                      # une fois, au démarrage
ts = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
database.add_event(Event(
    event_id=make_event_id(ts, track_id),
    timestamp=ts,
    camera_id="cam01",
    track_id=track_id,
    status="helmet",                    # helmet, no_helmet ou uncertain
    confidence=0.87,                    # entre 0 et 1
    frames_observed=21,
))
```

Le fichier `data/status.json` suit le format de `docs/etat-systeme.md`. Il est écrit par la partie 2 ; la fonction `write_status` de `dashboard/fake_status.py` fait une écriture atomique et peut être reprise.

## Limites connues

- Le tableau de bord n'a pas été essayé avec le traitement embarqué réel (modèle YOLO et vidéo) : l'import a été testé avec des événements produits par `make_event`, au format de `edge/main.py`.
- La partie 2 n'écrit pas encore `data/status.json` : sans lui, le bandeau d'état système reste vide.
- Il n'a pas été installé ni mesuré sur le Raspberry Pi.
- Le format de `status.json` est une proposition à valider avec la partie 2.
- Les identifiants `admin` / `admin` et la clé de session aléatoire sont des réglages de développement.
- Le serveur Flask intégré est prévu pour un réseau local, pas pour Internet.

## Sources

- Chart.js 4.6.3, licence MIT : https://www.chartjs.org
- Contrat commun et fiche de la partie : `docs/repartition/00-contrat-commun.md`, `docs/repartition/03-donnees-dashboard.md`
