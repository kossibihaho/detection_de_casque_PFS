# Architecture du système

Tout tourne hors ligne sur le Raspberry Pi. Aucune image n'est conservée : seuls les événements de passage et l'état système sont écrits.

```
Caméra IP (RTSP) ou fichier vidéo              camera/
        │
        ▼
Détecteur YOLO11n, NCNN 544x960                edge/detector.py
  motos et personnes
        │
        ▼
Suivi des motos (ByteTrack)                    edge/tracker.py
        │
        ▼
Classifieur de tête yolo11s-cls, 96 px         edge/head_classifier.py
  casque / sans casque / douteux, par personne
        │
        ▼
Comptage et décision par passage               edge/counter.py
  ligne de comptage, vote pondéré (§9), un événement par motard
        │
        ├──► data/events.jsonl ──► tableau de bord Web (dashboard/, base edge/database.py)
        ├──► panneau LED (led/)
        └──► data/status.json (images/s, température) ──► tableau de bord
```

| Interface | Format | Référence |
|---|---|---|
| Événement de passage | JSON, une ligne par passage | `docs/repartition/00-contrat-commun.md`, section 2 |
| État système | JSON réécrit toutes les 2 s | `docs/etat-systeme.md` |
| Modèles | Dossiers NCNN dans `models/`, Release `modele-v2` | `model/README.md` |
| Réglages | `config/config.yaml` (copie de `config/config.example.yaml`) | `docs/repartition/00-contrat-commun.md`, section 4 |
