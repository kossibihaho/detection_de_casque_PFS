
import unittest
from unittest.mock import Mock

from led.led_manager import LEDManager


class TestLEDManager(unittest.TestCase):

    def setUp(self):
        self.display = Mock()
        self.manager = LEDManager(display=self.display)

    def test_helmet_event(self):
        event = {"status": "helmet"}
        self.manager.process_event(event)

        self.display.show.assert_called_once_with(
            "MERCI ! ROULEZ PRUDEMMENT", 5
        )

    def test_no_helmet_event(self):
        event = {"status": "no_helmet"}
        self.manager.process_event(event)

        self.display.show.assert_called_once_with(
            "DANGER ! PORTEZ VOTRE CASQUE", 5
        )

    def test_uncertain_event(self):
        event = {"status": "uncertain"}
        self.manager.process_event(event)

        self.display.show.assert_called_once_with(
            "RESPECTEZ LE CODE DE LA ROUTE", 5
        )

    def test_unknown_status(self):
        event = {"status": "unknown"}

        with self.assertRaises(ValueError):
            self.manager.process_event(event)

    def test_missing_status(self):
        event = {}

        with self.assertRaises(ValueError):
            self.manager.process_event(event)

    def test_clear(self):
        self.manager.clear()
        self.display.clear.assert_called_once()


if __name__ == "__main__":
    unittest.main()
