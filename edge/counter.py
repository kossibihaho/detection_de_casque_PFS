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
    """Compte chaque deux-roues une seule fois et décide s'il porte un casque.

    Règle de décision du contrat commun (section « Modèle livré et règle de décision ») :
    un vote par image classée, au moins min_classified_seconds de présence classée,
    au moins decision_threshold de votes d'un côté pour trancher, sinon « uncertain ».
    Avec vote_weighting="conf_area" (cahier des charges, §9), chaque vote pèse
    confiance x surface de la boîte du conducteur au lieu de 1.
    """

    def __init__(self, line, moto_class, helmet_class, no_helmet_class,
                 decision_threshold=0.7, min_classified_seconds=0.8,
                 min_overlap=0.3, max_lost_seconds=5.0, min_vote_confidence=0.0,
                 vote_weighting="none"):
        self.line = line
        self.moto_class = moto_class
        self.helmet_class = helmet_class
        self.no_helmet_class = no_helmet_class
        self.decision_threshold = decision_threshold
        self.min_classified_seconds = min_classified_seconds
        self.min_overlap = min_overlap
        self.max_lost_seconds = max_lost_seconds
        self.min_vote_confidence = min_vote_confidence
        if vote_weighting not in ("none", "conf_area"):
            raise ValueError(f"vote_weighting inconnu : {vote_weighting}")
        self.vote_weighting = vote_weighting
        self.tracks = {}
        self.counted = set()
        # Fonction appelée à chaque vote (track_id, conducteur, t) : sert à l'évaluation, None en temps normal
        self.vote_listener = None

    @property
    def total(self):
        return len(self.counted)

    def update(self, detections, t):
        """Traite les détections suivies d'une image prise à l'instant t (en secondes).
        Renvoie la liste des passages validés sur cette image."""
        motos = [d for d in detections if d["class_name"] == self.moto_class]
        drivers = [d for d in detections
                   if d["class_name"] in (self.helmet_class, self.no_helmet_class)
                   and d.get("det_confidence", d["confidence"]) >= self.min_vote_confidence]

        for moto in motos:
            track = self.tracks.setdefault(moto["track_id"], {
                "last_point": None, "frames": 0, "last_seen": t,
                "helmet": 0, "no_helmet": 0,
                "first_vote": None, "last_vote": None,
            })
            track["frames"] += 1
            track["last_seen"] = t

        self._add_votes(motos, drivers, t)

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

        self._forget_lost_tracks(t)
        return passages

    def _add_votes(self, motos, drivers, t):
        """Rattache chaque conducteur à la moto qu'il recouvre le plus : une image = un vote."""
        voted = set()
        # le conducteur le plus sûr pour le détecteur vote ; un passager éventuel est ignoré
        for driver in sorted(drivers, key=lambda d: d.get("det_confidence", d["confidence"]), reverse=True):
            best_moto, best_overlap = None, self.min_overlap
            for moto in motos:
                overlap = overlap_ratio(driver["box"], moto["box"])
                if overlap >= best_overlap:
                    best_moto, best_overlap = moto, overlap
            if best_moto is None or best_moto["track_id"] in voted:
                continue
            voted.add(best_moto["track_id"])
            track = self.tracks[best_moto["track_id"]]
            key = "helmet" if driver["class_name"] == self.helmet_class else "no_helmet"
            track[key] += self._weight(driver)
            if self.vote_listener is not None:
                self.vote_listener(best_moto["track_id"], driver, t)
            if track["first_vote"] is None:
                track["first_vote"] = t
            track["last_vote"] = t

    def _weight(self, driver):
        """Poids d'un vote : 1, ou confiance x surface de la boîte (§9 du cahier des charges)."""
        if self.vote_weighting == "none":
            return 1
        x1, y1, x2, y2 = driver["box"]
        return driver["confidence"] * max(0, x2 - x1) * max(0, y2 - y1)

    def _decide(self, track_id):
        """Décision finale sur l'ensemble des images où la moto a été vue."""
        track = self.tracks[track_id]
        votes = track["helmet"] + track["no_helmet"]
        presence = 0.0
        if track["first_vote"] is not None:
            presence = track["last_vote"] - track["first_vote"]

        if votes == 0 or presence < self.min_classified_seconds:
            status, confidence = "uncertain", 0.0
        else:
            share_no_helmet = track["no_helmet"] / votes
            share_helmet = track["helmet"] / votes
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

    def _forget_lost_tracks(self, t):
        """Oublie les motos qui ne sont plus vues depuis longtemps, pour limiter la mémoire."""
        limit = t - self.max_lost_seconds
        for track_id in [k for k, track in self.tracks.items() if track["last_seen"] < limit]:
            del self.tracks[track_id]
