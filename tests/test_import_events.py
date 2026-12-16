"""Tests de l'import des événements de la partie 2 (data/events.jsonl) dans SQLite.

Lancer depuis la racine du projet :
    python -m unittest tests.test_import_events -v
"""

import json
import os
import tempfile
import unittest

from common.events import make_event
from dashboard import import_events
from edge import database


def ligne(track_id, status="helmet", confidence=0.8, when=None):
    from datetime import datetime

    passage = {"track_id": track_id, "status": status,
               "confidence": confidence, "frames_observed": 6}
    evenement = make_event(passage, "cam01", when or datetime(2026, 12, 14, 9, 30, track_id % 60))
    return json.dumps(evenement, ensure_ascii=False) + "\n"


class TestImportEvenements(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        self.source = os.path.join(self.dossier.name, "events.jsonl")
        self.base = os.path.join(self.dossier.name, "events.db")
        database.init_db(self.base)

    def ecrire(self, texte, mode="w"):
        with open(self.source, mode, encoding="utf-8") as f:
            f.write(texte)

    def test_importe_les_evenements_de_la_partie_2(self):
        self.ecrire(ligne(1) + ligne(2, "no_helmet") + ligne(3, "uncertain", 0.0))
        bilan, _ = import_events.importer(self.source, self.base)
        self.assertEqual((bilan.ajoutes, bilan.doublons, bilan.invalides), (3, 0, 0))
        resume = database.stats_summary(db_path=self.base)
        self.assertEqual((resume["total"], resume["helmet"], resume["no_helmet"],
                          resume["uncertain"]), (3, 1, 1, 1))

    def test_relancer_n_ajoute_pas_de_doublons(self):
        self.ecrire(ligne(1) + ligne(2))
        import_events.importer(self.source, self.base)
        bilan, _ = import_events.importer(self.source, self.base)
        self.assertEqual((bilan.ajoutes, bilan.doublons), (0, 2))
        self.assertEqual(database.count_events(db_path=self.base), 2)

    def test_les_lignes_invalides_sont_ignorees(self):
        self.ecrire(
            ligne(1)
            + "ceci n'est pas du json\n"
            + '{"event_id": "x"}\n'
            + json.dumps({"event_id": "a", "timestamp": "2026-12-14T09:00:00", "camera_id": "c",
                          "track_id": 1, "status": "casque", "confidence": 0.5,
                          "frames_observed": 3}) + "\n"
            + "\n"
            + ligne(2)
        )
        bilan, _ = import_events.importer(self.source, self.base)
        self.assertEqual((bilan.ajoutes, bilan.invalides), (2, 3))

    def test_suivi_reprend_ou_il_s_est_arrete(self):
        self.ecrire(ligne(1))
        bilan, position = import_events.importer(self.source, self.base, 0, fin_complete=False)
        self.assertEqual(bilan.ajoutes, 1)
        self.ecrire(ligne(2) + ligne(3), mode="a")
        bilan, position = import_events.importer(self.source, self.base, position, fin_complete=False)
        self.assertEqual(bilan.ajoutes, 2)
        self.assertEqual(position, os.path.getsize(self.source))

    def test_ligne_en_cours_d_ecriture_attend_la_suite(self):
        complete = ligne(1)
        partielle = ligne(2)
        self.ecrire(complete + partielle[:25])
        bilan, position = import_events.importer(self.source, self.base, 0, fin_complete=False)
        self.assertEqual(bilan.ajoutes, 1)
        self.assertEqual(position, len(complete.encode()))
        self.ecrire(partielle[25:], mode="a")
        bilan, _ = import_events.importer(self.source, self.base, position, fin_complete=False)
        self.assertEqual(bilan.ajoutes, 1)
        self.assertEqual(database.count_events(db_path=self.base), 2)

    def test_fichier_vide_puis_remplace_reprend_du_debut(self):
        self.ecrire(ligne(1) + ligne(2))
        _, position = import_events.importer(self.source, self.base, 0, fin_complete=False)
        self.ecrire(ligne(5))  # fichier remplacé, plus court que la position précédente
        bilan, _ = import_events.importer(self.source, self.base, position, fin_complete=False)
        self.assertEqual(bilan.ajoutes, 1)

    def test_derniere_ligne_sans_retour_a_la_ligne_lue_a_l_import_simple(self):
        self.ecrire(ligne(1).rstrip("\n"))
        bilan, _ = import_events.importer(self.source, self.base)
        self.assertEqual(bilan.ajoutes, 1)

    def test_commande_avec_fichier_absent(self):
        code = import_events.main(["--source", os.path.join(self.dossier.name, "absent.jsonl"),
                                   "--base", self.base])
        self.assertEqual(code, 1)

    def test_commande_importe_et_se_termine(self):
        self.ecrire(ligne(1) + ligne(2))
        self.assertEqual(import_events.main(["--source", self.source, "--base", self.base]), 0)
        self.assertEqual(database.count_events(db_path=self.base), 2)


if __name__ == "__main__":
    unittest.main()
