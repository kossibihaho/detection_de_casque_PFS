"""Faux état système, pour développer le tableau de bord sans le traitement embarqué.

Écrit le fichier data/status.json (chemin lu dans config.yaml) au format décrit
dans docs/etat-systeme.md. Quand la partie 2 écrira le vrai fichier, il suffira
de ne plus lancer ce script : le tableau de bord lit le même fichier.

Utilisation, depuis la racine du projet :
    python -m dashboard.fake_status                  # écrit une fois
    python -m dashboard.fake_status --boucle         # met à jour toutes les 2 s (Ctrl+C pour arrêter)
    python -m dashboard.fake_status --retard 300     # dernière image vieille de 5 min (teste l'alerte)
"""

import argparse
import json
import os
import random
import tempfile
import time
from datetime import datetime, timedelta

from common.events import TIMESTAMP_FORMAT


def build_status(now: datetime = None, rng=None, delay_s: int = 0) -> dict:
    """Un état plausible : 3,5 à 5,5 images/s, 55 à 68 °C.

    delay_s : âge de la dernière image, en secondes (0 = à l'instant).
    """
    now = (now or datetime.now()).replace(microsecond=0)
    rng = rng or random
    derniere = now - timedelta(seconds=delay_s)
    return {
        "fps": round(rng.uniform(3.5, 5.5), 1),
        "temperature_c": round(rng.uniform(55, 68), 1),
        "last_frame_at": derniere.strftime(TIMESTAMP_FORMAT),
    }


def write_status(path: str, status: dict) -> None:
    """Écrit le fichier d'un seul coup (écriture atomique).

    On écrit dans un fichier temporaire puis on le renomme : le tableau de bord
    ne peut jamais lire un fichier à moitié écrit. Le traitement embarqué doit
    faire de même.
    """
    dossier = os.path.dirname(path) or "."
    os.makedirs(dossier, exist_ok=True)
    fd, temporaire = tempfile.mkstemp(dir=dossier, prefix=".status-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(status, f)
        os.replace(temporaire, path)
    except BaseException:
        try:
            os.unlink(temporaire)
        except OSError:
            pass
        raise


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Écrit un faux état système.")
    parser.add_argument("--fichier", default=None, help="chemin du fichier (défaut : config.yaml)")
    parser.add_argument("--boucle", action="store_true", help="mise à jour continue")
    parser.add_argument("--intervalle", type=float, default=2.0, help="secondes entre deux mises à jour (défaut 2)")
    parser.add_argument("--retard", type=int, default=0, help="âge de la dernière image en secondes (défaut 0)")
    args = parser.parse_args(argv)

    chemin = args.fichier
    if chemin is None:
        from dashboard.app import load_settings  # import ici : évite de charger Flask pour les tests

        chemin = load_settings()["status_file"]

    try:
        while True:
            etat = build_status(delay_s=args.retard)
            write_status(chemin, etat)
            print(f"{chemin} : {etat}")
            if not args.boucle:
                return 0
            time.sleep(args.intervalle)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
