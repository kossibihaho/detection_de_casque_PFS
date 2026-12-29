# Boucle principale : source -> détection -> suivi -> comptage -> événements
import argparse
import json
import time
from pathlib import Path

import cv2

from camera.file_source import FileSource
from common.config import load_config
from common.events import make_event
from edge.counter import PassageCounter
from edge.detector import Detector
from edge.head_classifier import HeadClassifier
from edge.status import build_status, write_status
from edge.tracker import DistanceTracker, Tracker

STATUS_INTERVAL = 2.0  # secondes entre deux écritures de status.json

COLORS = {"DHelmet": (255, 128, 0), "DNoHelmet": (0, 140, 255), "undefined": (160, 160, 160)}


def build_source(camera):
    """Crée la source vidéo décrite dans la section camera de la configuration."""
    if camera["source"] == "file":
        return FileSource(camera["video_path"])
    if camera["source"] == "rtsp":
        from camera.rtsp_source import RtspSource
        return RtspSource(camera["rtsp_url"], camera.get("reconnect_delay", 5))
    raise ValueError(f"Source inconnue : {camera['source']}")


def to_pixels(line, width, height):
    """Convertit le segment de comptage de fractions en pixels."""
    return tuple((int(x * width), int(y * height)) for x, y in line)


def draw(frame, detections, counter):
    """Dessine la ligne, les boîtes et le total sur l'image."""
    cv2.line(frame, counter.line[0], counter.line[1], (0, 0, 255), 3)
    for det in detections:
        x1, y1, x2, y2 = det["box"]
        if det["class_name"] == counter.moto_class:
            color = (0, 0, 255) if det["track_id"] in counter.counted else (0, 255, 0)
            label = f"#{det['track_id']}"
            cv2.circle(frame, ((x1 + x2) // 2, y2), 6, color, -1)
        else:
            color = COLORS.get(det["class_name"], (255, 255, 255))
            label = f"{det['class_name']} {det['confidence']:.2f}"
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
        cv2.putText(frame, label, (x1, y1 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
    cv2.putText(frame, f"Passages : {counter.total}", (30, 60),
                cv2.FONT_HERSHEY_SIMPLEX, 1.8, (0, 0, 255), 4)


def main():
    parser = argparse.ArgumentParser(description="Traitement embarqué : détection et comptage")
    parser.add_argument("--config", default="config/config.yaml", help="fichier de configuration")
    parser.add_argument("--video", help="vidéo à analyser (remplace la source de la configuration)")
    parser.add_argument("--show", action="store_true", help="afficher la vidéo annotée")
    args = parser.parse_args()

    cfg = load_config(args.config)
    if args.video:
        cfg["camera"]["source"] = "file"
        cfg["camera"]["video_path"] = args.video
    model_cfg, edge_cfg = cfg["model"], cfg["edge"]

    detector = Detector(model_cfg["path"], conf=model_cfg["conf"],
                        imgsz=model_cfg["imgsz"], class_names=model_cfg["classes"])
    if edge_cfg.get("tracker", "bytetrack") == "distance":
        tracker = DistanceTracker(detector, max_speed=edge_cfg.get("max_speed", 2.5),
                                  max_height_ratio=edge_cfg.get("max_height_ratio", 1.5),
                                  max_gap=edge_cfg.get("max_gap", 0.8))
    else:
        tracker = Tracker(detector, edge_cfg.get("tracker_config", "bytetrack.yaml"),
                          conf=edge_cfg.get("track_conf"))
    head_cfg = cfg.get("head_classifier", {})
    head_classifier = None
    if head_cfg.get("enabled"):
        head_classifier = HeadClassifier(
            head_cfg["path"], imgsz=head_cfg["imgsz"], part=head_cfg["part"],
            min_prob=head_cfg["min_prob"], min_head_px=head_cfg["min_head_px"],
            helmet_class=edge_cfg["helmet_class"], no_helmet_class=edge_cfg["no_helmet_class"])
    person_classes = set(head_cfg.get("person_classes", []))
    source = build_source(cfg["camera"])
    source.open()

    events_path = Path(edge_cfg["events_file"])
    events_path.parent.mkdir(parents=True, exist_ok=True)
    status_path = cfg.get("dashboard", {}).get("status_file", "data/status.json")

    counter = None
    frame_idx = processed = 0
    start = time.time()
    status_time, status_count = start, 0
    try:
        with events_path.open("a", encoding="utf-8") as events_file:
            while True:
                frame = source.read()
                if frame is None:
                    break
                frame_idx += 1
                if frame_idx % edge_cfg["frame_skip"] != 0:
                    continue

                if counter is None:
                    height, width = frame.shape[:2]
                    counter = PassageCounter(
                        to_pixels(edge_cfg["line"], width, height),
                        edge_cfg["moto_class"], edge_cfg["helmet_class"],
                        edge_cfg["no_helmet_class"],
                        decision_threshold=edge_cfg["decision_threshold"],
                        min_classified_seconds=edge_cfg["min_classified_seconds"],
                        min_overlap=edge_cfg["min_overlap"],
                        min_vote_confidence=model_cfg["conf"],
                        vote_weighting=edge_cfg.get("vote_weighting", "none"),
                    )

                # Instant de l'image : temps de la vidéo pour un fichier, horloge réelle en direct
                t = frame_idx / source.fps if source.fps else time.monotonic()
                detections = tracker.update(frame, t)
                if head_classifier is not None:   # deuxième étape : décision sur la tête
                    head_classifier.relabel(frame, detections, person_classes)
                processed += 1
                status_count += 1
                for passage in counter.update(detections, t):
                    event = make_event(passage, cfg["camera"]["id"])
                    line = json.dumps(event, ensure_ascii=False)
                    print(line)
                    events_file.write(line + "\n")
                    events_file.flush()

                now = time.time()
                if now - status_time >= STATUS_INTERVAL:
                    write_status(status_path, build_status(status_count / (now - status_time)))
                    status_time, status_count = now, 0

                if args.show:
                    draw(frame, detections, counter)
                    cv2.imshow("Traitement embarque", cv2.resize(frame, (960, 540)))
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        break
    except KeyboardInterrupt:
        pass
    finally:
        source.close()
        if args.show:
            cv2.destroyAllWindows()

    elapsed = time.time() - start
    speed = processed / elapsed if elapsed > 0 else 0
    print(f"Passages : {counter.total if counter else 0} | images traitées : {processed} "
          f"| vitesse : {speed:.1f} images/s")


if __name__ == "__main__":
    main()
