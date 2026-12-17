# Lecture du flux RTSP de la caméra Hikvision
import os
import threading
import time

import cv2

from common.interfaces import SourceVideo

# RTSP sur TCP plutôt qu'UDP : pas d'images corrompues quand le réseau perd des paquets
os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp")


class RtspSource(SourceVideo):
    """Lit un flux RTSP en continu et fournit toujours l'image la plus récente.
    Se reconnecte automatiquement en cas de coupure."""

    def __init__(self, url, reconnect_delay=5):
        self.url = url
        self.reconnect_delay = reconnect_delay
        self.fps = None  # flux en direct : on utilise l'horloge réelle
        self.frame = None
        self.frame_id = 0
        self.last_read_id = 0
        self.condition = threading.Condition()
        self.running = False
        self.thread = None

    def open(self):
        self.running = True
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _loop(self):
        """Tourne en arrière-plan : lit le flux sans arrêt et se reconnecte si besoin."""
        while self.running:
            cap = cv2.VideoCapture(self.url, cv2.CAP_FFMPEG)
            if not cap.isOpened():
                print(f"[RTSP] Connexion impossible, nouvel essai dans {self.reconnect_delay} s")
                time.sleep(self.reconnect_delay)
                continue
            print("[RTSP] Connecté")
            while self.running:
                ok, frame = cap.read()
                if not ok:
                    print(f"[RTSP] Flux interrompu, reconnexion dans {self.reconnect_delay} s")
                    break
                with self.condition:
                    self.frame = frame
                    self.frame_id += 1
                    self.condition.notify_all()
            cap.release()
            if self.running:
                time.sleep(self.reconnect_delay)

    def read(self):
        """Attend une image plus récente que la dernière renvoyée, puis la renvoie."""
        with self.condition:
            while self.running and self.frame_id == self.last_read_id:
                self.condition.wait(timeout=1.0)
            if not self.running:
                return None
            self.last_read_id = self.frame_id
            return self.frame

    def close(self):
        self.running = False
        with self.condition:
            self.condition.notify_all()
        if self.thread is not None:
            self.thread.join(timeout=self.reconnect_delay + 2)
            self.thread = None
