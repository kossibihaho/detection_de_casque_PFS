# Contrat commun

Statut : **proposition, à valider par les 4 membres**

Ce document fixe ce que les parties s'échangent. Tant qu'il est respecté, chacun peut développer sa partie sans attendre les autres.

## 1. Classes du modèle

| Classe | Signification |
|---|---|
| `motorcycle` | Deux-roues motorisé |
| `helmet` | Tête avec casque |
| `no_helmet` | Tête sans casque |

À discuter : faut-il une classe pour le passager ?

## 2. Format d'un événement de passage

Un événement est produit **une seule fois par motocycliste**, quand son passage est validé.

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
| `status` | texte | `helmet`, `no_helmet` ou `uncertain` |
| `confidence` | réel entre 0 et 1 | Confiance de la décision finale |
| `frames_observed` | entier | Nombre d'images sur lesquelles le motard a été vu |

## 3. Interfaces

**SourceVideo** (fichier ou caméra)
- `open()` : ouvre la source
- `read()` : renvoie la prochaine image, ou rien en fin de flux
- `close()` : libère la source

**Afficheur** (simulateur ou vrai panneau)
- `show(message)` : affiche un message
- `clear()` : efface l'écran

## 4. Configuration

Un seul fichier `config/config.yaml`, basé sur `config/config.example.yaml`. Chaque partie lit ses paramètres dans sa propre section.

## Historique des décisions

| Date | Décision | Validée par |
|---|---|---|
| | | |
