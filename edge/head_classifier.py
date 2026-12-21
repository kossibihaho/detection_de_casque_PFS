# Deuxième étape : classifieur casque / sans casque sur la tête du conducteur
from ultralytics import YOLO


def head_box(box, width, height, part=0.40):
    """Carré de la tête en haut de la boîte conducteur (côté = part x hauteur), en pixels."""
    x1, y1, x2, y2 = box
    h = y2 - y1
    side = part * h
    cx = (x1 + x2) / 2
    top = y1 - 0.05 * h
    return (int(max(0, cx - side / 2)), int(max(0, top)),
            int(min(width, cx + side / 2)), int(min(height, top + side)))


class HeadClassifier:
    """Remplace la classe casque / sans casque du détecteur par la décision du classifieur de tête.

    Le détecteur ne sert plus qu'à trouver les personnes ; chaque tête est découpée dans
    l'image en pleine résolution et classée. Une tête trop petite ou peu sûre ne vote pas.
    """

    def __init__(self, model_path, imgsz=96, part=0.40, min_prob=0.5, min_head_px=0,
                 helmet_class="DHelmet", no_helmet_class="DNoHelmet", unknown_class="undefined"):
        self.model = YOLO(model_path, task="classify")
        self.imgsz = imgsz
        self.part = part
        self.min_prob = min_prob
        self.min_head_px = min_head_px
        self.helmet_class = helmet_class
        self.no_helmet_class = no_helmet_class
        self.unknown_class = unknown_class
        names = {n: i for i, n in self.model.names.items()}
        self.i_helmet, self.i_no_helmet = names["casque"], names["sans_casque"]

    def probabilities(self, crop):
        """(p_casque, p_sans_casque) pour une tête (tableau BGR)."""
        probs = self.model.predict(crop, imgsz=self.imgsz, verbose=False)[0].probs.data
        return float(probs[self.i_helmet]), float(probs[self.i_no_helmet])

    def relabel(self, frame, detections, person_classes):
        """Modifie sur place les détections de personnes : class_name et confidence viennent de la tête.
        La confiance du détecteur est gardée dans det_confidence."""
        height, width = frame.shape[:2]
        for det in detections:
            if det["class_name"] not in person_classes:
                continue
            det["det_confidence"] = det["confidence"]
            x1, y1, x2, y2 = head_box(det["box"], width, height, self.part)
            if y2 - y1 < self.min_head_px or x2 <= x1 or y2 <= y1:
                det["class_name"], det["confidence"] = self.unknown_class, 0.0   # tête trop petite
                continue
            p_helmet, p_no_helmet = self.probabilities(frame[y1:y2, x1:x2])
            p = max(p_helmet, p_no_helmet)
            if p < self.min_prob:
                det["class_name"] = self.unknown_class                           # tête douteuse
            else:
                det["class_name"] = self.no_helmet_class if p_no_helmet >= p_helmet else self.helmet_class
            det["confidence"] = p
        return detections
