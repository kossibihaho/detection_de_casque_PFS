# Dataset : téléchargement et préparation

Le modèle est entraîné sur une copie Roboflow du dataset du **AI City Challenge, Track 5** (détection du non-port du casque). Les images ne sont pas stockées dans ce dépôt : chaque membre les télécharge, puis les découpe avec nos scripts. Grâce à une graine fixe, tout le monde obtient exactement les mêmes ensembles.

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
python model/telecharger_dataset.py
```

Sous PowerShell, la deuxième ligne devient : `$env:ROBOFLOW_API_KEY="votre_cle"`.

La variable n'existe que pour la session en cours : il faut la redéfinir après avoir fermé le terminal.

**Sans clé API (méthode manuelle)** : ouvrir le [lien de la version 1](https://universe.roboflow.com/thesis-dataset-dxaoy/ai-city-challenge/dataset/1), cliquer sur **Download Dataset**, choisir **Download dataset**, le format **YOLOv11**, puis **Download zip to computer**. Décompresser ensuite l'archive dans `data/ai-city-v1/`.

## Étape 3 : découper par vidéo

```bash
python model/split_par_video.py data/ai-city-v1 data/ai-city-v1-split
```

Le découpage de Roboflow mélange des images d'une même vidéo entre l'entraînement et le test, ce qui gonfle les résultats. Ce script répartit des vidéos entières (70 / 15 / 15 %), avec la graine 42.

Il crée `data/ai-city-v1-split/` avec :
- `train/`, `valid/`, `test/` : images et annotations ;
- `data.yaml` : configuration à donner à Ultralytics, avec un chemin absolu ;
- `videos_par_ensemble.txt` : la liste des vidéos de chaque ensemble.

## Étape 4 : vérifier

Le script doit afficher exactement :
98 vidéos trouvées

train : 69 vidéos, 2781 images | DHelmet 4502, DNoHelmet 1894, motorbike 6645, undefined 1166
valid : 15 vidéos, 734 images | DHelmet 1226, DNoHelmet 488, motorbike 1812, undefined 368
test : 14 vidéos, 653 images | DHelmet 1400, DNoHelmet 507, motorbike 2238, undefined 653

Puis :

```bash
cat data/ai-city-v1-split/data.yaml
```

doit afficher `nc: 4` et `names: ['DHelmet', 'DNoHelmet', 'motorbike', 'undefined']`.

Des chiffres différents signifient une mauvaise version du dataset ou un dossier `data/ai-city-v1/` incomplet.

## Utilisation sur Google Colab

Dans un notebook, définir la clé de façon sécurisée, avec l'icône de clé (Secrets) dans la barre latérale de Colab : ajouter un secret nommé `ROBOFLOW_API_KEY`, puis :

```python
import os
from google.colab import userdata
os.environ["ROBOFLOW_API_KEY"] = userdata.get("ROBOFLOW_API_KEY")
```

Ensuite, lancer les mêmes scripts que ci-dessus. Le chemin du `data.yaml` sera celui de Colab, car il est recalculé à chaque découpage.

## Règles

- Ne jamais ajouter `data/` à Git : le dossier est ignoré par `.gitignore`.
- Ne jamais écrire la clé API dans un fichier du dépôt.
- Ne pas modifier la graine du découpage : tous les résultats de l'équipe doivent rester comparables.

## Problèmes fréquents

| Message | Solution |
|---|---|
| `définis d'abord la variable ROBOFLOW_API_KEY` | Refaire `export ROBOFLOW_API_KEY="votre_cle"` dans le terminal en cours |
| `data/ai-city-v1 existe déjà` | Le dataset est déjà téléchargé ; le supprimer pour le retélécharger |
| `data/ai-city-v1-split existe déjà` | Supprimer ce dossier avant de relancer le découpage |
| `ModuleNotFoundError: No module named 'roboflow'` | Lancer `pip install -r requirements.txt` |
