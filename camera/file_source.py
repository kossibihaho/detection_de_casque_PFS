# Lecture d'un fichier vidéo (tests et démo)
import cv2

from common.interfaces import SourceVideo


class FileSource(SourceVideo):
    """Lit les images d'un fichier vidéo (mp4, avi...)."""

    def __init__(self, path):
        self.path = path
        self.cap = None
        self.fps = None

    def open(self):
        self.cap = cv2.VideoCapture(self.path)
        if not self.cap.isOpened():
            raise RuntimeError(f"Impossible d'ouvrir la vidéo : {self.path}")
        fps = self.cap.get(cv2.CAP_PROP_FPS)
        self.fps = fps if fps and fps > 0 else None

    def read(self):
        ok, frame = self.cap.read()
        if not ok:
            return None
        return frame

    def close(self):
        if self.cap is not None:
            self.cap.release()
            self.cap = None
