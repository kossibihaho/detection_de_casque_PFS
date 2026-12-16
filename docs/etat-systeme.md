# État système (fichier `status.json`)

Interface entre la partie 2 (traitement embarqué), qui **écrit** le fichier, et la
partie 3 (tableau de bord), qui le **lit**. Proposition à valider par les deux membres.

## Pourquoi

L'événement de passage du contrat commun ne contient ni la vitesse de traitement ni
la température. Le cahier des charges demande pourtant de les afficher. Plutôt que de
changer le contrat, le traitement embarqué écrit un petit fichier à part.

## Emplacement

`data/status.json` par défaut. Le chemin se règle dans `config/config.yaml`
(`dashboard.status_file`). Le dossier `data/` n'est pas versionné.

## Format

Un objet JSON avec trois clés :

```json
{ "fps": 4.2, "temperature_c": 61.5, "last_frame_at": "2026-12-14T10:32:04" }
```

| Clé | Type | Sens |
|---|---|---|
| `fps` | nombre | images traitées par seconde (moyenne récente) |
| `temperature_c` | nombre | température du processeur, en °C (Raspberry Pi : `vcgencmd measure_temp`) |
| `last_frame_at` | texte | heure de la dernière image reçue de la caméra, même format que `timestamp` des événements (`AAAA-MM-JJThh:mm:ss`, heure locale) |

Toutes les clés sont facultatives : une clé absente ou d'un mauvais type est ignorée.

## Règles pour celui qui écrit

1. **Mettre à jour toutes les 2 à 5 secondes.**
2. **Écrire de façon atomique** : écrire dans un fichier temporaire du même dossier, puis
   le renommer avec `os.replace()`. Sinon le tableau de bord peut lire un fichier à moitié
   écrit. Un exemple complet est dans `write_status()` de `dashboard/fake_status.py`.
3. Utiliser la **même horloge** que pour les `timestamp` des événements.

## Ce que fait le tableau de bord

- Fichier absent ou illisible : il affiche seulement le dernier passage.
- Fichier présent : il affiche les images par seconde, la température et l'âge de la
  dernière image.
- Si la dernière image date de plus de 60 secondes, il affiche en rouge
  « Aucune image reçue depuis … » (caméra ou traitement probablement arrêtés).

## Pour développer sans le traitement embarqué

```
python -m dashboard.fake_status             # écrit un état une fois
python -m dashboard.fake_status --boucle    # le met à jour en continu
python -m dashboard.fake_status --retard 300   # simule une caméra silencieuse
```

Quand la partie 2 écrit le vrai fichier, il suffit de ne plus lancer ce script.
