# Suivi des motards d'une image à l'autre
from edge.detector import to_detections


class Tracker:
    """Attribue un identifiant stable à chaque objet détecté, d'une image à l'autre."""

    def __init__(self, detector, tracker_config="bytetrack.yaml"):
        self.detector = detector
        self.tracker_config = tracker_config

    def update(self, frame):
        result = self.detector.model.track(
            frame,
            persist=True,
            tracker=self.tracker_config,
            conf=self.detector.conf,
            imgsz=self.detector.imgsz,
            classes=self.detector.classes,
            verbose=False,
        )[0]
        return [d for d in to_detections(result) if "track_id" in d]


if __name__ == "__main__":
    import sys
    import cv2
    from camera.file_source import FileSource
    from edge.detector import Detector

    video = sys.argv[1] if len(sys.argv) > 1 else "simulation/sample.mp4"

    detector = Detector("yolo11n.pt", classes=[3])  # COCO : 3 = motorcycle
    tracker = Tracker(detector)
    source = FileSource(video)
    source.open()

    while True:
        frame = source.read()
        if frame is None:
            break

        for det in tracker.update(frame):
            x1, y1, x2, y2 = det["box"]
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
            label = f"#{det['track_id']} {det['confidence']:.2f}"
            cv2.putText(frame, label, (x1, y1 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)

        cv2.imshow("Tracking", cv2.resize(frame, (960, 540)))
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    source.close()
    cv2.destroyAllWindows()
