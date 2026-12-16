# 2. Traitement embarqué

**Responsable :** Furaha Jospine IRERA
**Dossiers :** `camera/`, `edge/` (sauf `database.py`), `simulation/`

## Objectif

Transformer un flux vidéo en événements de passage fiables : chaque motocycliste est compté une seule fois, avec une décision claire sur le port du casque.

## Entrées

- Un flux vidéo : fichier ou RTSP (sous-flux de la caméra Hikvision)
- Le modèle fourni par le membre 1

## Sorties

- Des événements conformes au contrat commun, transmis à la base (membre 3) et au module LED (membre 4)
- En attendant l'intégration, les événements sont écrits dans `data/events.jsonl` (un objet JSON par ligne)

## Lancement

```bash
cp config/config.example.yaml config/config.yaml   # puis compléter
python -m edge.main --show                           # --show : affichage de la vidéo annotée
python -m edge.main --video simulation/dense.mp4     # autre vidéo sans modifier la configuration
```

Avec le modèle générique `yolo11n.pt` : `model.path: yolo11n.pt`, `model.classes: [motorcycle]`, `edge.moto_class: motorcycle` (tous les passages sont alors `uncertain`, ce modèle ne connaît pas le casque).

## Tâches

- [x] Source vidéo fichier (`camera/file_source.py`)
- [x] Source vidéo RTSP, avec reconnexion automatique en cas de coupure (`camera/rtsp_source.py`)
- [x] Serveur RTSP de simulation (MediaMTX + FFmpeg) et sa documentation (`simulation/README.md`)
- [x] Intégration du modèle dans `detector.py` (testé avec le modèle générique, classes choisies par leur nom)
- [x] Association de chaque conducteur à sa moto (recouvrement des boîtes)
- [x] Suivi des motards d'une image à l'autre (`tracker.py`, ByteTrack)
- [x] Comptage sans doublon : un passage validé une seule fois (`counter.py`)
- [x] Décision finale sur plusieurs images (vote pondéré par la confiance), avec gestion des cas incertains
- [x] Boucle principale `main.py` reliant source, détection, comptage et sorties
- [x] Mesure du nombre d'images traitées par seconde (affichée en fin d'exécution)
- [ ] Tests avec le modèle de l'équipe (`best.pt` puis NCNN, 960 px)
- [ ] Réglage de la ligne et des seuils sur une vidéo du campus filmée avec la caméra
- [ ] Mesure de la vitesse sur le Raspberry Pi

## Choix réalisés

| Point | Décision |
|---|---|
| Algorithme de suivi | ByteTrack (intégré à Ultralytics) : rapide, et réutilise les détections de faible confiance |
| Comptage | Segment de comptage (`edge.line`, en fraction de l'image) : une moto est comptée quand le milieu du bas de sa boîte le traverse. Le segment limite le comptage au premier plan |
| Association conducteur / moto | Un conducteur vote pour la moto qu'il recouvre le plus, si au moins 30 % de sa boîte est dans celle de la moto (`edge.min_overlap`) |
| Règle de décision | Votes pondérés par la confiance, du premier passage jusqu'au franchissement. Moins de 3 votes (`edge.min_votes`) ou aucun camp à 60 % (`edge.decision_threshold`) : `uncertain`. `undefined` ne vote pas |
| RTSP | Lecture en TCP dans un thread qui garde l'image la plus récente (pas de retard accumulé quand le traitement est plus lent que la caméra), reconnexion toutes les `camera.reconnect_delay` secondes |

## Premiers résultats (modèle générique, PC)

| Test | Résultat |
|---|---|
| `sample.mp4` en fichier, avec affichage | 7 passages, 19,6 images/s |
| `sample.mp4` en RTSP (1280x720, 25 images/s), avec affichage | Lecture sans perte, 11,2 images/s (diffusion FFmpeg sur le même PC) |
| `sample.mp4` en RTSP, sans affichage | 15,6 images/s |
| Coupure du flux RTSP | Le programme réessaie sans s'arrêter et reprend seul au retour du flux |

Limites observées avec le modèle générique : des motos collées (départ au feu) forment une seule boîte et ne sont comptées qu'une fois ; des changements d'identifiant peuvent provoquer un comptage en double. À revérifier avec le modèle de l'équipe.

## Critères de validation (à valider en équipe)

- Sur une vidéo de test annotée à la main : nombre de passages comptés égal au nombre réel, à une marge près à définir
- Aucun double comptage d'un même motard
- Fonctionne indifféremment avec une source fichier ou RTSP, sans modifier le code (validé)

## Dépendances

- A besoin de : contrat commun, modèle de l'équipe, vidéos du campus
- Bloque : intégration finale
