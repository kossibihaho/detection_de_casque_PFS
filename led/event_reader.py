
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

    def process_line(self, line):
        """Décode une ligne JSON et transmet l'événement."""
        if not line.strip():
            return

        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            return

        if not isinstance(event, dict):
            return

        self.callback(event)

    def follow(self):
        """Attend les nouveaux événements ajoutés au fichier."""
        self.running = True
        position = 0

        while self.running:
            if not self.file_path.exists():
                time.sleep(self.poll_interval)
                continue

            with self.file_path.open("r", encoding="utf-8") as file:
                file.seek(position)

                while self.running:
                    line = file.readline()

                    if not line:
                        break

                    position = file.tell()
                    self.process_line(line)

            time.sleep(self.poll_interval)

    def stop(self):
        """Arrête la surveillance."""
        self.running = False
