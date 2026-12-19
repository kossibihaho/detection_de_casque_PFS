# Suivi des motards d'une image à l'autre
from edge.detector import to_detections


class Tracker:
    """Attribue un identifiant stable à chaque objet détecté, d'une image à l'autre."""

    def __init__(self, detector, tracker_config="bytetrack.yaml", conf=None):
        self.detector = detector
        self.tracker_config = tracker_config
        # Seuil des détections données au tracker (par défaut celui du détecteur)
        self.conf = conf if conf is not None else detector.conf

    def update(self, frame):
        result = self.detector.model.track(
            frame,
            persist=True,
            tracker=self.tracker_config,
            conf=self.conf,
            imgsz=self.detector.imgsz,
            classes=self.detector.classes,
            verbose=False,
        )[0]
        return [d for d in to_detections(result) if "track_id" in d]
