# Détection du port du casque : PFS GreenUCA

Système embarqué qui analyse le flux d'une caméra IP, détecte les motocyclistes, vérifie le port du casque et affiche des messages de prévention sur un panneau LED. Les statistiques sont consultables sur un tableau de bord Web local.

## Organisation du dépôt

| Dossier | Rôle |
|---|---|
| common/ | Interfaces et format des événements partagés |
| camera/ | Acquisition vidéo (RTSP ou fichier) |
| model/ | Entraînement et export des modèles (détecteur et classifieur de tête) |
| edge/ | Traitement sur le Raspberry Pi |
| dashboard/ | Tableau de bord Web |
| led/ | Panneau LED réel et simulateur |
| simulation/ | Flux RTSP de test |
| deploy/ | Installation sur le Pi |
| docs/ | Architecture et résultats |

## Démarrage

1. Copier `config/config.example.yaml` en `config/config.yaml` et le compléter.
2. Installer les dépendances : `pip install -r requirements.txt`
3. Télécharger les modèles (non versionnés) : `gh release download modele-v2 -D models/` puis `python -m zipfile -e models/modele-v2.zip models/`
4. Lancer le traitement : `python -m edge.main --show` (voir `docs/repartition/02-traitement-embarque.md`)

## Règles de l'équipe

- `main` contient toujours une version fonctionnelle.
- Une branche par fonctionnalité : `feature/nom`.
- Fusion uniquement par Pull Request relue par un autre membre.

## Dataset

Les images ne sont pas dans le dépôt. Pour les télécharger et les préparer, suivre [docs/dataset.md](docs/dataset.md).
