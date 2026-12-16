"""Tests de la connexion, de l'état système et de l'alerte horloge.

Lancer depuis la racine du projet :
    python -m unittest tests.test_dashboard_auth -v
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

from dashboard import app as app_module
from dashboard import fake_status
from dashboard.app import create_app, read_system_status
from common.events import Event, make_event_id
from edge import database

MAINTENANT = datetime(2026, 12, 14, 15, 0, 0)


class BaseAuth(unittest.TestCase):
    """Application avec connexion, identifiants par défaut (admin / admin)."""

    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        self.db = os.path.join(self.dossier.name, "events.db")
        self.app = create_app(
            db_path=self.db,
            now=lambda: MAINTENANT,
            status_file=os.path.join(self.dossier.name, "status.json"),
            login_required=True,
            credentials=("admin", "admin"),
        )
        self.client = self.app.test_client()

    def connecter(self, identifiant="admin", mot_de_passe="admin", client=None):
        return (client or self.client).post(
            "/login", data={"username": identifiant, "password": mot_de_passe}
        )


class TestConnexion(BaseAuth):
    def test_tout_est_protege(self):
        reponse = self.client.get("/")
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(reponse.headers["Location"].endswith("/login"))
        for url in ("/api/summary", "/api/hourly", "/api/daily", "/api/recent", "/api/status", "/export.csv"):
            with self.subTest(url):
                reponse = self.client.get(url)
                self.assertEqual(reponse.status_code, 401)
                self.assertIn("error", reponse.get_json())

    def test_page_de_connexion_et_fichiers_statiques_publics(self):
        reponse = self.client.get("/login")
        self.assertEqual(reponse.status_code, 200)
        html = reponse.get_data(as_text=True)
        self.assertIn('type="password"', html)
        self.assertIn('autocomplete="current-password"', html)
        reponse = self.client.get("/static/style.css")
        self.assertEqual(reponse.status_code, 200)
        reponse.close()

    def test_connexion_reussie(self):
        reponse = self.connecter()
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(reponse.headers["Location"], "/")
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/api/summary").status_code, 200)
        self.assertEqual(self.client.get("/export.csv").status_code, 200)
        # déjà connecté : la page de connexion renvoie à l'accueil
        self.assertEqual(self.client.get("/login").status_code, 302)

    def test_cookie_de_session_protege(self):
        cookie = self.connecter().headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Lax", cookie)

    def test_mauvais_identifiants(self):
        for identifiant, mot_de_passe in (
            ("admin", "faux"),
            ("autre", "admin"),
            ("", ""),
            ("admin", "admin "),
            ("ADMIN", "admin"),
        ):
            with self.subTest((identifiant, mot_de_passe)):
                reponse = self.connecter(identifiant, mot_de_passe)
                self.assertEqual(reponse.status_code, 401)
                self.assertIn("incorrect", reponse.get_data(as_text=True))
                self.assertEqual(self.client.get("/api/summary").status_code, 401)

    def test_caracteres_accentues_sans_erreur(self):
        self.assertEqual(self.connecter("é", "àç€").status_code, 401)  # pas de 500

    def test_identifiants_personnalises(self):
        app = create_app(
            db_path=self.db, login_required=True, credentials=("alice", "s€cret"),
            now=lambda: MAINTENANT,
        )
        client = app.test_client()
        self.assertEqual(self.connecter("admin", "admin", client).status_code, 401)
        self.assertEqual(self.connecter("alice", "s€cret", client).status_code, 302)

    def test_pas_de_redirection_vers_une_adresse_externe(self):
        reponse = self.client.post(
            "/login?next=http://exemple.invalid/", data={"username": "admin", "password": "admin"}
        )
        self.assertEqual(reponse.headers["Location"], "/")

    def test_deconnexion(self):
        self.connecter()
        self.assertEqual(self.client.get("/logout").status_code, 405)  # POST uniquement
        reponse = self.client.post("/logout")
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(reponse.headers["Location"].endswith("/login"))
        self.assertEqual(self.client.get("/api/summary").status_code, 401)

    def test_bouton_de_deconnexion_dans_la_page(self):
        self.connecter()
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn("Se déconnecter", html)
        self.assertIn("Connecté : admin", html)

    def test_connexion_desactivee(self):
        app = create_app(db_path=self.db, login_required=False, now=lambda: MAINTENANT)
        client = app.test_client()
        self.assertEqual(client.get("/").status_code, 200)
        self.assertNotIn("Se déconnecter", client.get("/").get_data(as_text=True))
        self.assertEqual(client.get("/login").status_code, 302)

    def test_les_donnees_ne_sont_pas_modifiables(self):
        self.connecter()
        for url in ("/api/summary", "/api/status", "/export.csv"):
            with self.subTest(url):
                self.assertEqual(self.client.post(url).status_code, 405)


class TestAntiForceBrute(BaseAuth):
    def setUp(self):
        super().setUp()
        self.temps = [1000.0]
        original = app_module._monotonic
        app_module._monotonic = lambda: self.temps[0]
        self.addCleanup(setattr, app_module, "_monotonic", original)

    def test_blocage_apres_cinq_echecs_puis_deblocage(self):
        for _ in range(5):
            self.assertEqual(self.connecter("admin", "faux").status_code, 401)
        # même le bon mot de passe est refusé pendant le blocage
        reponse = self.connecter()
        self.assertEqual(reponse.status_code, 429)
        self.assertIn("Trop de tentatives", reponse.get_data(as_text=True))
        self.assertEqual(self.client.get("/api/summary").status_code, 401)
        # une minute plus tard, la connexion est de nouveau possible
        self.temps[0] += app_module.LOGIN_LOCK_SECONDS + 1
        self.assertEqual(self.connecter().status_code, 302)

    def test_quatre_echecs_ne_bloquent_pas(self):
        for _ in range(4):
            self.connecter("admin", "faux")
        self.assertEqual(self.connecter().status_code, 302)


class TestEtatSysteme(BaseAuth):
    def setUp(self):
        super().setUp()
        self.connecter()
        self.fichier = self.app.config["STATUS_FILE"]

    def test_faux_etat_lisible_par_le_tableau_de_bord(self):
        etat = fake_status.build_status(now=MAINTENANT)
        self.assertEqual(etat["last_frame_at"], "2026-12-14T15:00:00")
        self.assertTrue(3.5 <= etat["fps"] <= 5.5)
        self.assertTrue(55 <= etat["temperature_c"] <= 68)
        fake_status.write_status(self.fichier, etat)
        self.assertEqual(read_system_status(self.fichier), etat)
        donnees = self.client.get("/api/status").get_json()
        self.assertEqual(donnees["system"], etat)

    def test_retard_de_la_derniere_image(self):
        etat = fake_status.build_status(now=MAINTENANT, delay_s=300)
        self.assertEqual(etat["last_frame_at"], "2026-12-14T14:55:00")

    def test_ecriture_atomique_sans_fichier_temporaire_restant(self):
        fake_status.write_status(self.fichier, fake_status.build_status(now=MAINTENANT))
        fake_status.write_status(self.fichier, fake_status.build_status(now=MAINTENANT))
        restes = [f for f in os.listdir(os.path.dirname(self.fichier)) if f.endswith(".tmp")]
        self.assertEqual(restes, [])
        with open(self.fichier, encoding="utf-8") as f:
            json.load(f)  # JSON valide

    def test_fichier_absent_ou_invalide(self):
        self.assertIsNone(self.client.get("/api/status").get_json()["system"])
        with open(self.fichier, "w", encoding="utf-8") as f:
            f.write("{pas du json")
        self.assertIsNone(self.client.get("/api/status").get_json()["system"])


class TestHorloge(BaseAuth):
    def test_epoch_du_serveur_dans_l_etat(self):
        self.connecter()
        donnees = self.client.get("/api/status").get_json()
        self.assertEqual(donnees["server_epoch"], int(MAINTENANT.timestamp()))
        self.assertEqual(donnees["now"], "2026-12-14T15:00:00")

    def test_dernier_passage_conserve_son_horodatage(self):
        # le tableau de bord compare ce passage à l'heure du serveur côté navigateur
        self.connecter()
        futur = "2026-12-14T18:00:00"
        database.add_event(
            Event(make_event_id(futur, 1), futur, "cam01", 1, "helmet", 0.9, 10), db_path=self.db
        )
        donnees = self.client.get("/api/status").get_json()
        self.assertEqual(donnees["last_event"]["timestamp"], futur)
        self.assertEqual(donnees["now"], "2026-12-14T15:00:00")


if __name__ == "__main__":
    unittest.main()
