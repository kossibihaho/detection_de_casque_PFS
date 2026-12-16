# Comptage sans doublon et décision avec / sans / incertain


def orientation(a, b, c):
    """Signe du produit vectoriel AB x AC : positif, négatif ou nul selon le côté de c."""
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def segments_intersect(p1, p2, q1, q2):
    """Vrai si le déplacement [p1, p2] traverse le segment de comptage [q1, q2]."""
    return (orientation(q1, q2, p1) * orientation(q1, q2, p2) < 0
            and orientation(p1, p2, q1) * orientation(p1, p2, q2) < 0)


def overlap_ratio(inner, outer):
    """Part de la boîte inner contenue dans la boîte outer (entre 0 et 1)."""
    ix1, iy1 = max(inner[0], outer[0]), max(inner[1], outer[1])
    ix2, iy2 = min(inner[2], outer[2]), min(inner[3], outer[3])
    intersection = max(0, ix2 - ix1) * max(0, iy2 - iy1)
    area = (inner[2] - inner[0]) * (inner[3] - inner[1])
    return intersection / area if area > 0 else 0.0


class PassageCounter:
    """Compte chaque deux-roues une seule fois et décide s'il porte un casque."""

    def __init__(self, line, moto_class, helmet_class, no_helmet_class,
                 min_votes=3, decision_threshold=0.6, min_overlap=0.3,
                 max_lost_frames=150):
        self.line = line
        self.moto_class = moto_class
        self.helmet_class = helmet_class
        self.no_helmet_class = no_helmet_class
        self.min_votes = min_votes
        self.decision_threshold = decision_threshold
        self.min_overlap = min_overlap
        self.max_lost_frames = max_lost_frames
        self.tracks = {}
        self.counted = set()
        self.frame_idx = 0

    @property
    def total(self):
        return len(self.counted)

    def update(self, detections):
        """Traite les détections suivies d'une image.
        Renvoie la liste des passages validés sur cette image."""
        self.frame_idx += 1
        motos = [d for d in detections if d["class_name"] == self.moto_class]
        drivers = [d for d in detections
                   if d["class_name"] in (self.helmet_class, self.no_helmet_class)]

        for moto in motos:
            track = self.tracks.setdefault(moto["track_id"], {
                "last_point": None, "frames": 0, "last_seen": 0,
                "helmet": 0.0, "no_helmet": 0.0, "votes": 0,
            })
            track["frames"] += 1
            track["last_seen"] = self.frame_idx

        self._add_votes(motos, drivers)

        passages = []
        for moto in motos:
            track_id = moto["track_id"]
            track = self.tracks[track_id]
            x1, y1, x2, y2 = moto["box"]
            point = ((x1 + x2) / 2, y2)
            if orientation(self.line[0], self.line[1], point) == 0:
                continue
            previous = track["last_point"]
            track["last_point"] = point
            if previous is None or track_id in self.counted:
                continue
            if segments_intersect(previous, point, self.line[0], self.line[1]):
                self.counted.add(track_id)
                passages.append(self._decide(track_id))

        self._forget_lost_tracks()
        return passages

    def _add_votes(self, motos, drivers):
        """Rattache chaque conducteur à la moto qu'il recouvre le plus, et enregistre son vote."""
        for driver in drivers:
            best_moto, best_overlap = None, self.min_overlap
            for moto in motos:
                overlap = overlap_ratio(driver["box"], moto["box"])
                if overlap >= best_overlap:
                    best_moto, best_overlap = moto, overlap
            if best_moto is None:
                continue
            track = self.tracks[best_moto["track_id"]]
            key = "helmet" if driver["class_name"] == self.helmet_class else "no_helmet"
            track[key] += driver["confidence"]
            track["votes"] += 1

    def _decide(self, track_id):
        """Décision finale sur l'ensemble des images où la moto a été vue."""
        track = self.tracks[track_id]
        total = track["helmet"] + track["no_helmet"]
        if track["votes"] < self.min_votes or total == 0:
            status, confidence = "uncertain", 0.0
        else:
            share_no_helmet = track["no_helmet"] / total
            share_helmet = 1 - share_no_helmet
            if share_no_helmet >= self.decision_threshold:
                status, confidence = "no_helmet", share_no_helmet
            elif share_helmet >= self.decision_threshold:
                status, confidence = "helmet", share_helmet
            else:
                status, confidence = "uncertain", max(share_helmet, share_no_helmet)
        return {
            "track_id": track_id,
            "status": status,
            "confidence": round(confidence, 2),
            "frames_observed": track["frames"],
        }

    def _forget_lost_tracks(self):
        """Oublie les motos qui ne sont plus vues depuis longtemps, pour limiter la mémoire."""
        limit = self.frame_idx - self.max_lost_frames
        for track_id in [t for t, track in self.tracks.items() if track["last_seen"] < limit]:
            del self.tracks[track_id]
