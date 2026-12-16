
from led.led_simulator import LEDSimulator


class LEDManager:
    """Gère les messages affichés selon les événements de détection."""

    MESSAGES = {
        "helmet": "MERCI ! ROULEZ PRUDEMMENT",
        "no_helmet": "DANGER ! PORTEZ VOTRE CASQUE",
        "uncertain": "RESPECTEZ LE CODE DE LA ROUTE",
    }

    DEFAULT_DURATION = 5

    def __init__(self, display=None):
        """Utilise le simulateur par défaut ou un afficheur fourni."""
        self.display = display or LEDSimulator()

    def process_event(self, event):
        """Traite un événement et affiche le message correspondant."""
        status = event.get("status")

        if status not in self.MESSAGES:
            raise ValueError(f"Statut inconnu : {status}")

        message = self.MESSAGES[status]
        self.display.show(message, self.DEFAULT_DURATION)

    def clear(self):
        """Rétablit le message par défaut."""
        self.display.clear()
