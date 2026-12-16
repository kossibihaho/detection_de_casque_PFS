# Format d'un événement de passage (voir docs/repartition/00-contrat-commun.md, section 2)
from datetime import datetime

STATUSES = ("helmet", "no_helmet", "uncertain")


def make_event(passage, camera_id, when=None):
    """Construit un événement conforme au contrat commun à partir d'un passage validé."""
    if passage["status"] not in STATUSES:
        raise ValueError(f"Statut inconnu : {passage['status']}")
    when = when or datetime.now()
    timestamp = when.strftime("%Y-%m-%dT%H:%M:%S")
    return {
        "event_id": f"{timestamp}_{passage['track_id']}",
        "timestamp": timestamp,
        "camera_id": camera_id,
        "track_id": passage["track_id"],
        "status": passage["status"],
        "confidence": passage["confidence"],
        "frames_observed": passage["frames_observed"],
    }
