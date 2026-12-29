# Diagnostic des passages manqués : quel maillon du pipeline les fait perdre ?
# Usage : python -m simulation.diagnostic_manques --config data/config_eval960.yaml
#
# Pour qu'un conducteur vote, il faut, sur au moins une image :
#   1. qu'il soit détecté (boîte de personne qui recouvre l'annotation, IoU >= 0,5) ;
#   2. avec une confiance du détecteur >= model.conf ;
#   3. que le classifieur de tête tranche (sinon il devient "undefined" et ne vote pas) ;
#   4. qu'une moto soit détectée sous lui ;
#   5. qu'il recouvre cette moto d'au moins edge.min_overlap ;
#   6. que ce soit bien lui qui vote pour cette moto (une seule personne vote par moto et par image :
#      la plus sûre pour le détecteur ; un passager ou un voisin peut voter à sa place).
# Chaque vrai passage est classé selon le maillon le plus loin atteint, sur sa meilleure image.
import argparse
from collections import Counter

import cv2

from common.config import load_config
from edge.counter import overlap_ratio
from edge.detector import Detector
from simulation.evaluer_sur_test import (creer_classifieur, creer_compteur, etiquette_verite,
                                         images_par_video, iou, lire_verite, suivre)

ETAPES = [
    "conducteur non détecté",
    "confiance du détecteur trop basse",
    "tête douteuse (classifieur)",
    "aucune moto détectée sous lui",
    "recouvrement avec la moto trop faible",
    "un autre a voté pour sa moto",
    "vote enregistré (perdu par le suivi)",
]


def normaliser(box, w, h):
    x1, y1, x2, y2 = box
    return (x1 / w, y1 / h, x2 / w, y2 / h)


def votants(detections, conf, compteur):
    """Conducteurs qui votent sur cette image, avec la vraie règle du compteur (edge/counter.py)."""
    motos = [d for d in detections if d["class_name"] == compteur.moto_class and d["confidence"] >= conf]
    autres = [d for d in detections if d["class_name"] != compteur.moto_class]
    # chaque moto reçoit un numéro provisoire, comme si elle était suivie
    motos = [dict(m, track_id=i) for i, m in enumerate(motos)]
    ids = set()
    compteur.tracks = {}
    compteur.vote_listener = lambda track_id, driver, t: ids.add(id(driver))
    compteur.update(motos + autres, 0.0)
    return ids


def etape_image(boite_vraie, detections, w, h, conf, min_overlap, person_classes, moto_class,
                helmet_class, no_helmet_class, compteur):
    """Maillon atteint par un conducteur annoté sur une image (indice dans ETAPES)."""
    personnes = [d for d in detections if d["class_name"] in person_classes or "det_confidence" in d]
    trouves = [d for d in personnes if iou(normaliser(d["box"], w, h), boite_vraie) >= 0.5]
    if not trouves:
        return 0
    surs = [d for d in trouves if d.get("det_confidence", d["confidence"]) >= conf]
    if not surs:
        return 1
    classes = [d for d in surs if d["class_name"] in (helmet_class, no_helmet_class)]
    if not classes:
        return 2
    motos = [d for d in detections if d["class_name"] == moto_class and d["confidence"] >= conf]
    recouvrements = [overlap_ratio(d["box"], m["box"]) for d in classes for m in motos]
    if not recouvrements or max(recouvrements) == 0:
        return 3
    if max(recouvrements) < min_overlap:
        return 4
    ids = votants(detections, conf, compteur)
    if not any(id(d) in ids for d in classes):
        return 5
    return 6


def main():
    parser = argparse.ArgumentParser(description="Diagnostic des passages manqués")
    parser.add_argument("--config", default="config/config.yaml")
    parser.add_argument("--images", default="data/fold0/test/images")
    args = parser.parse_args()

    cfg = load_config(args.config)
    model_cfg, edge_cfg = cfg["model"], cfg["edge"]
    conf = model_cfg["conf"]
    # seuil bas : on veut voir aussi les détections que le pipeline rejette
    detector = Detector(model_cfg["path"], conf=0.10, imgsz=model_cfg["imgsz"],
                        class_names=model_cfg["classes"])
    classifier = creer_classifieur(cfg)
    person_classes = set(cfg.get("head_classifier", {}).get("person_classes", []))
    compteur = creer_compteur(cfg)
    verite = lire_verite(args.images)

    bilan = {"casque": Counter(), "sans_casque": Counter()}
    for video, images in images_par_video(args.images).items():
        detections_de = {}
        for numero, chemin in images:
            frame = cv2.imread(str(chemin))
            detections = detector.detect(frame)
            if classifier is not None:
                classifier.relabel(frame, detections, person_classes)
            detections_de[numero] = (detections, frame.shape[1], frame.shape[0])
        for passage in suivre(verite[video]):
            etiquette = etiquette_verite(passage)
            if etiquette is None:
                continue
            meilleure = max(
                etape_image(d[2], *detections_de[n], conf, edge_cfg["min_overlap"], person_classes,
                            edge_cfg["moto_class"], edge_cfg["helmet_class"], edge_cfg["no_helmet_class"], compteur)
                for n, d in passage.items())
            bilan[etiquette][meilleure] += 1
        print(f"vidéo {video} traitée")

    print()
    print(f"{'maillon le plus loin atteint':<40} {'casque':>7} {'sans_casque':>11}")
    for i, nom in enumerate(ETAPES):
        print(f"{nom:<40} {bilan['casque'][i]:>7} {bilan['sans_casque'][i]:>11}")


if __name__ == "__main__":
    main()
