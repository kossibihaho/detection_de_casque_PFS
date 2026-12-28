# 2. Traitement embarqué

**Responsable :** Furaha Jospine IRERA
**Dossiers :** `camera/`, `edge/` (sauf `database.py`), `simulation/`

## Objectif

Transformer un flux vidéo en événements de passage fiables : chaque motocycliste est compté une seule fois, avec une décision claire sur le port du casque.

## Entrées

- Un flux vidéo : fichier ou RTSP (sous-flux de la caméra Hikvision)
- Les modèles fournis par le membre 1 (release `modele-v2` : détecteurs NCNN 544x960 et 384x640, classifieur de tête NCNN 96 px)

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

Évaluation sur les 15 vidéos de test annotées (dataset préparé avec `docs/dataset.md`, pli 0) :

```bash
python -m simulation.evaluer_sur_test --config config/config.yaml --tracker bytetrack
python -m simulation.diagnostic_manques --config config/config.yaml
```

## Tâches

- [x] Source vidéo fichier (`camera/file_source.py`)
- [x] Source vidéo RTSP, avec reconnexion automatique en cas de coupure (`camera/rtsp_source.py`)
- [x] Serveur RTSP de simulation (MediaMTX + FFmpeg) et sa documentation (`simulation/README.md`)
- [x] Intégration du modèle de l'équipe (NCNN, classes choisies par leur nom)
- [x] Deuxième étape : classifieur de tête (`edge/head_classifier.py`), appelé après le suivi
- [x] Association de chaque conducteur à sa moto (recouvrement des boîtes)
- [x] Suivi des motards d'une image à l'autre (`tracker.py`, ByteTrack, réglages dans la configuration)
- [x] Suivi par distance entre centres, en option (`edge.tracker: distance`)
- [x] Comptage sans doublon : un passage validé une seule fois (`counter.py`)
- [x] Décision finale sur plusieurs images, alignée sur la règle du contrat commun
- [x] Boucle principale `main.py` reliant source, détection, comptage et sorties
- [x] État système pour le tableau de bord (`edge/status.py`)
- [x] Mesure du nombre d'images traitées par seconde
- [x] Évaluation par passage sur les 15 vidéos de test annotées (`simulation/evaluer_sur_test.py`)
- [x] Diagnostic des passages manqués, maillon par maillon (`simulation/diagnostic_manques.py`)
- [x] Choix du suivi (ByteTrack) et du détecteur pour le Pi (384x640, vitesse à confirmer sur le Pi)
- [ ] Réglage de la ligne et des seuils sur une vidéo du campus filmée avec la caméra
- [ ] Mesure de la vitesse sur le Raspberry Pi
- [ ] Tests automatiques de la partie (avec le membre 4)

## Choix réalisés

| Point | Décision |
|---|---|
| Algorithme de suivi | ByteTrack (intégré à Ultralytics), retenu après évaluation sur les vidéos annotées : 4,5 % de doublons contre 17 % pour le suivi par distance. Le suivi par distance reste disponible (`edge.tracker: distance`) |
| Détecteur pour le Pi | 384x640 : même précision par passage que le 544x960 sur les vidéos de test, et 1,8 fois plus rapide |
| Comptage | Segment de comptage (`edge.line`, en fraction de l'image) : une moto est comptée quand le milieu du bas de sa boîte le traverse. Le segment limite le comptage au premier plan |
| Association conducteur / moto | Un conducteur vote pour la moto qu'il recouvre le plus, si au moins 30 % de sa boîte est dans celle de la moto (`edge.min_overlap`). Une moto vote au plus une fois par image (conducteur le plus sûr) |
| Règle de décision | Règle du contrat commun (§9 du cahier des charges) : un vote par image, celui de la personne la plus sûre pour le détecteur (confiance au moins égale à `model.conf`, 0,55). Le vote pèse confiance du classifieur de tête x surface de la boîte (`edge.vote_weighting: conf_area`). Au moins 1,6 s de présence classée (`edge.min_classified_seconds`), sinon `uncertain`. Au moins 60 % des votes d'un côté (`edge.decision_threshold`) pour trancher, sinon `uncertain`. Une tête douteuse (`head_classifier.min_prob`) ne vote pas |
| Mesure du temps | Temps de la vidéo pour un fichier (résultats indépendants de la vitesse du PC), horloge réelle pour la caméra |
| RTSP | Lecture en TCP dans un thread qui garde l'image la plus récente (pas de retard accumulé quand le traitement est plus lent que la caméra), reconnexion toutes les `camera.reconnect_delay` secondes |

## Résultats

### Évaluation sur les 15 vidéos de test annotées (PC)

Images du pli 0 de test (622 images, une toutes les 0,4 s, soit presque la cadence du Pi), jamais vues à l'entraînement. Un vrai passage est un conducteur annoté, relié d'une image à l'autre avec le suivi du membre 1 (`model/evaluation/evaluer_passages.py`) : 88 passages (68 casqués, 20 sans casque). Les vidéos n'ont pas de trait de comptage : on mesure les causes des erreurs de comptage (passages manqués, une même moto suivie sous plusieurs numéros).

| Configuration | Manqués | Doublons (EF6 ≤ 5 %) | Sans casque avertis | Casqués accusés à tort | Vitesse |
|---|---|---|---|---|---|
| 384x640, suivi par distance | 44 (50 %) | 15 (17 %) | 8/20 | 0/68 | 21,9 images/s |
| **384x640, ByteTrack** | 47 (53 %) | **4 (4,5 %)** | 8/20 | **0/68** | **22,2 images/s** |
| 384x640, ByteTrack `bytetrack_pi` + `track_conf 0.1` | 47 (53 %) | 3 (3,4 %) | 9/20 | 0/68 | 20,5 images/s |
| 544x960, ByteTrack | 48 (55 %) | 3 (3,4 %) | 5/20 | 0/68 | 12,0 images/s |

Quand un motard sans casque est retrouvé, il est averti dans 8 cas sur 10. Aucun casqué n'est accusé à tort.

Origine des 47 passages manqués (ByteTrack, 384x640), mesurée par `diagnostic_manques.py` :

| Cause | Passages |
|---|---|
| Conducteur non détecté (16) ou confiance du détecteur inférieure à 0,55 (11) | 27 |
| Aucune moto détectée sous le conducteur (7) ou recouvrement trop faible (1) | 8 |
| Moto suivie, mais rattachée à un autre vrai passage (vérité coupée en deux) | 7 |
| Perdu par le suivi (passage trop bref pour que la piste soit confirmée) | environ 5 |
| Classifieur de tête, ou vote pris par une autre personne | 0 |

Le détecteur est la première cause de perte. La partie traitement embarqué en perd environ 13 sur 88 (rattachement et suivi).

### Modèle générique (`yolo11n.pt`), PC

| Test | Résultat |
|---|---|
| `sample.mp4` en fichier, avec affichage | 7 passages, 19,6 images/s |
| `sample.mp4` en RTSP (1280x720, 25 images/s), sans affichage | Lecture sans perte, 15,6 images/s |
| Coupure du flux RTSP | Le programme réessaie sans s'arrêter et reprend seul au retour du flux |

### Modèle de l'équipe sur `dense.mp4`, PC

Le modèle ne détecte presque rien sur `sample.mp4`, filmée au sol et de profil (5 motos sur 159 images, même à un seuil de 0,25) : il a appris sur des caméras de circulation en hauteur. **La caméra devra être installée en hauteur, avec une vue plongeante.**

Sur `dense.mp4` (trafic dense vu en hauteur, presque tous les motards casqués, ligne horizontale à 75 % de la hauteur, sans vérité terrain) :

| Version | Passages | `helmet` | `no_helmet` | `uncertain` | Vitesse |
|---|---|---|---|---|---|
| v1, ancien vote (pondéré, 3 votes, 60 %) | 15 | 4 | 8 | 3 | 9,8 images/s |
| v1, règle du contrat | 15 | 2 | 0 | 13 | 11,6 images/s |
| v2 (classifieur de tête), 544x960 | 15 | 4 | 0 | 11 | 8,8 images/s |
| v2, 384x640 | 15 | 5 | 0 | 10 | 14,3 images/s |

## Limites

- Point de vue : le modèle ne fonctionne qu'avec une caméra en hauteur.
- Environ la moitié des conducteurs annotés ne sont pas retrouvés, surtout à cause du détecteur (conducteurs petits ou peu visibles).
- Un passage doit être vu au moins 1,6 s pour être décidé : les passages brefs restent `uncertain`.
- Les chiffres de l'évaluation portent sur 88 passages seulement : un écart d'un ou deux passages entre deux réglages n'est pas significatif.
- Confusion casque noir / cheveux noirs signalée par le membre 1.
- Un vélo peut être pris pour une moto.

## Critères de validation (à valider en équipe)

- Doublons sur les vidéos de test annotées : au plus 5 % (EF6) (validé : 4,5 %)
- Aucun casqué accusé à tort sur les vidéos de test (validé : 0 sur 68)
- Fonctionne indifféremment avec une source fichier ou RTSP, sans modifier le code (validé)
- Vitesse sur le Raspberry Pi : au moins 3 images/s (ENF1), à mesurer

## Dépendances

- A besoin de : vidéo du campus filmée avec la caméra en hauteur, accès au Raspberry Pi
- Bloque : intégration finale
