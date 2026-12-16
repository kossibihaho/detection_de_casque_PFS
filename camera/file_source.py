# Lecture d'un fichier vidéo (tests et démo)
import cv2

from common.interfaces import SourceVideo


class FileSource(SourceVideo):
    """Lit les images d'un fichier vidéo (mp4, avi...)."""

    def __init__(self, path):
        self.path = path
        self.cap = None

    def open(self):
        self.cap = cv2.VideoCapture(self.path)
        if not self.cap.isOpened():
            raise RuntimeError(f"Impossible d'ouvrir la vidéo : {self.path}")

    def read(self):
        ok, frame = self.cap.read()
        if not ok:
            return None
        return frame

    def close(self):
        if self.cap is not None:
            self.cap.release()
            self.cap = None
