# État système pour le tableau de bord (voir docs/etat-systeme.md)
import json
import os
import tempfile
from datetime import datetime

from common.events import TIMESTAMP_FORMAT

THERMAL_FILE = "/sys/class/thermal/thermal_zone0/temp"


def read_temperature():
    """Température du processeur en °C, ou None si elle n'est pas disponible."""
    try:
        with open(THERMAL_FILE, encoding="utf-8") as f:
            return round(int(f.read().strip()) / 1000, 1)
    except (OSError, ValueError):
        return None


def build_status(fps, now=None):
    """État au format de docs/etat-systeme.md."""
    now = now or datetime.now()
    return {
        "fps": round(fps, 1),
        "temperature_c": read_temperature(),
        "last_frame_at": now.strftime(TIMESTAMP_FORMAT),
    }


def write_status(path, status):
    """Écrit le fichier de façon atomique : fichier temporaire, puis renommage."""
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=folder, prefix=".status-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(status, f)
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
