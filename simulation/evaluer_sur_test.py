# Évaluation du pipeline edge/ sur les 15 vidéos de test annotées (une image toutes les 0,4 s)
# Usage : python -m simulation.evaluer_sur_test --config config/config.yaml --tracker distance
#
# Les vidéos de test n'ont pas de trait de comptage : on mesure donc ce qui produit les doublons
# et les erreurs, suivi par suivi. Un vrai passage = un conducteur annoté, relié d'une image
# à l'autre avec le suivi du membre 1 (model/evaluation/evaluer_passages.py).
import argparse
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import cv2

from common.config import load_config
from edge.counter import PassageCounter
from edge.detector import Detector
from edge.head_classifier import HeadClassifier
from edge.tracker import DistanceTracker, Tracker

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "model" / "evaluation"))
from evaluer_passages import etiquette_verite, iou, lire_verite, suivre, video_et_numero  # noqa: E402

INTERVALLE = 0.4   # secondes entre deux images de test
STATUTS = {"helmet": "casque", "no_helmet": "sans_casque", "uncertain": "incertain"}


def images_par_video(dossier):
    """{video: [(numero, chemin), ...]} triés dans l'ordre des images."""
    videos = defaultdict(list)
    for chemin in Path(dossier).glob("*.jpg"):
        video, numero = video_et_numero(str(chemin))
        videos[video].append((numero, chemin))
    return {v: sorted(images) for v, images in sorted(videos.items())}


def creer_suivi(cfg, nom):
    """Nouveau détecteur et nouveau suivi : aucune piste ne passe d'une vidéo à l'autre."""
    model_cfg, edge_cfg = cfg["model"], cfg["edge"]
    detector = Detector(model_cfg["path"], conf=model_cfg["conf"],
                        imgsz=model_cfg["imgsz"], class_names=model_cfg["classes"])
    if nom == "distance":
        return DistanceTracker(detector, max_speed=edge_cfg.get("max_speed", 2.5),
                               max_height_ratio=edge_cfg.get("max_height_ratio", 1.5),
                               max_gap=edge_cfg.get("max_gap", 0.8))
    return Tracker(detector, edge_cfg.get("tracker_config", "bytetrack.yaml"),
                   conf=edge_cfg.get("track_conf"))


def creer_classifieur(cfg):
    """Classifieur de tête, comme dans edge/main.py (None s'il est désactivé)."""
    head_cfg, edge_cfg = cfg.get("head_classifier", {}), cfg["edge"]
    if not head_cfg.get("enabled"):
        return None
    return HeadClassifier(head_cfg["path"], imgsz=head_cfg["imgsz"], part=head_cfg["part"],
                          min_prob=head_cfg["min_prob"], min_head_px=head_cfg["min_head_px"],
                          helmet_class=edge_cfg["helmet_class"],
                          no_helmet_class=edge_cfg["no_helmet_class"])


def creer_compteur(cfg):
    """Compteur réglé comme edge/main.py, avec un trait hors de l'image : seuls les votes servent."""
    model_cfg, edge_cfg = cfg["model"], cfg["edge"]
    return PassageCounter(
        ((-10, -10), (-10, -9)), edge_cfg["moto_class"], edge_cfg["helmet_class"],
        edge_cfg["no_helmet_class"],
        decision_threshold=edge_cfg["decision_threshold"],
        min_classified_seconds=edge_cfg["min_classified_seconds"],
        min_overlap=edge_cfg["min_overlap"],
        max_lost_seconds=1e9,                 # on garde toutes les pistes jusqu'à la fin de la vidéo
        min_vote_confidence=model_cfg["conf"],
        vote_weighting=edge_cfg.get("vote_weighting", "none"),
    )


def traiter_video(images, tracker, classifier, person_classes, counter):
    """Passe les images d'une vidéo dans le pipeline.

    Renvoie {track_id de la moto: {numero: (0, confiance, boîte du conducteur normalisée)}} :
    pour chaque moto suivie, la boîte du conducteur qui a voté sur chaque image.
    """
    predits = defaultdict(dict)
    courant = {}

    def enregistrer(track_id, driver, t):
        x1, y1, x2, y2 = driver["box"]
        w, h = courant["taille"]
        predits[track_id][courant["numero"]] = (0, driver["confidence"], (x1 / w, y1 / h, x2 / w, y2 / h))

    counter.vote_listener = enregistrer
    for numero, chemin in images:
        frame = cv2.imread(str(chemin))
        courant["numero"], courant["taille"] = numero, (frame.shape[1], frame.shape[0])
        t = numero * INTERVALLE
        detections = tracker.update(frame, t)
        if classifier is not None:
            classifier.relabel(frame, detections, person_classes)
        counter.update(detections, t)
    return predits


def associer(vrais, predits, iou_min=0.5):
    """Pour chaque moto suivie : (indice du vrai passage le plus recouvert, images communes)."""
    lien = {}
    for track_id, p in predits.items():
        meilleur, communes_max = None, 0
        for i, v in enumerate(vrais):
            communes = sum(1 for n in p if n in v and iou(v[n][2], p[n][2]) >= iou_min)
            if communes > communes_max:
                meilleur, communes_max = i, communes
        lien[track_id] = (meilleur, communes_max)
    return lien


def evaluer_video(vrais, predits, counter):
    """Compare les suivis d'une vidéo aux vrais passages."""
    lien = associer(vrais, predits)
    suivis_de = defaultdict(list)                      # vrai passage -> [(images communes, track_id)]
    orphelins = 0
    for track_id, (i, communes) in lien.items():
        if i is None:
            orphelins += 1
        else:
            suivis_de[i].append((communes, track_id))

    # vrais passages qu'au moins un suivi recouvre sur une image, même s'il est rattaché à un autre
    touches = {i for p in predits.values() for i, v in enumerate(vrais)
               if any(n in v and iou(v[n][2], p[n][2]) >= 0.5 for n in p)}

    res = {"vrais": 0, "manques": 0, "doublons": 0, "orphelins": orphelins, "sans_suivi": 0,
           "tableau": {"casque": Counter(), "sans_casque": Counter()}}
    for i, v in enumerate(vrais):
        etiquette = etiquette_verite(v)
        if etiquette is None:                           # égalité casque / sans casque : écarté
            continue
        res["vrais"] += 1
        if i not in touches:
            res["sans_suivi"] += 1
        suivis = sorted(suivis_de.get(i, []), reverse=True)
        if not suivis:
            res["manques"] += 1
            res["tableau"][etiquette]["manque"] += 1
            continue
        res["doublons"] += len(suivis) - 1             # une moto vue sous plusieurs numéros
        principal = suivis[0][1]                       # le suivi qui la recouvre le plus
        statut = STATUTS[counter._decide(principal)["status"]]
        res["tableau"][etiquette][statut] += 1
    return res


def pourcent(a, b):
    return f"{100 * a / b:.1f} %" if b else "-"


def main():
    parser = argparse.ArgumentParser(description="Évaluation du pipeline sur les vidéos de test")
    parser.add_argument("--config", default="config/config.yaml")
    parser.add_argument("--tracker", choices=["bytetrack", "distance"],
                        help="suivi à évaluer (par défaut celui de la configuration)")
    parser.add_argument("--images", default="data/fold0/test/images")
    args = parser.parse_args()

    cfg = load_config(args.config)
    nom = args.tracker or cfg["edge"].get("tracker", "bytetrack")
    classifier = creer_classifieur(cfg)
    person_classes = set(cfg.get("head_classifier", {}).get("person_classes", []))
    verite = lire_verite(args.images)
    videos = images_par_video(args.images)

    total = {"vrais": 0, "manques": 0, "doublons": 0, "orphelins": 0, "sans_suivi": 0,
             "tableau": {"casque": Counter(), "sans_casque": Counter()}}
    n_images, debut = 0, time.time()
    print(f"Suivi : {nom} | modèle : {cfg['model']['path']}")
    print(f"{'vidéo':>5} {'images':>6} {'vrais':>5} {'manqués':>7} {'doublons':>8} {'orphelins':>9}")
    for video, images in videos.items():
        counter = creer_compteur(cfg)
        predits = traiter_video(images, creer_suivi(cfg, nom), classifier, person_classes, counter)
        res = evaluer_video(suivre(verite[video]), predits, counter)
        n_images += len(images)
        print(f"{video:>5} {len(images):>6} {res['vrais']:>5} {res['manques']:>7} "
              f"{res['doublons']:>8} {res['orphelins']:>9}")
        for cle in ("vrais", "manques", "doublons", "orphelins", "sans_suivi"):
            total[cle] += res[cle]
        for etiquette in total["tableau"]:
            total["tableau"][etiquette] += res["tableau"][etiquette]

    duree = time.time() - debut
    n, sans, avec = total["vrais"], total["tableau"]["sans_casque"], total["tableau"]["casque"]
    n_sans, n_avec = sum(sans.values()), sum(avec.values())
    print()
    print(f"Vrais passages : {n} ({n_avec} casque, {n_sans} sans casque)")
    print(f"Manqués : {total['manques']} ({pourcent(total['manques'], n)})")
    print(f"  dont touchés par un suivi rattaché à un autre vrai passage : "
          f"{total['manques'] - total['sans_suivi']}")
    print(f"  dont touchés par aucun suivi : {total['sans_suivi']}")
    print(f"Doublons : {total['doublons']} ({pourcent(total['doublons'], n)}) -> EF6 : au plus 5 %")
    print(f"Suivis sans vrai passage : {total['orphelins']}")
    print()
    print(f"{'vérité':>12} {'casque':>7} {'sans_casque':>11} {'incertain':>9} {'manqué':>7}")
    for etiquette in ("casque", "sans_casque"):
        t = total["tableau"][etiquette]
        print(f"{etiquette:>12} {t['casque']:>7} {t['sans_casque']:>11} {t['incertain']:>9} {t['manque']:>7}")
    print()
    print(f"Sans casque avertis : {sans['sans_casque']}/{n_sans} ({pourcent(sans['sans_casque'], n_sans)})")
    print(f"Casqués accusés à tort : {avec['sans_casque']}/{n_avec} ({pourcent(avec['sans_casque'], n_avec)})")
    print(f"Vitesse : {n_images / duree:.1f} images/s ({n_images} images en {duree:.0f} s)")


if __name__ == "__main__":
    main()
