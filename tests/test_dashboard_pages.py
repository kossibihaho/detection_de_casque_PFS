"""Tests de la page Web, de l'export CSV et du fonctionnement hors-ligne.

Lancer depuis la racine du projet :
    python -m unittest tests.test_dashboard_pages -v
"""

import csv
import io
import os
import re
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

try:
    import flask  # noqa: F401
except ImportError:
    raise unittest.SkipTest("Flask n'est pas installé (pip install -r requirements.txt)")

from dashboard.app import CSV_COLUMNS, create_app
from common.events import Event, make_event_id
from dashboard.fake_events import generate_events
from edge import database

MAINTENANT = datetime(2026, 12, 14, 15, 0, 0)
DOSSIER_DASHBOARD = Path(__file__).resolve().parent.parent / "dashboard"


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


class BasePages(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        self.db = os.path.join(self.dossier.name, "events.db")
        self.app = create_app(
            db_path=self.db,
            now=lambda: MAINTENANT,
            status_file=os.path.join(self.dossier.name, "status.json"),
            login_required=False,  # la connexion est testée dans tests/test_dashboard_auth.py
        )
        self.client = self.app.test_client()

    def ajouter(self, *evenements):
        for e in evenements:
            database.add_event(e, db_path=self.db)

    def lire_csv(self, url):
        reponse = self.client.get(url)
        self.assertEqual(reponse.status_code, 200)
        texte = reponse.data.decode("utf-8-sig")
        return reponse, list(csv.reader(io.StringIO(texte)))


class TestPage(BasePages):
    def test_page_d_accueil(self):
        reponse = self.client.get("/")
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("text/html", reponse.content_type)
        html = reponse.get_data(as_text=True)
        self.assertIn('lang="fr"', html)
        self.assertIn("Port du casque", html)
        self.assertIn('name="viewport"', html)  # affichage adapté au téléphone

    def test_fichiers_statiques_servis(self):
        for chemin in ("/static/style.css", "/static/dashboard.js"):
            with self.subTest(chemin):
                reponse = self.client.get(chemin)
                self.assertEqual(reponse.status_code, 200)
                reponse.close()

    def test_entetes_de_securite(self):
        reponse = self.client.get("/")
        csp = reponse.headers["Content-Security-Policy"]
        self.assertIn("default-src 'self'", csp)
        self.assertEqual(reponse.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(self.client.get("/api/summary").headers["Cache-Control"], "no-store")


class TestHorsLigne(unittest.TestCase):
    """Aucune ressource externe : le tableau de bord doit marcher sans Internet."""

    def fichiers(self):
        # static/vendor contient Chart.js (bibliothèque tierce, embarquée telle quelle) :
        # son code n'est pas analysé ici, mais sa présence locale est vérifiée plus bas
        vendor = DOSSIER_DASHBOARD / "static" / "vendor"
        for sous_dossier in ("templates", "static"):
            for chemin in (DOSSIER_DASHBOARD / sous_dossier).rglob("*"):
                if vendor in chemin.parents:
                    continue
                if chemin.suffix in (".html", ".css", ".js"):
                    yield chemin

    def test_chartjs_embarque_en_local(self):
        vendor = DOSSIER_DASHBOARD / "static" / "vendor"
        lib = vendor / "chart.umd.js"
        self.assertTrue(lib.is_file(), "static/vendor/chart.umd.js manquant")
        self.assertGreater(lib.stat().st_size, 100_000)
        self.assertIn("Chart.js v4", lib.read_text(encoding="utf-8")[:300])
        licence = vendor / "LICENSE-chartjs.md"
        self.assertTrue(licence.is_file(), "licence de Chart.js manquante")
        self.assertIn("MIT", licence.read_text(encoding="utf-8")[:100])

    def test_page_de_connexion_utilise_des_images_locales(self):
        with tempfile.TemporaryDirectory() as dossier:
            app = create_app(db_path=os.path.join(dossier, "t.db"), now=lambda: MAINTENANT)
            client = app.test_client()
            with client.get("/login") as reponse:
                html = reponse.get_data(as_text=True)
            for fichier in ("img/logo-greenuca.svg", "img/logo-ensa.png", "login.js"):
                self.assertIn("/static/" + fichier, html)
                with client.get("/static/" + fichier) as r:
                    self.assertEqual(r.status_code, 200, fichier)
        self.assertTrue((DOSSIER_DASHBOARD / "static" / "img" / "fond-ensa.jpg").is_file())

    def test_page_charge_chartjs_avant_le_script(self):
        with tempfile.TemporaryDirectory() as dossier:
            app = create_app(db_path=os.path.join(dossier, "t.db"), now=lambda: MAINTENANT,
                             login_required=False)
            html = app.test_client().get("/").get_data(as_text=True)
            self.assertIn("/static/vendor/chart.umd.js", html)
            self.assertLess(html.index("vendor/chart.umd.js"), html.index("dashboard.js"))
            with app.test_client().get("/static/vendor/chart.umd.js") as reponse:
                self.assertEqual(reponse.status_code, 200)

    def test_aucune_url_externe(self):
        trouves = []
        for chemin in self.fichiers():
            texte = chemin.read_text(encoding="utf-8")
            for url in re.findall(r"""(?:https?:)?//[^\s"')]+""", texte):
                # les espaces de noms XML du SVG ne sont pas des téléchargements
                if "www.w3.org" in url:
                    continue
                trouves.append(f"{chemin.name}: {url}")
        self.assertEqual(trouves, [], "ressources externes trouvées")

    def test_aucun_import_css_ni_police_distante(self):
        for chemin in self.fichiers():
            texte = chemin.read_text(encoding="utf-8")
            with self.subTest(chemin.name):
                self.assertNotIn("@import", texte)
                self.assertNotIn("@font-face", texte)
                self.assertNotIn("googleapis", texte)

    def test_pas_de_innerhtml(self):
        # tout texte venant de l'API doit passer par textContent
        js = (DOSSIER_DASHBOARD / "static" / "dashboard.js").read_text(encoding="utf-8")
        self.assertNotIn("innerHTML", js)
        self.assertNotIn("insertAdjacentHTML", js)


class TestExportCSV(BasePages):
    def test_base_vide_en_tete_seulement(self):
        _, lignes = self.lire_csv("/export.csv")
        self.assertEqual(lignes, [list(CSV_COLUMNS)])

    def test_contenu_identique_a_la_base(self):
        evenements = generate_events(5, 40, end=MAINTENANT)
        self.ajouter(*evenements)
        _, lignes = self.lire_csv("/export.csv")
        self.assertEqual(lignes[0], list(CSV_COLUMNS))
        corps = lignes[1:]
        self.assertEqual(len(corps), len(evenements))
        # ordre chronologique, et valeurs identiques à celles de la base
        self.assertEqual([l[1] for l in corps], sorted(l[1] for l in corps))
        relus = {e.event_id: e for e in database.get_events(db_path=self.db)}
        for ligne in corps:
            e = relus[ligne[0]]
            self.assertEqual(ligne[1:5], [e.timestamp, e.camera_id, str(e.track_id), e.status])
            self.assertAlmostEqual(float(ligne[5]), e.confidence)
            self.assertEqual(int(ligne[6]), e.frames_observed)

    def test_entetes_http(self):
        reponse = self.client.get("/export.csv")
        self.assertIn("text/csv", reponse.content_type)
        self.assertIn("attachment", reponse.headers["Content-Disposition"])
        self.assertIn("passages_tout.csv", reponse.headers["Content-Disposition"])
        self.assertTrue(reponse.data.startswith(b"\xef\xbb\xbf"))  # BOM UTF-8

    def test_periode_fin_incluse(self):
        self.ajouter(
            evt("2026-12-13T10:00:00", "helmet", 1),
            evt("2026-12-14T23:59:59", "no_helmet", 2),
            evt("2026-12-15T00:00:00", "helmet", 3),
        )
        reponse, lignes = self.lire_csv("/export.csv?debut=2026-12-14&fin=2026-12-14")
        self.assertEqual([l[1] for l in lignes[1:]], ["2026-12-14T23:59:59"])
        self.assertIn("passages_2026-12-14_2026-12-14.csv", reponse.headers["Content-Disposition"])

    def test_separateur_point_virgule(self):
        self.ajouter(evt("2026-12-14T10:00:00", "helmet", 1))
        _, lignes = self.lire_csv("/export.csv?sep=semicolon")
        self.assertEqual(len(lignes), 2)  # lu avec la virgule : une seule colonne par ligne
        texte = self.client.get("/export.csv?sep=semicolon").data.decode("utf-8-sig")
        self.assertIn(";", texte.splitlines()[0])

    def test_dates_invalides(self):
        for url in ("/export.csv?debut=hier", "/export.csv?debut=2026-12-15&fin=2026-12-14"):
            with self.subTest(url):
                self.assertEqual(self.client.get(url).status_code, 400)

    def test_formules_neutralisees(self):
        self.ajouter(evt("2026-12-14T10:00:00", "helmet", 1, camera_id="=CMD()"))
        _, lignes = self.lire_csv("/export.csv")
        self.assertEqual(lignes[1][2], "'=CMD()")


if __name__ == "__main__":
    unittest.main()
