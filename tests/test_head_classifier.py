# Tests de la deuxième étape (classifieur de tête) et du vote pondéré, sans modèle réel
import numpy as np
import pytest

from edge.counter import PassageCounter
from edge.head_classifier import HeadClassifier, head_box


def test_head_box_carre_en_haut_de_la_boite():
    x1, y1, x2, y2 = head_box((100, 200, 160, 300), 1280, 720)
    assert y2 - y1 == pytest.approx(40, abs=1)          # 40 % de 100 px
    assert x2 - x1 == pytest.approx(40, abs=1)
    assert y1 == 195                                     # 5 % au-dessus de la boîte


def test_head_box_reste_dans_l_image():
    assert head_box((0, 0, 20, 100), 1280, 720)[:2] == (0, 0)


class FauxClassifieur(HeadClassifier):
    """Même logique que HeadClassifier, avec des probabilités imposées."""
    def __init__(self, probas, **kw):
        self.probas = iter(probas)
        self.imgsz, self.part = 128, 0.40
        self.min_prob, self.min_head_px = kw.get("min_prob", 0.7), kw.get("min_head_px", 0)
        self.helmet_class, self.no_helmet_class, self.unknown_class = "DHelmet", "DNoHelmet", "undefined"

    def probabilities(self, crop):
        return next(self.probas)


def personne(classe, conf=0.9, box=(100, 100, 160, 300)):
    return {"class_name": classe, "confidence": conf, "box": box, "track_id": 1}


def test_relabel_remplace_la_classe_du_detecteur():
    frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    dets = [personne("DHelmet"), personne("undefined"), personne("motorbike")]
    FauxClassifieur([(0.1, 0.9), (0.95, 0.05)]).relabel(frame, dets, {"DHelmet", "DNoHelmet", "undefined"})
    assert dets[0]["class_name"] == "DNoHelmet" and dets[0]["det_confidence"] == 0.9
    assert dets[1]["class_name"] == "DHelmet"
    assert dets[2]["class_name"] == "motorbike"          # les motos ne passent pas par le classifieur


def test_tete_douteuse_ou_trop_petite_ne_vote_pas():
    frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    dets = [personne("DHelmet"), personne("DHelmet", box=(0, 0, 10, 20))]
    FauxClassifieur([(0.55, 0.45)], min_head_px=10).relabel(frame, dets, {"DHelmet"})
    assert dets[0]["class_name"] == "undefined"          # 0,55 < min_prob
    assert dets[1]["class_name"] == "undefined"          # tête de 8 px < 10 px


def test_vote_pondere_par_confiance_et_surface():
    c = PassageCounter(((500, 0), (500, 720)), "motorbike", "DHelmet", "DNoHelmet",
                       decision_threshold=0.6, min_classified_seconds=0.0, vote_weighting="conf_area")
    moto = lambda x: {"class_name": "motorbike", "confidence": 0.9, "box": (x, 200, x + 100, 400), "track_id": 7}
    # deux petites boîtes « sans casque », une grande boîte « casque » : la grande l'emporte
    grand = {"class_name": "DHelmet", "confidence": 0.9, "box": (0, 100, 100, 400)}
    petit = lambda x: {"class_name": "DNoHelmet", "confidence": 0.9, "box": (x + 20, 150, x + 60, 250)}
    c.update([moto(300), dict(petit(300))], 0.0)
    c.update([moto(350), dict(petit(350))], 0.4)
    c.update([moto(380), dict(grand, box=(380, 100, 480, 400))], 0.8)
    passage = c.update([moto(520), dict(grand, box=(520, 100, 620, 400))], 1.2)[0]
    assert passage["status"] == "helmet"


def test_ponderation_inconnue_refusee():
    with pytest.raises(ValueError):
        PassageCounter(((0, 0), (0, 1)), "m", "h", "n", vote_weighting="autre")
