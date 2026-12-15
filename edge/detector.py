# Inférence du modèle sur chaque image
from ultralytics import YOLO


def to_detections(result):
    """Convertit un résultat Ultralytics en liste de dictionnaires simples."""
    detections = []
    for box in result.boxes:
        x1, y1, x2, y2 = box.xyxy[0].tolist()
        class_id = int(box.cls[0])
        det = {
            "box": (int(x1), int(y1), int(x2), int(y2)),
            "class_id": class_id,
            "class_name": result.names[class_id],
            "confidence": float(box.conf[0]),
        }
        if box.id is not None:
            det["track_id"] = int(box.id[0])
        detections.append(det)
    return detections


class Detector:
    """Applique un modèle YOLO à une image et renvoie les objets détectés."""

    def __init__(self, model_path, conf=0.25, imgsz=640, classes=None):
        self.model = YOLO(model_path)
        self.conf = conf
        self.imgsz = imgsz
        self.classes = classes

    def detect(self, frame):
        result = self.model.predict(
            frame,
            conf=self.conf,
            imgsz=self.imgsz,
            classes=self.classes,
            verbose=False,
        )[0]
        return to_detections(result)


if __name__ == "__main__":
    import cv2
    from camera.file_source import FileSource

    detector = Detector("yolo11n.pt", classes=[0, 3])  # COCO : 0 = person, 3 = motorcycle
    source = FileSource("simulation/sample.mp4")
    source.open()

    while True:
        frame = source.read()
        if frame is None:
            break

        for det in detector.detect(frame):
            x1, y1, x2, y2 = det["box"]
            if det["class_name"] == "motorcycle":
                color = (0, 255, 0)
            else:
                color = (255, 0, 0)
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            label = f"{det['class_name']} {det['confidence']:.2f}"
            cv2.putText(frame, label, (x1, y1 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)

        cv2.imshow("Detection", cv2.resize(frame, (960, 540)))
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    source.close()
    cv2.destroyAllWindows()
