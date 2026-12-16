"""Importe les événements de la partie 2 (data/events.jsonl) dans la base SQLite.

Le traitement embarqué écrit un événement JSON par ligne dans `edge.events_file`.
Ce programme les lit et les ajoute à la base que lit le tableau de bord.
Il peut être relancé sans risque : un événement déjà présent est ignoré.

Utilisation, depuis la racine du projet :
    python -m dashboard.import_events              # importe le fichier une fois
    python -m dashboard.import_events --suivre     # reste actif et importe les nouveaux passages
"""

import argparse
import json
import os
import time
from dataclasses import dataclass

from common.events import Event

DEFAULT_SOURCE = "data/events.jsonl"
CONFIG_PATH = "config/config.yaml"


@dataclass
class Bilan:
    """Résultat d'un import : lignes ajoutées, déjà présentes, ou refusées."""

    ajoutes: int = 0
    doublons: int = 0
    invalides: int = 0

    def __iadd__(self, autre: "Bilan") -> "Bilan":
        self.ajoutes += autre.ajoutes
        self.doublons += autre.doublons
        self.invalides += autre.invalides
        return self


def get_source_path(config_path: str = CONFIG_PATH) -> str:
    """Fichier d'événements de la partie 2 (clé edge.events_file de config.yaml)."""
    try:
        import yaml

        with open(config_path, encoding="utf-8") as f:
            config = yaml.safe_load(f) or {}
        return (config.get("edge") or {}).get("events_file") or DEFAULT_SOURCE
    except (OSError, ImportError):
        return DEFAULT_SOURCE


def importer(source: str, db_path: str = None, position: int = 0,
             fin_complete: bool = True) -> tuple:
    """Ajoute à la base les événements de `source` à partir de l'octet `position`.

    Renvoie (bilan, nouvelle_position). Une ligne incomplète à la fin du fichier
    (le traitement embarqué est en train de l'écrire) n'est lue que si
    `fin_complete` est vrai ; sinon elle est reprise à l'appel suivant.
    Une ligne illisible ou invalide est comptée comme invalide, jamais fatale.
    """
    from edge import database  # ici : le module se teste sans base ouverte

    bilan = Bilan()
    if os.path.getsize(source) < position:
        position = 0  # le fichier a été vidé ou remplacé : on repart du début
    with open(source, "rb") as f:
        f.seek(position)
        for brut in f:
            if not brut.endswith(b"\n") and not fin_complete:
                break
            position += len(brut)
            texte = brut.decode("utf-8", errors="replace").strip()
            if not texte:
                continue
            try:
                evenement = Event.from_dict(json.loads(texte))
            except (ValueError, TypeError):
                bilan.invalides += 1
                continue
            if database.add_event(evenement, db_path=db_path):
                bilan.ajoutes += 1
            else:
                bilan.doublons += 1
    return bilan, position


def resume(bilan: Bilan) -> str:
    texte = f"{bilan.ajoutes} événement(s) ajouté(s), {bilan.doublons} déjà présent(s)"
    if bilan.invalides:
        texte += f", {bilan.invalides} ligne(s) invalide(s) ignorée(s)"
    return texte + "."


def main(argv=None) -> int:
    from edge import database

    parser = argparse.ArgumentParser(
        description="Importe les événements de la partie 2 dans la base du tableau de bord.")
    parser.add_argument("--source", default=None,
                        help="fichier JSON Lines à lire (défaut : edge.events_file de config.yaml)")
    parser.add_argument("--base", default=None, help="chemin de la base (défaut : config.yaml)")
    parser.add_argument("--suivre", action="store_true",
                        help="reste actif et importe les nouveaux passages au fur et à mesure")
    parser.add_argument("--intervalle", type=float, default=1.0,
                        help="secondes entre deux lectures avec --suivre (défaut 1)")
    args = parser.parse_args(argv)

    source = args.source or get_source_path()
    chemin = database.init_db(args.base)

    if not args.suivre:
        if not os.path.exists(source):
            print(f"Fichier introuvable : {source} (lancer d'abord le traitement embarqué).")
            return 1
        bilan, _ = importer(source, chemin)
        print(f"{resume(bilan)} Base : {chemin}")
        return 0

    print(f"Suivi de {source} vers {chemin} (Ctrl+C pour arrêter).")
    position = 0
    try:
        while True:
            if os.path.exists(source):
                bilan, position = importer(source, chemin, position, fin_complete=False)
                if bilan.ajoutes or bilan.invalides:
                    print(resume(bilan))
            time.sleep(args.intervalle)
    except KeyboardInterrupt:
        print("\nArrêt du suivi.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
