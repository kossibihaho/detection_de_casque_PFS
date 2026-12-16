
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from led.event_reader import EventReader


class TestEventReader(unittest.TestCase):

    def setUp(self):
        self.callback = Mock()
        self.reader = EventReader(
            "data/events.jsonl",
            self.callback
        )

    def test_valid_event(self):
        event = {"status": "helmet", "track_id": 1}
        self.reader.process_line(json.dumps(event))

        self.callback.assert_called_once_with(event)

    def test_invalid_json(self):
        self.reader.process_line("{invalid json}")

        self.callback.assert_not_called()

    def test_empty_line(self):
        self.reader.process_line("")

        self.callback.assert_not_called()

    def test_non_object_json(self):
        self.reader.process_line(json.dumps([1, 2, 3]))

        self.callback.assert_not_called()

    def test_multiple_events(self):
        first = {"status": "helmet"}
        second = {"status": "no_helmet"}

        self.reader.process_line(json.dumps(first))
        self.reader.process_line(json.dumps(second))

        self.assertEqual(self.callback.call_count, 2)

    def test_file_path(self):
        self.assertEqual(
            self.reader.file_path,
            Path("data/events.jsonl")
        )

    def test_stop(self):
        self.reader.running = True
        self.reader.stop()

        self.assertFalse(self.reader.running)


if __name__ == "__main__":
    unittest.main()
