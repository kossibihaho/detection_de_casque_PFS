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

| Classe détectée sur la moto | Rôle dans la décision |
|---|---|
| `motorbike` | Crée et suit le passage |
| `DHelmet` | Vote pour `helmet` |
| `DNoHelmet` | Vote pour `no_helmet` |
| `undefined` | Ne vote pas ; une moto sans aucun vote est classée `uncertain` |

Les passagers ne sont pas jugés dans cette version : le dataset les range dans `undefined`.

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

## Historique des décisions

| Date | Décision | Validée par |
|---|---|---|
| 14/12/2026 | Classes du dataset AI City v1 conservées, dont `undefined` (61 % de ces boîtes chevauchent un conducteur, présentes dans 54 vidéos sur 98) ; passagers non jugés | À valider en équipe |

## Modèle livré et règle de décision (rôle IA)

Modèle : NCNN 544x960, à télécharger avec `gh release download modele-v1 -p "*.zip" -D models/` puis à décompresser dans models/.
Entrée : image 1280x720 complète, imgsz [544, 960]. Seuil de confiance : 0,55.
Règle de décision par passage, exprimée en durée (à convertir selon la cadence réelle du Pi) :
- suivi d'un conducteur par distance entre centres : au plus 2,5 hauteurs de boîte par seconde, rapport des hauteurs au plus 1,5, absence tolérée 0,8 s ;
- vote sur les images où le conducteur est classé (DHelmet ou DNoHelmet ; undefined ne vote pas) ;
- au moins 0,8 s de présence classée, sinon décision « incertain » ;
- au moins 70 % de votes DNoHelmet : « sans casque » ; au plus 30 % : « casque » ; entre les deux : « incertain ».
Performances attendues (passages d'au moins 2 s) : environ 38 % des motards sans casque reçoivent le message, environ 5 % des motards casqués le reçoivent à tort.
Suggestion pour le panneau : message ciblé uniquement pour « sans casque », messages généraux de sécurité le reste du temps.

Note d'intégration : l'évaluation a suivi les conducteurs, alors que edge/ suit la moto (ByteTrack) et lui rattache le conducteur par recouvrement. Les paramètres de vote (vote compté, majorité 0,7, undefined exclu, présence classée minimale) se transposent tels quels, mais les performances annoncées ne vaudront pour edge/ qu'après une évaluation de ce pipeline sur les vidéos de test.
Point de vigilance : à 2 à 4 images/s, un suivi par recouvrement (IoU) risque de couper les passages et de compter deux fois le même motard (constaté à 2,5 images/s sur les conducteurs). À tester avec frame_skip réglé sur la cadence réelle du Pi.
