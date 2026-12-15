# Classes abstraites : SourceVideo, Afficheur
from abc import ABC, abstractmethod


class SourceVideo(ABC):
    """Source d'images : fichier vidéo ou caméra RTSP."""

    @abstractmethod
    def open(self):
        """Ouvre la source. Lève une erreur si c'est impossible."""

    @abstractmethod
    def read(self):
        """Renvoie la prochaine image (tableau numpy BGR), ou None en fin de flux."""

    @abstractmethod
    def close(self):
        """Libère la source."""
