"""Générateur de faux événements, pour développer le tableau de bord seul.

Les événements respectent le contrat commun. Avec la même graine et le même
jour, on obtient les mêmes événements : relancer le script n'ajoute pas de
doublons (un événement déjà présent est ignoré par la base), il complète
seulement la fin de la journée en cours. Un autre jour donne d'autres événements.

Utilisation, depuis la racine du projet :
    python -m dashboard.fake_events --jours 45 --par-jour 80     # historique
    python -m dashboard.fake_events --direct                     # simule des passages EN CONTINU

Avec --direct, un nouveau passage est ajouté à la base toutes les quelques
secondes (et le faux état système est mis à jour) : le tableau de bord bouge
comme avec la vraie caméra. Ctrl+C pour arrêter.
"""

import argparse
import random
import time
from datetime import datetime, timedelta

from common.events import (
    STATUS_HELMET,
    STATUS_NO_HELMET,
    STATUS_UNCERTAIN,
    TIMESTAMP_FORMAT,
    Event,
    make_event_id,
)

# Poids par heure de la journée : pics le matin, à midi et en fin d'après-midi
_POIDS_HEURE = {
    7: 2, 8: 8, 9: 6, 10: 4, 11: 5, 12: 8, 13: 7, 14: 5,
    15: 4, 16: 6, 17: 9, 18: 6, 19: 3, 20: 1,
}

# Répartition des statuts : environ 70 % / 20 % / 10 %
_STATUTS = (STATUS_HELMET, STATUS_NO_HELMET, STATUS_UNCERTAIN)
_POIDS_STATUT = (70, 20, 10)

_FACTEUR_WEEKEND = 0.3  # campus beaucoup moins fréquenté le samedi et le dimanche


def generate_events(
    days: int = 14,
    per_day: int = 80,
    end: datetime = None,
    seed: int = 42,
    camera_id: str = "cam01",
) -> list:
    """Retourne une liste d'événements, triés par heure.

    days    : nombre de jours, le dernier étant celui de `end`
    per_day : nombre moyen de passages un jour de semaine
    end     : instant le plus tardif (par défaut : maintenant) ; aucun
              événement n'est généré après cet instant
    seed    : graine du hasard, pour des résultats reproductibles
    """
    if days < 1:
        raise ValueError("days doit être au moins 1")
    if per_day < 0:
        raise ValueError("per_day ne peut pas être négatif")

    end = end or datetime.now().replace(microsecond=0)
    rng = random.Random(seed)
    heures = list(_POIDS_HEURE)
    poids_heures = list(_POIDS_HEURE.values())

    horodatages = []
    for i in range(days):
        jour = (end - timedelta(days=days - 1 - i)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        moyenne = per_day * (_FACTEUR_WEEKEND if jour.weekday() >= 5 else 1)
        nombre = round(moyenne * rng.uniform(0.8, 1.2))
        for _ in range(nombre):
            h = rng.choices(heures, weights=poids_heures)[0]
            moment = jour.replace(
                hour=h, minute=rng.randrange(60), second=rng.randrange(60)
            )
            if moment <= end:
                horodatages.append(moment)
    horodatages.sort()

    evenements = []
    for track_id, moment in enumerate(horodatages, start=1):
        statut = rng.choices(_STATUTS, weights=_POIDS_STATUT)[0]
        if statut == STATUS_UNCERTAIN:
            confiance = rng.uniform(0.30, 0.65)
            images = rng.randint(2, 12)
        else:
            confiance = rng.uniform(0.70, 0.98)
            images = rng.randint(5, 40)
        horodatage = moment.strftime(TIMESTAMP_FORMAT)
        evenements.append(
            Event(
                event_id=make_event_id(horodatage, track_id),
                timestamp=horodatage,
                camera_id=camera_id,
                track_id=track_id,
                status=statut,
                confidence=round(confiance, 2),
                frames_observed=images,
            )
        )
    return evenements


def live_event(rng, track_id: int, now: datetime = None, helmet_share: float = 0.7,
               camera_id: str = "cam01") -> Event:
    """Un seul passage « en direct », daté de maintenant.

    helmet_share : probabilité d'un passage avec casque (le reste se partage
    entre sans casque et incertain, environ 2 pour 1).
    """
    now = (now or datetime.now()).replace(microsecond=0)
    reste = 1 - helmet_share
    statut = rng.choices(
        _STATUTS, weights=(helmet_share, reste * 0.65, reste * 0.35)
    )[0]
    if statut == STATUS_UNCERTAIN:
        confiance, images = rng.uniform(0.30, 0.65), rng.randint(2, 12)
    else:
        confiance, images = rng.uniform(0.70, 0.98), rng.randint(5, 40)
    horodatage = now.strftime(TIMESTAMP_FORMAT)
    return Event(
        event_id=make_event_id(horodatage, track_id),
        timestamp=horodatage,
        camera_id=camera_id,
        track_id=track_id,
        status=statut,
        confidence=round(confiance, 2),
        frames_observed=images,
    )


def run_live(db_path: str, status_file: str, interval: float) -> None:
    """Ajoute un passage toutes les `interval` secondes environ, jusqu'à Ctrl+C.

    La part de casques évolue doucement (entre 50 % et 90 %) pour que le taux
    affiché varie comme dans la réalité.
    """
    from dashboard.fake_status import build_status, write_status
    from edge import database

    rng = random.Random()
    track_id = database.count_events(db_path=db_path) + 1
    part = 0.7
    print(f"Mode direct : un passage environ toutes les {interval:g} s dans {db_path} "
          f"(Ctrl+C pour arrêter).")
    try:
        while True:
            part = min(0.9, max(0.5, part + rng.uniform(-0.04, 0.04)))
            evenement = live_event(rng, track_id, helmet_share=part)
            while not database.add_event(evenement, db_path=db_path):
                track_id += 1  # même seconde et même numéro : on passe au suivant
                evenement = live_event(rng, track_id, helmet_share=part)
            track_id += 1
            print(f"{evenement.timestamp}  {evenement.status:<10}  confiance {evenement.confidence:.2f}")
            if status_file:
                write_status(status_file, build_status(rng=rng))
            time.sleep(rng.uniform(0.5, 1.5) * interval)
    except KeyboardInterrupt:
        print("\nArrêt du mode direct.")


def main(argv=None) -> int:
    # imports ici : les tests de generate_events() n'ont pas besoin de la base
    from edge import database

    parser = argparse.ArgumentParser(description="Remplit la base de faux événements.")
    parser.add_argument("--jours", type=int, default=45, help="nombre de jours d'historique (défaut 45)")
    parser.add_argument("--par-jour", type=int, default=80, help="passages moyens par jour de semaine (défaut 80)")
    parser.add_argument("--graine", type=int, default=42, help="graine du hasard (défaut 42)")
    parser.add_argument("--base", default=None, help="chemin de la base (défaut : config.yaml)")
    parser.add_argument("--direct", action="store_true",
                        help="ajoute ensuite des passages en continu (simule la caméra)")
    parser.add_argument("--intervalle", type=float, default=3.0,
                        help="secondes moyennes entre deux passages en mode direct (défaut 3)")
    parser.add_argument("--etat", default=None,
                        help="fichier d'état système mis à jour en mode direct (défaut : config.yaml)")
    args = parser.parse_args(argv)

    chemin = database.init_db(args.base)
    evenements = generate_events(args.jours, args.par_jour, seed=args.graine)
    ajoutes = sum(database.add_event(e, db_path=chemin) for e in evenements)
    print(f"{ajoutes} événements ajoutés dans {chemin} "
          f"({len(evenements) - ajoutes} déjà présents).")
    if args.direct:
        etat = args.etat
        if etat is None:
            from dashboard.app import load_settings
            etat = load_settings()["status_file"]
        run_live(chemin, etat, args.intervalle)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
