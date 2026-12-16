"""Enregistrement et lecture des événements de passage dans SQLite.

Interface utilisée par :
  - la partie 2 (traitement embarqué) pour écrire : add_event()
  - la partie 3 (tableau de bord) pour lire : get_events(), stats_*()...

Chaque fonction ouvre et ferme sa propre connexion. Cela évite les problèmes
de threads avec Flask, et permet à deux processus (le traitement qui écrit,
le tableau de bord qui lit) d'utiliser la même base en même temps (mode WAL).

Les périodes sont exprimées avec des horodatages 'AAAA-MM-JJThh:mm:ss' :
start est inclus, end est exclu. Les deux sont optionnels.
"""

import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from common.events import Event

DEFAULT_DB_PATH = "data/events.db"
CONFIG_PATH = "config/config.yaml"

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    event_id        TEXT PRIMARY KEY,
    timestamp       TEXT    NOT NULL,
    camera_id       TEXT    NOT NULL,
    track_id        INTEGER NOT NULL,
    status          TEXT    NOT NULL
                    CHECK (status IN ('helmet', 'no_helmet', 'uncertain')),
    confidence      REAL    NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    frames_observed INTEGER NOT NULL CHECK (frames_observed >= 0)
);
CREATE INDEX IF NOT EXISTS idx_events_timestamp ON events (timestamp);
"""

_COLUMNS = (
    "event_id, timestamp, camera_id, track_id, status, confidence, frames_observed"
)

# Compteurs communs à toutes les statistiques
_COUNTS = """
    COUNT(*)                                       AS total,
    COALESCE(SUM(status = 'helmet'), 0)            AS helmet,
    COALESCE(SUM(status = 'no_helmet'), 0)         AS no_helmet,
    COALESCE(SUM(status = 'uncertain'), 0)         AS uncertain
"""


def get_db_path(config_path: str = CONFIG_PATH) -> str:
    """Chemin de la base, lu dans config/config.yaml (clé database.path).

    Retourne DEFAULT_DB_PATH si le fichier de configuration est absent
    ou ne contient pas cette clé.
    """
    try:
        import yaml

        with open(config_path, encoding="utf-8") as f:
            config = yaml.safe_load(f) or {}
        return config.get("database", {}).get("path") or DEFAULT_DB_PATH
    except (OSError, ImportError):
        return DEFAULT_DB_PATH


@contextmanager
def _connect(db_path: str):
    conn = sqlite3.connect(db_path, timeout=5)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _where(start, end):
    """Clause WHERE et paramètres pour une période (start inclus, end exclu)."""
    conditions, params = [], []
    if start is not None:
        conditions.append("timestamp >= ?")
        params.append(start)
    if end is not None:
        conditions.append("timestamp < ?")
        params.append(end)
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    return where, params


def init_db(db_path: str = None) -> str:
    """Crée le dossier et la table si besoin. Retourne le chemin utilisé."""
    db_path = db_path or get_db_path()
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with _connect(db_path) as conn:
        # WAL : lecture et écriture simultanées par deux processus
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)
    return db_path


def add_event(event: Event, db_path: str = None) -> bool:
    """Enregistre un événement.

    Retourne True si l'événement a été ajouté, False s'il existait déjà
    (même event_id) : un passage n'est jamais enregistré deux fois.
    """
    db_path = db_path or get_db_path()
    with _connect(db_path) as conn:
        cursor = conn.execute(
            f"INSERT OR IGNORE INTO events ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                event.event_id,
                event.timestamp,
                event.camera_id,
                event.track_id,
                event.status,
                event.confidence,
                event.frames_observed,
            ),
        )
        return cursor.rowcount == 1


def _row_to_event(row: sqlite3.Row) -> Event:
    return Event(**dict(row))


def get_events(
    start: str = None,
    end: str = None,
    limit: int = None,
    db_path: str = None,
    ascending: bool = False,
) -> list:
    """Événements d'une période, du plus récent au plus ancien.

    ascending=True inverse l'ordre (du plus ancien au plus récent).
    limit : nombre maximal d'événements.
    """
    db_path = db_path or get_db_path()
    where, params = _where(start, end)
    sens = "ASC" if ascending else "DESC"
    sql = (
        f"SELECT {_COLUMNS} FROM events {where} "
        f"ORDER BY timestamp {sens}, event_id {sens}"
    )
    if limit is not None:
        sql += " LIMIT ?"
        params.append(int(limit))
    with closing(sqlite3.connect(db_path, timeout=5)) as conn:
        conn.row_factory = sqlite3.Row
        return [_row_to_event(r) for r in conn.execute(sql, params).fetchall()]


def get_last_event(db_path: str = None):
    """Dernier événement enregistré, ou None si la base est vide."""
    events = get_events(limit=1, db_path=db_path)
    return events[0] if events else None


def count_events(start: str = None, end: str = None, db_path: str = None) -> int:
    """Nombre d'événements d'une période (mêmes bornes que get_events)."""
    db_path = db_path or get_db_path()
    where, params = _where(start, end)
    with closing(sqlite3.connect(db_path, timeout=5)) as conn:
        return conn.execute(f"SELECT COUNT(*) FROM events {where}", params).fetchone()[0]


# ----------------------------------------------------------------------
# Statistiques
# ----------------------------------------------------------------------

def _query(sql: str, params: list, db_path: str) -> list:
    with closing(sqlite3.connect(db_path, timeout=5)) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def stats_summary(start: str = None, end: str = None, db_path: str = None) -> dict:
    """Totaux d'une période.

    Retourne total, helmet, no_helmet, uncertain, et deux taux (None si
    le calcul est impossible) :
      - helmet_rate : helmet / (helmet + no_helmet), incertains exclus
      - uncertain_share : uncertain / total
    """
    db_path = db_path or get_db_path()
    where, params = _where(start, end)
    row = _query(f"SELECT {_COUNTS} FROM events {where}", params, db_path)[0]
    avec_verdict = row["helmet"] + row["no_helmet"]
    row["helmet_rate"] = row["helmet"] / avec_verdict if avec_verdict else None
    row["uncertain_share"] = row["uncertain"] / row["total"] if row["total"] else None
    return row


def stats_by_hour(start: str = None, end: str = None, db_path: str = None) -> list:
    """Passages par heure de la journée (0 à 23), cumulés sur la période.

    Retourne toujours 24 lignes {hour, total, helmet, no_helmet, uncertain},
    avec des zéros pour les heures sans passage.
    """
    db_path = db_path or get_db_path()
    where, params = _where(start, end)
    rows = _query(
        f"SELECT CAST(substr(timestamp, 12, 2) AS INTEGER) AS hour, {_COUNTS} "
        f"FROM events {where} GROUP BY hour",
        params,
        db_path,
    )
    par_heure = {r["hour"]: r for r in rows}
    vide = {"total": 0, "helmet": 0, "no_helmet": 0, "uncertain": 0}
    return [
        {"hour": h, **{k: par_heure.get(h, vide)[k] for k in vide}} for h in range(24)
    ]


def stats_by_day(start: str = None, end: str = None, db_path: str = None) -> list:
    """Passages par jour, du plus ancien au plus récent.

    Ne retourne que les jours où il y a eu au moins un passage :
    {day: 'AAAA-MM-JJ', total, helmet, no_helmet, uncertain}.
    """
    db_path = db_path or get_db_path()
    where, params = _where(start, end)
    return _query(
        f"SELECT substr(timestamp, 1, 10) AS day, {_COUNTS} "
        f"FROM events {where} GROUP BY day ORDER BY day",
        params,
        db_path,
    )
