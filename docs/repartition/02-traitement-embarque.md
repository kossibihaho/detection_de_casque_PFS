# 2. Traitement embarqué

**Responsable :** à compléter
**Dossiers :** `camera/`, `edge/` (sauf `database.py`), `simulation/`

## Objectif

Transformer un flux vidéo en événements de passage fiables : chaque motocycliste est compté une seule fois, avec une décision claire sur le port du casque.

## Entrées

- Un flux vidéo : fichier ou RTSP (sous-flux de la caméra Hikvision)
- Le modèle fourni par le membre 1

## Sorties

- Des événements conformes au contrat commun, transmis à la base (membre 3) et au module LED (membre 4)

## Tâches

- [ ] Source vidéo fichier
- [ ] Source vidéo RTSP, avec reconnexion automatique en cas de coupure
- [ ] Serveur RTSP de simulation (MediaMTX + FFmpeg) et sa documentation
- [ ] Intégration du modèle dans `detector.py`
- [ ] Association de chaque tête au bon motocycliste
- [ ] Suivi des motards d'une image à l'autre (`tracker.py`)
- [ ] Comptage sans doublon : un passage validé une seule fois (`counter.py`)
- [ ] Décision finale sur plusieurs images (vote ou moyenne), avec gestion des cas incertains
- [ ] Boucle principale `main.py` reliant source, détection, comptage et sorties
- [ ] Mesure du nombre d'images traitées par seconde

## Critères de validation (à valider en équipe)

- Sur une vidéo de test annotée à la main : nombre de passages comptés égal au nombre réel, à une marge près à définir
- Aucun double comptage d'un même motard
- Fonctionne indifféremment avec une source fichier ou RTSP, sans modifier le code

## Dépendances

- A besoin de : contrat commun, modèle (un modèle générique suffit au départ)
- Bloque : intégration finale

## Points ouverts

- Algorithme de suivi retenu
- Règle de décision : seuil de confiance, nombre minimal d'images
- Ligne ou zone de comptage dans l'image
