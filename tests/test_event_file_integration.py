
import json
import tempfile
import unittest
from unittest.mock import Mock

from led.event_reader import EventReader
from led.led_manager import LEDManager


class TestEventFileIntegration(unittest.TestCase):

    def test_read_events_from_file(self):
        events = [
            {"status": "helmet"},
            {"status": "no_helmet"},
            {"status": "uncertain"},
        ]

        with tempfile.TemporaryDirectory() as temp_dir:
            file_path = f"{temp_dir}/events.jsonl"

            with open(file_path, "w", encoding="utf-8") as file:
                for event in events:
                    file.write(json.dumps(event) + "\n")

            display = Mock()
            manager = LEDManager(display=display)
            reader = EventReader(file_path, manager.process_event)

            with open(file_path, "r", encoding="utf-8") as file:
                for line in file:
                    reader.process_line(line)

        self.assertEqual(display.show.call_count, 3)

        display.show.assert_any_call(
            "MERCI ! ROULEZ PRUDEMMENT", 5
        )
        display.show.assert_any_call(
            "DANGER ! PORTEZ VOTRE CASQUE", 5
        )
        display.show.assert_any_call(
            "RESPECTEZ LE CODE DE LA ROUTE", 5
        )


if __name__ == "__main__":
    unittest.main()
