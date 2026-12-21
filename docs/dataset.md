# Dataset : téléchargement et préparation

Le modèle est entraîné sur une copie Roboflow du dataset du **AI City Challenge, Track 5** (détection du non-port du casque). Les images ne sont pas stockées dans ce dépôt : chaque membre télécharge le dataset, puis le nettoie et le découpe avec nos scripts. Le découpage étant figé dans `model/donnees/decoupage.csv`, tout le monde obtient exactement les mêmes ensembles.

## Source

| Élément | Valeur |
|---|---|
| Dataset utilisé | [AI City Challenge, copie Roboflow, version 1](https://universe.roboflow.com/thesis-dataset-dxaoy/ai-city-challenge/dataset/1) |
| Origine | [AI City Challenge](https://www.aicitychallenge.org/), Track 5 « Detecting Violation of Helmet Rule for Motorcyclists » |
| Contenu | 4 168 images (1280 x 720) extraites de 98 vidéos de caméras de circulation en Inde |
| Format | YOLOv11 (une image `.jpg` et un fichier d'annotations `.txt` par image) |
| Licence | CC BY 4.0 sur Roboflow ; dataset d'origine réservé à un usage académique. À citer dans le rapport, à ne pas redistribuer |

**Important : utiliser uniquement la version 1.** C'est la seule version de ce projet Roboflow qui contient les 4 classes attendues.

## Classes

| ID | Classe | Ce que la boîte entoure |
|---|---|---|
| 0 | `DHelmet` | Le conducteur entier, portant un casque |
| 1 | `DNoHelmet` | Le conducteur entier, sans casque |
| 2 | `motorbike` | Le deux-roues motorisé |
| 3 | `undefined` | Un passager, ou un conducteur impossible à classer |

Le rôle de chaque classe dans la décision est défini dans `docs/repartition/00-contrat-commun.md`.

## Étape 1 : récupérer une clé API Roboflow

1. Créer un compte gratuit sur [roboflow.com](https://roboflow.com).
2. Cliquer sur l'icône de réglages à côté du nom de l'espace de travail, puis **API Keys**.
3. Copier la **Private API Key**.

Cette clé est personnelle : ne jamais la mettre dans un fichier du dépôt ni la partager dans le groupe.

## Étape 2 : télécharger

Depuis la racine du projet, dans Git Bash :

```bash
pip install -r requirements.txt
export ROBOFLOW_API_KEY="votre_cle"
python model/donnees/telecharger_dataset.py
```

Sous PowerShell, la deuxième ligne devient : `$env:ROBOFLOW_API_KEY="votre_cle"`.

La variable n'existe que pour la session en cours : il faut la redéfinir après avoir fermé le terminal.

**Sans clé API (méthode manuelle)** : ouvrir le [lien de la version 1](https://universe.roboflow.com/thesis-dataset-dxaoy/ai-city-challenge/dataset/1), cliquer sur **Download Dataset**, choisir **Download dataset**, le format **YOLOv11**, puis **Download zip to computer**. Décompresser ensuite l'archive dans `data/ai-city-v1/`.

## Étape 3 : nettoyer et construire un pli

```bash
python model/donnees/nettoyer_dataset.py data/ai-city-v1 data/ai-city-clean
python model/donnees/construire_fold.py data/ai-city-clean model/donnees/decoupage.csv 0 data/fold0
```

Le nettoyage exclut la vidéo 001 (annotations erronées) et supprime les boîtes vides : il reste 4118 images de 97 vidéos.

Le découpage est figé dans `model/donnees/decoupage.csv`, produit une seule fois par `model/donnees/decouper_stratifie.py` (graine 42) : 15 vidéos de test, jamais utilisées avant l'évaluation finale, et 5 plis de 16 ou 17 vidéos, équilibrés en classes. Les images d'une même vidéo restent toujours dans le même groupe.

`construire_fold.py` crée `data/foldK/` avec des liens vers les images : `train/` (les 4 autres plis), `valid/` (le pli K), `test/`, et un `data.yaml` à chemin absolu.

## Étape 4 : vérifier

Pour le pli 0, le script doit afficher :

```
Pli 0 : 2723 images train, 773 valid, 622 test
```

Des chiffres différents signifient une mauvaise version du dataset ou un dossier `data/ai-city-v1/` incomplet.

## Utilisation sur Kaggle

Le notebook `model/notebooks/01_detecteur_kaggle.ipynb` enchaîne toutes ces étapes. La clé est fournie par un secret Kaggle (menu Add-ons, Secrets) nommé `ROBOFLOW_API_KEY`, jamais écrit dans le notebook.

## Règles

- Ne jamais ajouter `data/` à Git : le dossier est ignoré par `.gitignore`.
- Ne jamais écrire la clé API dans un fichier du dépôt.
- Ne pas modifier la graine du découpage : tous les résultats de l'équipe doivent rester comparables.

## Problèmes fréquents

| Message | Solution |
|---|---|
| `définis d'abord la variable ROBOFLOW_API_KEY` | Refaire `export ROBOFLOW_API_KEY="votre_cle"` dans le terminal en cours |
| `data/ai-city-v1 existe déjà` | Le dataset est déjà téléchargé ; le supprimer pour le retélécharger |
| `data/ai-city-clean` existe déjà | Le dataset est déjà nettoyé ; le supprimer pour refaire le nettoyage |
| `ModuleNotFoundError: No module named 'roboflow'` | Lancer `pip install -r requirements.txt` |
