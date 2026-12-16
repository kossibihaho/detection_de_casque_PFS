"""Tests de l'API du tableau de bord.

Lancer depuis la racine du projet :
    python -m unittest tests.test_dashboard -v
"""

import json
import os
import tempfile
import unittest
from datetime import datetime

try:
    import flask  # noqa: F401
except ImportError:
    raise unittest.SkipTest("Flask n'est pas installé (pip install -r requirements.txt)")

from dashboard.app import create_app
from common.events import Event, make_event_id
from dashboard.fake_events import generate_events
from edge import database

MAINTENANT = datetime(2026, 12, 14, 15, 0, 0)


def evt(timestamp, status, track_id, camera_id="cam01"):
    return Event(
        event_id=make_event_id(timestamp, track_id),
        timestamp=timestamp,
        camera_id=camera_id,
        track_id=track_id,
        status=status,
        confidence=0.9,
        frames_observed=10,
    )


class BaseAPI(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        self.db = os.path.join(self.dossier.name, "events.db")
        self.fichier_etat = os.path.join(self.dossier.name, "status.json")
        # connexion désactivée ici : elle est testée dans tests/test_dashboard_auth.py
        self.app = create_app(
            db_path=self.db,
            now=lambda: MAINTENANT,
            status_file=self.fichier_etat,
            login_required=False,
        )
        self.client = self.app.test_client()

    def ajouter(self, *evenements):
        for e in evenements:
            database.add_event(e, db_path=self.db)

    def get(self, url):
        reponse = self.client.get(url)
        return reponse.status_code, reponse.get_json()


class TestResume(BaseAPI):
    def test_base_vide(self):
        code, data = self.get("/api/summary")
        self.assertEqual(code, 200)
        for bloc in ("period", "today", "total"):
            self.assertEqual(data[bloc]["total"], 0)
            self.assertIsNone(data[bloc]["helmet_rate"])

    def test_periode_aujourdhui_et_cumul(self):
        self.ajouter(
            evt("2026-12-12T10:00:00", "helmet", 1),
            evt("2026-12-13T10:00:00", "no_helmet", 2),
            evt("2026-12-14T08:00:00", "helmet", 3),
            evt("2026-12-14T09:00:00", "uncertain", 4),
        )
        code, data = self.get("/api/summary?debut=2026-12-13&fin=2026-12-14")
        self.assertEqual(code, 200)
        self.assertEqual(data["period"]["total"], 3)          # 13 et 14 décembre
        self.assertEqual(data["today"]["total"], 2)           # 14 décembre seulement
        self.assertEqual(data["total"]["total"], 4)           # tout
        self.assertAlmostEqual(data["period"]["helmet_rate"], 0.5)  # 1 casque, 1 sans casque

    def test_fin_incluse_et_lendemain_exclu(self):
        self.ajouter(
            evt("2026-12-14T23:59:59", "helmet", 1),
            evt("2026-12-15T00:00:00", "helmet", 2),
        )
        _, data = self.get("/api/summary?debut=2026-12-14&fin=2026-12-14")
        self.assertEqual(data["period"]["total"], 1)

    def test_dates_invalides(self):
        for url in (
            "/api/summary?debut=14-12-2026",
            "/api/summary?fin=demain",
            "/api/hourly?debut=2026-13-01",
            "/api/daily?debut=2026-12-15&fin=2026-12-14",
        ):
            with self.subTest(url):
                code, data = self.get(url)
                self.assertEqual(code, 400)
                self.assertIn("error", data)

    def test_lecture_seule(self):
        for url in ("/api/summary", "/api/recent", "/api/status"):
            with self.subTest(url):
                self.assertEqual(self.client.post(url).status_code, 405)
                self.assertEqual(self.client.delete(url).status_code, 405)


class TestParHeureEtParJour(BaseAPI):
    def test_24_heures_meme_sans_donnees(self):
        code, data = self.get("/api/hourly")
        self.assertEqual(code, 200)
        self.assertEqual(len(data), 24)
        self.assertTrue(all(h["total"] == 0 for h in data))

    def test_par_heure(self):
        self.ajouter(evt("2026-12-14T08:10:00", "helmet", 1), evt("2026-12-14T08:20:00", "no_helmet", 2))
        _, data = self.get("/api/hourly?debut=2026-12-14&fin=2026-12-14")
        self.assertEqual(data[8]["total"], 2)
        self.assertEqual(data[9]["total"], 0)

    def test_par_jour_remplit_les_jours_vides(self):
        self.ajouter(evt("2026-12-10T10:00:00", "helmet", 1), evt("2026-12-13T10:00:00", "helmet", 2))
        _, data = self.get("/api/daily")
        self.assertEqual(
            [(j["day"], j["total"]) for j in data],
            [("2026-12-10", 1), ("2026-12-11", 0), ("2026-12-12", 0), ("2026-12-13", 1)],
        )

    def test_par_jour_avec_bornes_explicites(self):
        self.ajouter(evt("2026-12-12T10:00:00", "helmet", 1))
        _, data = self.get("/api/daily?debut=2026-12-11&fin=2026-12-13")
        self.assertEqual(
            [(j["day"], j["total"]) for j in data],
            [("2026-12-11", 0), ("2026-12-12", 1), ("2026-12-13", 0)],
        )

    def test_par_jour_sans_donnees(self):
        self.assertEqual(self.get("/api/daily?debut=2026-12-01&fin=2026-12-14")[1], [])

    def test_periode_enorme_ne_gonfle_pas_la_reponse(self):
        self.ajouter(evt("2026-12-12T10:00:00", "helmet", 1))
        _, data = self.get("/api/daily?debut=1900-01-01&fin=2100-12-31")
        self.assertEqual(len(data), 1)


class TestRecentEtEtat(BaseAPI):
    def test_recent_ordre_et_limite(self):
        for i in range(30):
            self.ajouter(evt(f"2026-12-14T10:{i:02d}:00", "helmet", i + 1))
        _, data = self.get("/api/recent")
        self.assertEqual(len(data), 20)
        self.assertEqual(data[0]["timestamp"], "2026-12-14T10:29:00")
        self.assertEqual(len(self.get("/api/recent?limit=3")[1]), 3)
        self.assertEqual(len(self.get("/api/recent?limit=0")[1]), 1)      # minimum 1
        self.assertEqual(len(self.get("/api/recent?limit=9999")[1]), 30)  # maximum 200
        self.assertEqual(self.get("/api/recent?limit=abc")[0], 400)

    def test_etat_base_vide(self):
        code, data = self.get("/api/status")
        self.assertEqual(code, 200)
        self.assertIsNone(data["last_event"])
        self.assertEqual(data["event_count"], 0)
        self.assertEqual(data["now"], "2026-12-14T15:00:00")
        self.assertIsNone(data["system"])

    def test_etat_avec_dernier_evenement(self):
        self.ajouter(evt("2026-12-14T10:00:00", "helmet", 1), evt("2026-12-14T11:00:00", "no_helmet", 2))
        _, data = self.get("/api/status")
        self.assertEqual(data["event_count"], 2)
        self.assertEqual(data["last_event"]["track_id"], 2)

    def test_etat_systeme_depuis_le_fichier(self):
        with open(self.fichier_etat, "w", encoding="utf-8") as f:
            json.dump({"fps": 4.2, "temperature_c": 61.5, "last_frame_at": "2026-12-14T14:59:58"}, f)
        _, data = self.get("/api/status")
        self.assertEqual(
            data["system"],
            {"fps": 4.2, "temperature_c": 61.5, "last_frame_at": "2026-12-14T14:59:58"},
        )

    def test_etat_systeme_fichier_invalide_ou_incomplet(self):
        with open(self.fichier_etat, "w", encoding="utf-8") as f:
            f.write("pas du json")
        self.assertIsNone(self.get("/api/status")[1]["system"])
        with open(self.fichier_etat, "w", encoding="utf-8") as f:
            json.dump({"fps": True, "temperature_c": "chaud", "autre": 1}, f)
        self.assertEqual(
            self.get("/api/status")[1]["system"],
            {"fps": None, "temperature_c": None, "last_frame_at": None},
        )


class TestCoherenceAvecLaBase(BaseAPI):
    def test_les_chiffres_de_l_api_sont_ceux_de_la_base(self):
        evenements = generate_events(14, 80, end=MAINTENANT)
        self.ajouter(*evenements)
        _, resume = self.get("/api/summary")
        self.assertEqual(resume["total"]["total"], len(evenements))
        self.assertEqual(resume["period"]["total"], len(evenements))
        du_jour = [e for e in evenements if e.timestamp.startswith("2026-12-14")]
        self.assertEqual(resume["today"]["total"], len(du_jour))
        _, par_jour = self.get("/api/daily")
        self.assertEqual(sum(j["total"] for j in par_jour), len(evenements))
        _, par_heure = self.get("/api/hourly")
        self.assertEqual(sum(h["total"] for h in par_heure), len(evenements))


if __name__ == "__main__":
    unittest.main()
