
import json
import time
from pathlib import Path


class EventReader:
    """Surveille un fichier JSONL et transmet les nouveaux événements."""

    def __init__(self, file_path, callback, poll_interval=0.2):
        self.file_path = Path(file_path)
        self.callback = callback
        self.poll_interval = poll_interval
        self.running = False

        self.position = 0
        self.file_signature = None
        self.pending_line = ""

    def process_line(self, line):
        """Décode une ligne JSON et transmet un événement valide."""
        if not line.strip():
            return

        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            return

        if not isinstance(event, dict):
            return

        try:
            self.callback(event)
        except Exception as error:
            print(f"Erreur lors du traitement de l'événement : {error}")

    def follow(self):
        """Surveille continuellement les nouvelles lignes du fichier."""
        self.running = True

        while self.running:
            try:
                if not self.file_path.exists():
                    self.position = 0
                    self.file_signature = None
                    self.pending_line = ""
                    time.sleep(self.poll_interval)
                    continue

                stat = self.file_path.stat()
                signature = (stat.st_dev, stat.st_ino)

                # Détecte une recréation ou une rotation du fichier.
                if signature != self.file_signature:
                    self.file_signature = signature
                    self.position = 0
                    self.pending_line = ""

                # Détecte une troncature du fichier.
                elif stat.st_size < self.position:
                    self.position = 0
                    self.pending_line = ""

                with self.file_path.open("r", encoding="utf-8") as file:
                    file.seek(self.position)

                    while self.running:
                        line = file.readline()

                        if not line:
                            break

                        self.position = file.tell()
                        self.pending_line += line

                        if self.pending_line.endswith("\n"):
                            self.process_line(self.pending_line)
                            self.pending_line = ""

            except (OSError, UnicodeDecodeError) as error:
                print(f"Erreur de lecture du fichier JSONL : {error}")

            time.sleep(self.poll_interval)

    def stop(self):
        """Demande l'arrêt de la surveillance."""
        self.running = False
