"""Format d'un événement de passage (contrat commun, section 2).

Un événement est produit une seule fois par deux-roues, quand son passage
est validé. Ce module ne dépend que de la bibliothèque standard.
"""

from dataclasses import asdict, dataclass
from datetime import datetime

# Statuts possibles d'un passage (contrat commun, section 1)
STATUS_HELMET = "helmet"
STATUS_NO_HELMET = "no_helmet"
STATUS_UNCERTAIN = "uncertain"
STATUSES = (STATUS_HELMET, STATUS_NO_HELMET, STATUS_UNCERTAIN)

# Format de l'horodatage : ISO 8601, heure locale, sans fuseau
TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%S"


@dataclass(frozen=True)
class Event:
    """Un passage de deux-roues, tel que défini dans le contrat commun."""

    event_id: str
    timestamp: str
    camera_id: str
    track_id: int
    status: str
    confidence: float
    frames_observed: int

    def __post_init__(self):
        validate(self)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Event":
        """Construit un événement depuis un dictionnaire (ex. JSON décodé).

        Lève ValueError si un champ manque ou si une valeur est invalide.
        """
        champs = (
            "event_id", "timestamp", "camera_id", "track_id",
            "status", "confidence", "frames_observed",
        )
        manquants = [c for c in champs if c not in data]
        if manquants:
            raise ValueError(f"champs manquants : {', '.join(manquants)}")
        return cls(**{c: data[c] for c in champs})


def make_event_id(timestamp: str, track_id: int) -> str:
    """Identifiant d'événement au format du contrat : '<timestamp>_<track_id>'."""
    return f"{timestamp}_{track_id}"


def _is_int(value) -> bool:
    # bool est un sous-type de int en Python : on l'exclut explicitement
    return isinstance(value, int) and not isinstance(value, bool)


def validate(event: "Event") -> None:
    """Vérifie un événement. Lève ValueError au premier champ invalide."""
    if not isinstance(event.event_id, str) or not event.event_id.strip():
        raise ValueError("event_id doit être un texte non vide")

    if not isinstance(event.timestamp, str):
        raise ValueError("timestamp doit être un texte ISO 8601")
    try:
        datetime.strptime(event.timestamp, TIMESTAMP_FORMAT)
    except ValueError:
        raise ValueError(
            f"timestamp invalide : {event.timestamp!r} "
            f"(attendu : AAAA-MM-JJThh:mm:ss)"
        ) from None

    if not isinstance(event.camera_id, str) or not event.camera_id.strip():
        raise ValueError("camera_id doit être un texte non vide")

    if not _is_int(event.track_id):
        raise ValueError("track_id doit être un entier")

    if event.status not in STATUSES:
        raise ValueError(
            f"status invalide : {event.status!r} (attendu : {', '.join(STATUSES)})"
        )

    if isinstance(event.confidence, bool) or not isinstance(
        event.confidence, (int, float)
    ):
        raise ValueError("confidence doit être un nombre")
    if not 0 <= event.confidence <= 1:
        raise ValueError("confidence doit être comprise entre 0 et 1")

    if not _is_int(event.frames_observed) or event.frames_observed < 0:
        raise ValueError("frames_observed doit être un entier positif ou nul")


def make_event(passage: dict, camera_id: str, when: datetime = None) -> dict:
    """Construit un événement (dictionnaire) à partir d'un passage validé.

    Utilisé par le traitement embarqué (edge/main.py). Le résultat est conforme
    au contrat commun ; Event.from_dict() permet de le revérifier.
    """
    if passage["status"] not in STATUSES:
        raise ValueError(f"Statut inconnu : {passage['status']}")
    when = when or datetime.now()
    timestamp = when.strftime(TIMESTAMP_FORMAT)
    return {
        "event_id": make_event_id(timestamp, passage["track_id"]),
        "timestamp": timestamp,
        "camera_id": camera_id,
        "track_id": passage["track_id"],
        "status": passage["status"],
        "confidence": passage["confidence"],
        "frames_observed": passage["frames_observed"],
    }
