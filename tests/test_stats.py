"""Tests des statistiques et du générateur de faux événements.

Lancer depuis la racine du projet :
    python -m unittest tests.test_stats -v
"""

import os
import tempfile
import unittest
from collections import Counter
from datetime import datetime, timedelta

from common.events import Event, make_event_id
from dashboard.fake_events import generate_events, live_event
from edge import database

FIN = datetime(2026, 12, 14, 15, 0, 0)


def evt(timestamp, status, track_id):
    return Event(
        event_id=make_event_id(timestamp, track_id),
        timestamp=timestamp,
        camera_id="cam01",
        track_id=track_id,
        status=status,
        confidence=0.9,
        frames_observed=10,
    )


class TestGenerateurFauxEvenements(unittest.TestCase):
    def test_reproductible(self):
        a = generate_events(7, 50, end=FIN, seed=1)
        b = generate_events(7, 50, end=FIN, seed=1)
        self.assertEqual(a, b)
        self.assertNotEqual(a, generate_events(7, 50, end=FIN, seed=2))

    def test_evenements_valides_et_uniques(self):
        evenements = generate_events(14, 80, end=FIN)
        self.assertGreater(len(evenements), 200)
        self.assertEqual(len({e.event_id for e in evenements}), len(evenements))
        # trié, et rien après l'instant de fin
        horodatages = [e.timestamp for e in evenements]
        self.assertEqual(horodatages, sorted(horodatages))
        self.assertLessEqual(horodatages[-1], FIN.strftime("%Y-%m-%dT%H:%M:%S"))

    def test_repartition_des_statuts(self):
        evenements = generate_events(30, 100, end=FIN)
        compte = Counter(e.status for e in evenements)
        total = len(evenements)
        self.assertAlmostEqual(compte["helmet"] / total, 0.70, delta=0.06)
        self.assertAlmostEqual(compte["no_helmet"] / total, 0.20, delta=0.06)
        self.assertAlmostEqual(compte["uncertain"] / total, 0.10, delta=0.05)

    def test_relancer_plus_tard_le_meme_jour_ne_change_pas_le_debut(self):
        tot = generate_events(3, 60, end=FIN)
        tard = generate_events(3, 60, end=FIN + timedelta(hours=3))
        self.assertEqual(tard[: len(tot)], tot)

    def test_parametres_invalides(self):
        with self.assertRaises(ValueError):
            generate_events(0)
        with self.assertRaises(ValueError):
            generate_events(5, -1)


class TestEvenementEnDirect(unittest.TestCase):
    def test_evenement_date_de_maintenant(self):
        import random
        from datetime import datetime
        maintenant = datetime(2026, 12, 14, 10, 30, 5)
        e = live_event(random.Random(1), 7, now=maintenant)
        self.assertEqual(e.timestamp, "2026-12-14T10:30:05")
        self.assertEqual(e.event_id, "2026-12-14T10:30:05_7")

    def test_part_de_casques_respectee(self):
        import random
        rng = random.Random(3)
        statuts = [live_event(rng, i, helmet_share=0.9).status for i in range(1, 2001)]
        part = statuts.count("helmet") / len(statuts)
        self.assertAlmostEqual(part, 0.9, delta=0.03)


class TestStatistiques(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        self.db = os.path.join(self.dossier.name, "events.db")
        database.init_db(self.db)

    def ajouter(self, *evenements):
        for e in evenements:
            database.add_event(e, db_path=self.db)

    def test_base_vide(self):
        s = database.stats_summary(db_path=self.db)
        self.assertEqual(
            (s["total"], s["helmet"], s["no_helmet"], s["uncertain"]), (0, 0, 0, 0)
        )
        self.assertIsNone(s["helmet_rate"])
        self.assertIsNone(s["uncertain_share"])
        self.assertEqual(len(database.stats_by_hour(db_path=self.db)), 24)
        self.assertEqual(database.stats_by_day(db_path=self.db), [])

    def test_resume_exclut_les_incertains_du_taux(self):
        self.ajouter(
            evt("2026-12-14T08:00:00", "helmet", 1),
            evt("2026-12-14T08:05:00", "helmet", 2),
            evt("2026-12-14T08:10:00", "helmet", 3),
            evt("2026-12-14T09:00:00", "no_helmet", 4),
            evt("2026-12-14T09:30:00", "uncertain", 5),
            evt("2026-12-14T09:45:00", "uncertain", 6),
        )
        s = database.stats_summary(db_path=self.db)
        self.assertEqual(s["total"], 6)
        self.assertEqual((s["helmet"], s["no_helmet"], s["uncertain"]), (3, 1, 2))
        self.assertAlmostEqual(s["helmet_rate"], 3 / 4)       # 3 casques sur 4 jugés
        self.assertAlmostEqual(s["uncertain_share"], 2 / 6)   # 2 incertains sur 6

    def test_taux_avec_uniquement_des_incertains(self):
        self.ajouter(evt("2026-12-14T08:00:00", "uncertain", 1))
        s = database.stats_summary(db_path=self.db)
        self.assertIsNone(s["helmet_rate"])
        self.assertEqual(s["uncertain_share"], 1.0)

    def test_par_heure(self):
        self.ajouter(
            evt("2026-12-14T08:00:00", "helmet", 1),
            evt("2026-12-15T08:59:59", "no_helmet", 2),   # autre jour, même heure
            evt("2026-12-14T17:00:00", "uncertain", 3),
        )
        heures = database.stats_by_hour(db_path=self.db)
        self.assertEqual([h["hour"] for h in heures], list(range(24)))
        self.assertEqual(heures[8]["total"], 2)
        self.assertEqual((heures[8]["helmet"], heures[8]["no_helmet"]), (1, 1))
        self.assertEqual(heures[17]["uncertain"], 1)
        self.assertEqual(heures[3]["total"], 0)
        self.assertEqual(sum(h["total"] for h in heures), 3)

    def test_par_jour_et_periode(self):
        self.ajouter(
            evt("2026-12-13T10:00:00", "helmet", 1),
            evt("2026-12-14T10:00:00", "helmet", 2),
            evt("2026-12-14T11:00:00", "no_helmet", 3),
            evt("2026-12-16T10:00:00", "helmet", 4),
        )
        jours = database.stats_by_day(db_path=self.db)
        self.assertEqual([j["day"] for j in jours], ["2026-12-13", "2026-12-14", "2026-12-16"])
        self.assertEqual([j["total"] for j in jours], [1, 2, 1])
        restreint = database.stats_by_day(
            start="2026-12-14T00:00:00", end="2026-12-15T00:00:00", db_path=self.db
        )
        self.assertEqual([(j["day"], j["total"]) for j in restreint], [("2026-12-14", 2)])

    def test_coherence_avec_le_contenu_de_la_base(self):
        """Les statistiques doivent correspondre exactement aux événements stockés."""
        self.ajouter(*generate_events(14, 80, end=FIN))
        evenements = database.get_events(db_path=self.db)
        compte = Counter(e.status for e in evenements)

        s = database.stats_summary(db_path=self.db)
        self.assertEqual(s["total"], len(evenements))
        for statut in ("helmet", "no_helmet", "uncertain"):
            self.assertEqual(s[statut], compte[statut])

        heures = database.stats_by_hour(db_path=self.db)
        self.assertEqual(sum(h["total"] for h in heures), len(evenements))
        attendu_heure = Counter(int(e.timestamp[11:13]) for e in evenements)
        for h in heures:
            self.assertEqual(h["total"], attendu_heure[h["hour"]])

        jours = database.stats_by_day(db_path=self.db)
        self.assertEqual(sum(j["total"] for j in jours), len(evenements))
        attendu_jour = Counter(e.timestamp[:10] for e in evenements)
        self.assertEqual({j["day"]: j["total"] for j in jours}, dict(attendu_jour))
        for j in jours:
            self.assertEqual(j["helmet"] + j["no_helmet"] + j["uncertain"], j["total"])


if __name__ == "__main__":
    unittest.main()
