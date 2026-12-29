
import unittest
from unittest.mock import Mock

from led.led_simulator import LEDSimulator


class TestLEDSimulator(unittest.TestCase):

    def setUp(self):
        # Création sans ouvrir de fenêtre graphique
        self.simulator = LEDSimulator.__new__(LEDSimulator)
        self.simulator.show = Mock()

    def test_status_helmet(self):
        self.simulator.show_status("helmet")

        self.simulator.show.assert_called_once_with(
            "MERCI ! ROULEZ PRUDEMMENT", 5
        )

    def test_status_no_helmet(self):
        self.simulator.show_status("no_helmet")

        self.simulator.show.assert_called_once_with(
            "DANGER ! PORTEZ VOTRE CASQUE", 5
        )

    def test_status_uncertain(self):
        self.simulator.show_status("uncertain")

        self.simulator.show.assert_called_once_with(
            "RESPECTEZ LE CODE DE LA ROUTE", 5
        )

    def test_unknown_status(self):
        self.simulator.show_status("unknown")

        self.simulator.show.assert_called_once_with(
            "PRUDENCE ! RESPECTEZ LE CODE DE LA ROUTE", 5
        )

    def test_custom_duration(self):
        self.simulator.show_status("no_helmet", 10)

        self.simulator.show.assert_called_once_with(
            "DANGER ! PORTEZ VOTRE CASQUE", 10
        )


if __name__ == "__main__":
    unittest.main()
