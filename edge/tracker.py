# Suivi des motards d'une image à l'autre
from edge.detector import to_detections


class Tracker:
    """Suivi ByteTrack (Ultralytics) : associe les boîtes d'une image à l'autre par recouvrement."""

    def __init__(self, detector, tracker_config="bytetrack.yaml", conf=None):
        self.detector = detector
        self.tracker_config = tracker_config
        # Seuil des détections données au tracker (par défaut celui du détecteur)
        self.conf = conf if conf is not None else detector.conf

    def update(self, frame, t=None):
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


def center(box):
    """Centre (x, y) d'une boîte (x1, y1, x2, y2)."""
    return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2


class DistanceTracker:
    """Suivi par distance entre centres, adapté aux cadences basses (Raspberry Pi).

    Règle du suivi utilisée par le membre 1 pour son évaluation : une boîte est la suite
    d'une piste si son centre est à moins de max_speed hauteurs de boîte par seconde de la
    position prévue, et si le rapport des hauteurs reste sous max_height_ratio. Une piste
    non revue pendant plus de max_gap secondes est abandonnée.

    À cadence élevée, l'écart toléré ne descend jamais sous min_distance hauteurs de boîte :
    sans ce plancher, le simple tremblement des boîtes d'une image à l'autre couperait les pistes.
    La vitesse est lissée pour la même raison.
    """

    def __init__(self, detector, max_speed=2.5, max_height_ratio=1.5, max_gap=0.8,
                 min_distance=0.5, smoothing=0.5):
        self.detector = detector
        self.max_speed = max_speed
        self.min_distance = min_distance
        self.smoothing = smoothing
        self.max_height_ratio = max_height_ratio
        self.max_gap = max_gap
        self.tracks = {}
        self.next_id = 1

    def update(self, frame, t):
        detections = self.detector.detect(frame)
        self.match(detections, t)
        return detections

    def match(self, detections, t):
        """Donne un track_id à chaque détection (séparément pour chaque classe)."""
        for track_id in [k for k, tr in self.tracks.items() if t - tr["t"] > self.max_gap]:
            del self.tracks[track_id]

        candidates = []
        for i, det in enumerate(detections):
            cx, cy = center(det["box"])
            height = max(1, det["box"][3] - det["box"][1])
            for track_id, tr in self.tracks.items():
                if tr["class_name"] != det["class_name"]:
                    continue
                dt = t - tr["t"]
                if dt <= 0:
                    continue
                ratio = max(height, tr["h"]) / min(height, tr["h"])
                if ratio > self.max_height_ratio:
                    continue
                px, py = tr["cx"] + tr["vx"] * dt, tr["cy"] + tr["vy"] * dt
                distance = ((cx - px) ** 2 + (cy - py) ** 2) ** 0.5
                limit = max(self.max_speed * dt, self.min_distance) * max(height, tr["h"])
                if distance <= limit:
                    candidates.append((distance / limit, i, track_id))

        used_detections, used_tracks = set(), set()
        for _, i, track_id in sorted(candidates):
            if i in used_detections or track_id in used_tracks:
                continue
            used_detections.add(i)
            used_tracks.add(track_id)
            self._move(track_id, detections[i], t)
            detections[i]["track_id"] = track_id

        for i, det in enumerate(detections):
            if i not in used_detections:
                det["track_id"] = self.next_id
                self._create(self.next_id, det, t)
                self.next_id += 1
        return detections

    def _create(self, track_id, det, t):
        cx, cy = center(det["box"])
        self.tracks[track_id] = {"class_name": det["class_name"], "cx": cx, "cy": cy,
                                 "vx": 0.0, "vy": 0.0, "h": max(1, det["box"][3] - det["box"][1]),
                                 "t": t}

    def _move(self, track_id, det, t):
        tr = self.tracks[track_id]
        cx, cy = center(det["box"])
        dt = t - tr["t"]
        a = self.smoothing  # vitesse lissée : moyenne entre l'ancienne et la nouvelle mesure
        tr["vx"] = a * tr["vx"] + (1 - a) * (cx - tr["cx"]) / dt
        tr["vy"] = a * tr["vy"] + (1 - a) * (cy - tr["cy"]) / dt
        tr["cx"], tr["cy"], tr["t"] = cx, cy, t
        tr["h"] = max(1, det["box"][3] - det["box"][1])
