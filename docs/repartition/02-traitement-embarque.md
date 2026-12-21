# 2. Traitement embarqué

**Responsable :** Furaha Jospine IRERA
**Dossiers :** `camera/`, `edge/` (sauf `database.py`), `simulation/`

## Objectif

Transformer un flux vidéo en événements de passage fiables : chaque motocycliste est compté une seule fois, avec une décision claire sur le port du casque.

## Entrées

- Un flux vidéo : fichier ou RTSP (sous-flux de la caméra Hikvision)
- Les modèles fournis par le membre 1 (release `modele-v2` : détecteur NCNN 544x960 et classifieur de tête NCNN 96 px)

## Sorties

- Des événements conformes au contrat commun, écrits dans `data/events.jsonl` (un objet JSON par ligne), lus par le tableau de bord (membre 3) et le panneau LED (membre 4)
- L'état système `data/status.json` (images/s, température, heure de la dernière image), mis à jour toutes les 2 s, au format de `docs/etat-systeme.md`

## Lancement

```bash
cp config/config.example.yaml config/config.yaml   # puis compléter
python -m edge.main --show                           # --show : affichage de la vidéo annotée
python -m edge.main --video simulation/dense.mp4     # autre vidéo sans modifier la configuration
```

Modèles de l'équipe : `gh release download modele-v2 -D models/` puis `python -m zipfile -e models/modele-v2.zip models/` ; installer `ncnn`. La section `head_classifier` de la configuration active la deuxième étape (`enabled: false` pour revenir au détecteur seul).

## Tâches

- [x] Source vidéo fichier (`camera/file_source.py`)
- [x] Source vidéo RTSP, avec reconnexion automatique en cas de coupure (`camera/rtsp_source.py`)
- [x] Serveur RTSP de simulation (MediaMTX + FFmpeg) et sa documentation (`simulation/README.md`)
- [x] Intégration du modèle de l'équipe (NCNN 544x960, classes choisies par leur nom)
- [x] Deuxième étape : classifieur de tête (`edge/head_classifier.py`), appelé après le suivi
- [x] Association de chaque conducteur à sa moto (recouvrement des boîtes)
- [x] Suivi des motards d'une image à l'autre (`tracker.py`, ByteTrack, réglages dans la configuration)
- [x] Comptage sans doublon : un passage validé une seule fois (`counter.py`)
- [x] Décision finale sur plusieurs images, alignée sur la règle du contrat commun
- [x] Boucle principale `main.py` reliant source, détection, comptage et sorties
- [x] État système pour le tableau de bord (`edge/status.py`)
- [x] Mesure du nombre d'images traitées par seconde
- [ ] Évaluation par passage sur des vidéos annotées (avec le membre 1, `model/evaluation/evaluer_passages.py`)
- [ ] Choix du réglage du suivi pour le Pi (`bytetrack.yaml` ou `config/bytetrack_pi.yaml`)
- [ ] Réglage de la ligne et des seuils sur une vidéo du campus filmée avec la caméra
- [ ] Mesure de la vitesse sur le Raspberry Pi

## Choix réalisés

| Point | Décision |
|---|---|
| Algorithme de suivi | ByteTrack (intégré à Ultralytics). Fichier de réglages (`edge.tracker_config`) et seuil des détections du suivi (`edge.track_conf`) choisis dans la configuration |
| Comptage | Segment de comptage (`edge.line`, en fraction de l'image) : une moto est comptée quand le milieu du bas de sa boîte le traverse. Le segment limite le comptage au premier plan |
| Association conducteur / moto | Un conducteur vote pour la moto qu'il recouvre le plus, si au moins 30 % de sa boîte est dans celle de la moto (`edge.min_overlap`). Une moto vote au plus une fois par image (conducteur le plus sûr) |
| Règle de décision | Règle du contrat commun (§9 du cahier des charges) : un vote par image, celui de la personne la plus sûre pour le détecteur (confiance au moins égale à `model.conf`, 0,55). Le vote pèse confiance du classifieur de tête x surface de la boîte (`edge.vote_weighting: conf_area`). Au moins 1,6 s de présence classée (`edge.min_classified_seconds`), sinon `uncertain`. Au moins 60 % des votes d'un côté (`edge.decision_threshold`) pour trancher, sinon `uncertain`. Une tête douteuse (`head_classifier.min_prob`) ne vote pas |
| Mesure du temps | Temps de la vidéo pour un fichier (résultats indépendants de la vitesse du PC), horloge réelle pour la caméra |
| RTSP | Lecture en TCP dans un thread qui garde l'image la plus récente (pas de retard accumulé quand le traitement est plus lent que la caméra), reconnexion toutes les `camera.reconnect_delay` secondes |

## Résultats

### Modèle générique (`yolo11n.pt`), PC

| Test | Résultat |
|---|---|
| `sample.mp4` en fichier, avec affichage | 7 passages, 19,6 images/s |
| `sample.mp4` en RTSP (1280x720, 25 images/s), sans affichage | Lecture sans perte, 15,6 images/s |
| Coupure du flux RTSP | Le programme réessaie sans s'arrêter et reprend seul au retour du flux |

### Modèle de l'équipe (NCNN 544x960), PC

Le modèle ne détecte presque rien sur `sample.mp4`, filmée au sol et de profil (5 motos sur 159 images, même à un seuil de 0,25) : il a appris sur des caméras de circulation en hauteur. **La caméra devra être installée en hauteur, avec une vue plongeante.**

Sur `dense.mp4` (trafic dense vu en hauteur, presque tous les motards casqués, ligne horizontale à 75 % de la hauteur) :

| Version | Passages | `helmet` | `no_helmet` | `uncertain` | Vitesse |
|---|---|---|---|---|---|
| Ancien vote (pondéré, 3 votes, 60 %) | 15 | 4 | 8 | 3 | 9,8 images/s |
| Règle du contrat | 15 | 2 | 0 | 13 | 11,6 images/s |

La règle du contrat supprime les 8 décisions `no_helmet` très probablement erronées, au prix de davantage de passages `uncertain` (passages trop courts ou votes partagés).

Cadence du Pi simulée avec `frame_skip: 15` (environ 4 images/s) :

| Réglage du suivi | Passages à 60 images/s | Passages à ~4 images/s |
|---|---|---|
| `bytetrack.yaml`, `track_conf: 0.55` (par défaut) | 15 | 9 |
| `config/bytetrack_pi.yaml`, `track_conf: 0.1` | 18 | 12 |

À basse cadence, le suivi perd des motos (environ un tiers des passages). Le second réglage compte davantage de passages aux deux cadences, mais sans vérité terrain on ne sait pas s'il s'agit de vraies motos ou de doubles comptages. Il reste une option, à départager par une évaluation sur des vidéos annotées.

## Limites

- Point de vue : le modèle ne fonctionne qu'avec une caméra en hauteur.
- Cadence basse : moins de votes par passage, et un suivi qui perd des motos.
- Confusion casque noir / cheveux noirs signalée par le membre 1.
- Un vélo peut être pris pour une moto.

## Critères de validation (à valider en équipe)

- Sur une vidéo de test annotée : nombre de passages comptés égal au nombre réel, à une marge près à définir
- Aucun double comptage d'un même motard
- Fonctionne indifféremment avec une source fichier ou RTSP, sans modifier le code (validé)

## Dépendances

- A besoin de : vidéos annotées (membre 1), vidéo du campus, accès au Raspberry Pi
- Bloque : intégration finale
