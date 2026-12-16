"""Tests de la base SQLite et du format d'événement.

Lancer depuis la racine du projet :
    python -m unittest tests.test_database -v
"""

import os
import sqlite3
import tempfile
import unittest
from contextlib import closing

from common.events import Event, make_event_id
from edge import database


def faux_evenement(timestamp="2026-12-14T10:32:05", track_id=17, status="helmet", **kw):
    donnees = dict(
        event_id=make_event_id(timestamp, track_id),
        timestamp=timestamp,
        camera_id="cam01",
        track_id=track_id,
        status=status,
        confidence=0.87,
        frames_observed=24,
    )
    donnees.update(kw)
    return Event(**donnees)


class TestEvent(unittest.TestCase):
    def test_exemple_du_contrat_est_valide(self):
        e = Event.from_dict({
            "event_id": "2026-12-14T10:32:05_17",
            "timestamp": "2026-12-14T10:32:05",
            "camera_id": "cam01",
            "track_id": 17,
            "status": "helmet",
            "confidence": 0.87,
            "frames_observed": 24,
        })
        self.assertEqual(e.status, "helmet")
        self.assertEqual(Event.from_dict(e.to_dict()), e)

    def test_make_event_id(self):
        self.assertEqual(make_event_id("2026-12-14T10:32:05", 17), "2026-12-14T10:32:05_17")

    def test_champ_manquant(self):
        with self.assertRaises(ValueError):
            Event.from_dict({"event_id": "x"})

    def test_valeurs_invalides(self):
        invalides = [
            dict(status="casque"),
            dict(confidence=1.5),
            dict(confidence=-0.1),
            dict(confidence="haute"),
            dict(frames_observed=-1),
            dict(track_id=True),
            dict(track_id="17"),
            dict(timestamp="14/12/2026 10:32"),
            dict(event_id=""),
            dict(camera_id="  "),
        ]
        for changement in invalides:
            with self.subTest(changement):
                with self.assertRaises(ValueError):
                    faux_evenement(**changement)


class TestDatabase(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        # sous-dossier inexistant : init_db doit le créer
        self.db = os.path.join(self.dossier.name, "data", "events.db")
        database.init_db(self.db)

    def test_init_cree_le_dossier_et_est_repetable(self):
        self.assertTrue(os.path.exists(self.db))
        database.init_db(self.db)  # ne doit pas échouer
        self.assertEqual(database.count_events(db_path=self.db), 0)

    def test_base_vide(self):
        self.assertIsNone(database.get_last_event(db_path=self.db))
        self.assertEqual(database.get_events(db_path=self.db), [])

    def test_ajout_et_relecture_identique(self):
        e = faux_evenement()
        self.assertTrue(database.add_event(e, db_path=self.db))
        relus = database.get_events(db_path=self.db)
        self.assertEqual(relus, [e])

    def test_pas_de_doublon(self):
        e = faux_evenement()
        self.assertTrue(database.add_event(e, db_path=self.db))
        self.assertFalse(database.add_event(e, db_path=self.db))
        self.assertEqual(database.count_events(db_path=self.db), 1)

    def test_ordre_limite_et_dernier(self):
        for i, ts in enumerate(
            ["2026-12-14T09:00:00", "2026-12-14T11:00:00", "2026-12-14T10:00:00"]
        ):
            database.add_event(faux_evenement(timestamp=ts, track_id=i), db_path=self.db)
        horodatages = [e.timestamp for e in database.get_events(db_path=self.db)]
        self.assertEqual(
            horodatages,
            ["2026-12-14T11:00:00", "2026-12-14T10:00:00", "2026-12-14T09:00:00"],
        )
        self.assertEqual(len(database.get_events(limit=2, db_path=self.db)), 2)
        self.assertEqual(
            database.get_last_event(db_path=self.db).timestamp, "2026-12-14T11:00:00"
        )

    def test_filtre_par_periode(self):
        for jour in (13, 14, 15):
            database.add_event(
                faux_evenement(timestamp=f"2026-12-{jour}T12:00:00", track_id=jour),
                db_path=self.db,
            )
        # début inclus, fin exclue
        periode = dict(start="2026-12-14T00:00:00", end="2026-12-15T00:00:00")
        evenements = database.get_events(db_path=self.db, **periode)
        self.assertEqual([e.timestamp for e in evenements], ["2026-12-14T12:00:00"])
        self.assertEqual(database.count_events(db_path=self.db, **periode), 1)
        self.assertEqual(database.count_events(start="2026-12-14T00:00:00", db_path=self.db), 2)
        # un événement pile à la borne de fin n'est pas compté
        database.add_event(
            faux_evenement(timestamp="2026-12-15T00:00:00", track_id=99), db_path=self.db
        )
        self.assertEqual(database.count_events(db_path=self.db, **periode), 1)

    def test_la_base_refuse_un_statut_invalide(self):
        # filet de sécurité : même un INSERT direct est rejeté par la base
        with closing(sqlite3.connect(self.db)) as conn:
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO events VALUES ('a', '2026-12-14T10:00:00', 'cam01', 1, 'oups', 0.5, 3)"
                )

    def test_deux_connexions_en_meme_temps(self):
        # le traitement écrit pendant que le tableau de bord lit
        lecteur = sqlite3.connect(self.db)
        try:
            lecteur.execute("SELECT COUNT(*) FROM events").fetchone()
            self.assertTrue(database.add_event(faux_evenement(), db_path=self.db))
            self.assertEqual(lecteur.execute("SELECT COUNT(*) FROM events").fetchone()[0], 1)
        finally:
            lecteur.close()


class TestChemin(unittest.TestCase):
    def test_chemin_par_defaut_sans_config(self):
        self.assertEqual(database.get_db_path("n_existe_pas.yaml"), database.DEFAULT_DB_PATH)

    def test_chemin_lu_dans_la_config(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = os.path.join(d, "config.yaml")
            with open(cfg, "w", encoding="utf-8") as f:
                f.write("database:\n  path: ailleurs/base.db\n")
            self.assertEqual(database.get_db_path(cfg), "ailleurs/base.db")


if __name__ == "__main__":
    unittest.main()
