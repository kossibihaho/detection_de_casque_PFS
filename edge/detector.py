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

    def __init__(self, model_path, conf=0.25, imgsz=640, class_names=None):
        self.model = YOLO(model_path)
        self.conf = conf
        self.imgsz = imgsz
        self.classes = None
        if class_names:
            self.classes = [i for i, name in self.model.names.items() if name in class_names]
            if not self.classes:
                raise ValueError(
                    f"Aucune des classes {class_names} n'existe dans le modèle {model_path}"
                )

    def detect(self, frame):
        result = self.model.predict(
            frame,
            conf=self.conf,
            imgsz=self.imgsz,
            classes=self.classes,
            verbose=False,
        )[0]
        return to_detections(result)
