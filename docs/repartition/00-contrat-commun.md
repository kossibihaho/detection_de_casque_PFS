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
| 14/12/2026 | Classes du dataset AI City v1 conservées, dont `undefined` (61 % de ces boîtes chevauchent un conducteur, présentes dans 54 vidéos sur 100) ; passagers non jugés | À valider en équipe |
