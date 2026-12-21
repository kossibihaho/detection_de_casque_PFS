# Contrat commun

Statut : **proposition, à valider par les 4 membres**

Ce document fixe ce que les parties s'échangent. Tant qu'il est respecté, chacun peut développer sa partie sans attendre les autres.

## 1. Classes du modèle

Le modèle utilise les classes du dataset AI City Challenge Track 5 (Roboflow, version 1), sans les renommer. Cela permet de comparer nos résultats avec les publications du challenge.

| ID | Classe | Ce que la boîte entoure |
|---|---|---|
| 0 | `DHelmet` | Le conducteur entier, portant un casque |
| 1 | `DNoHelmet` | Le conducteur entier, sans casque |
| 2 | `motorbike` | Le deux-roues motorisé |
| 3 | `undefined` | Un passager, ou un conducteur impossible à classer (trop loin, de dos, masqué) |

Les boîtes `DHelmet` et `DNoHelmet` couvrent le conducteur de la tête à la selle, pas seulement la tête.

**Traduction vers les statuts de l'événement** (faite dans le code de décision, pas dans le modèle) :

Depuis la version 2 du modèle, le détecteur ne sert plus qu'à **trouver** les personnes : la décision casque / sans casque est prise par le classifieur de tête (section 5).

| Classe détectée sur la moto | Rôle dans la décision |
|---|---|
| `motorbike` | Crée et suit le passage |
| `DHelmet`, `DNoHelmet`, `undefined` | Personne : sa tête est envoyée au classifieur, qui la reclasse en `DHelmet` (vote `helmet`), `DNoHelmet` (vote `no_helmet`) ou `undefined` (tête douteuse, ne vote pas) |

Une moto sans aucun vote est classée `uncertain`. Les passagers ne sont pas jugés : sur chaque image, seule la personne la plus sûre pour le détecteur vote pour la moto.

## 2. Format d'un événement de passage

Un événement est produit **une seule fois par deux-roues**, quand son passage est validé.

```json
{
  "event_id": "2026-12-14T10:32:05_17",
  "timestamp": "2026-12-14T10:32:05",
  "camera_id": "cam01",
  "track_id": 17,
  "status": "helmet",
  "confidence": 0.87,
  "frames_observed": 24
}
```

| Champ | Type | Description |
|---|---|---|
| `event_id` | texte | Identifiant unique |
| `timestamp` | texte ISO 8601 | Heure du passage (heure locale) |
| `camera_id` | texte | Caméra source, prévu pour plusieurs caméras |
| `track_id` | entier | Identifiant de suivi attribué par le tracker |
| `status` | texte | `helmet`, `no_helmet` ou `uncertain`, déduit des classes (section 1) |
| `confidence` | réel entre 0 et 1 | Confiance de la décision finale |
| `frames_observed` | entier | Nombre d'images sur lesquelles le motard a été vu |

## 3. Interfaces

**SourceVideo** (fichier ou caméra)
- `open()` : ouvre la source
- `read()` : renvoie la prochaine image, ou rien en fin de flux
- `close()` : libère la source

**Afficheur** (simulateur ou vrai panneau)
- `show(message, duree)` : affiche un message pendant au moins `duree` secondes
- `clear()` : efface l'écran

## 4. Configuration

Un seul fichier `config/config.yaml`, basé sur `config/config.example.yaml`. Chaque partie lit ses paramètres dans sa propre section.

## 5. Modèle livré et règle de décision (rôle IA)

Modèles : Release GitHub `modele-v2`, à décompresser dans `models/` (`gh release download modele-v2 -D models/`, puis `python -m zipfile -e models/modele-v2.zip models/`).

| Étape | Modèle | Entrée | Réglage |
|---|---|---|---|
| 1. Détection | YOLO11n, NCNN (`helmet_yolo11n_544x960_ncnn_model`) | image 1280x720 complète, imgsz [544, 960] | confiance ≥ 0,55 |
| 2. Tête | yolo11s-cls, NCNN (`helmet_tete_s96_ncnn_model`) | carré de côté 40 % de la hauteur de la boîte personne, en haut de la boîte, découpé dans l'image en pleine résolution, 96 px | probabilité ≥ 0,5, sinon la tête ne vote pas |

Règle de décision par passage (§9 du cahier des charges), réglée en validation croisée sur les 5 plis :
- un vote par image : celui de la personne la plus sûre rattachée à la moto ;
- chaque vote pèse confiance du classifieur x surface de la boîte (`edge.vote_weighting: conf_area`) ;
- au moins 1,6 s de présence classée (5 images à 0,4 s), sinon « incertain » ;
- au moins 60 % des votes pondérés d'un côté pour trancher (`edge.decision_threshold: 0.6`), sinon « incertain ».

Performances mesurées sur les 15 vidéos de test : 64 % des motards sans casque reçoivent le message, 2,1 % des motards casqués le reçoivent à tort, 69 % des alertes sont justes, 98 % d'exactitude hors incertains (EF5), 15 % de passages incertains. Détail : `docs/resultats.md`.
Suggestion pour le panneau : message ciblé uniquement pour « sans casque », messages généraux de sécurité le reste du temps.

Points de vigilance :
- Doublons : 15 % sur le dataset (EF6 demande au plus 5 %). Les images y sont espacées de 0,4 s et les pistes se coupent ; à remesurer à la cadence réelle du Pi, avec `frame_skip` et le réglage du suivi (`config/bytetrack_pi.yaml`).
- Vitesse : la deuxième étape ajoute environ 50 % de temps par image (CPU Kaggle). À mesurer sur le Pi avec `model/deploiement/mesurer_vitesse_pi.py` ; si ENF1 (3 images/s) n'est pas atteint, passer au détecteur 384x640 (voir `config/config.example.yaml`).

## Historique des décisions

| Date | Décision | Validée par |
|---|---|---|
| 14/12/2026 | Classes du dataset AI City v1 conservées, dont `undefined` (61 % de ces boîtes chevauchent un conducteur, présentes dans 54 vidéos sur 98) ; passagers non jugés | À valider en équipe |
| 21/12/2026 | Modèle v2 en deux étapes (détecteur + classifieur de tête) et règle de décision du §9 (vote pondéré, seuil 0,6, 1,6 s minimum) ; PR #6 | À valider en équipe |
