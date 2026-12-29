
import json
import unittest
from unittest.mock import Mock

from led.event_reader import EventReader
from led.led_manager import LEDManager


class TestLEDIntegration(unittest.TestCase):

    def setUp(self):
        self.display = Mock()
        self.manager = LEDManager(display=self.display)
        self.reader = EventReader(
            "data/events.jsonl",
            self.manager.process_event
        )

    def test_helmet_integration(self):
        event = {"status": "helmet"}
        self.reader.process_line(json.dumps(event))

        self.display.show.assert_called_once_with(
            "MERCI ! ROULEZ PRUDEMMENT", 5
        )

    def test_no_helmet_integration(self):
        event = {"status": "no_helmet"}
        self.reader.process_line(json.dumps(event))

        self.display.show.assert_called_once_with(
            "DANGER ! PORTEZ VOTRE CASQUE", 5
        )

    def test_uncertain_integration(self):
        event = {"status": "uncertain"}
        self.reader.process_line(json.dumps(event))

        self.display.show.assert_called_once_with(
            "RESPECTEZ LE CODE DE LA ROUTE", 5
        )

    def test_invalid_json_integration(self):
        self.reader.process_line("{invalid}")

        self.display.show.assert_not_called()


if __name__ == "__main__":
    unittest.main()
