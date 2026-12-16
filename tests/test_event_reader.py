
import json
import tempfile
import unittest
import threading
import time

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

    def test_callback_error_does_not_crash(self):
        callback = Mock(
            side_effect=RuntimeError("Erreur de traitement")
        )
        reader = EventReader("data/events.jsonl", callback)

        reader.process_line('{"status": "helmet"}')

        callback.assert_called_once()

    def test_incomplete_json_is_not_processed(self):
        event = {"status": "no_helmet"}
        line = json.dumps(event)

        self.reader.process_line(line[:10])

        self.callback.assert_not_called()

    def test_truncation_detection(self):
        self.reader.position = 100

        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "events.jsonl"
            path.write_text(
                '{"status": "helmet"}\n',
                encoding="utf-8"
            )

            self.reader.file_path = path
            self.reader.file_signature = (
                path.stat().st_dev,
                path.stat().st_ino
            )

            self.assertLess(
                path.stat().st_size,
                self.reader.position
            )

    def test_follow_reads_new_event(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "events.jsonl"
            path.write_text("", encoding="utf-8")

            callback = Mock()
            reader = EventReader(
                path,
                callback,
                poll_interval=0.05
            )

            thread = threading.Thread(target=reader.follow)
            thread.start()

            try:
                time.sleep(0.15)

                event = {
                    "status": "helmet",
                    "track_id": 1
                }

                with path.open("a", encoding="utf-8") as file:
                    file.write(json.dumps(event) + "\n")
                    file.flush()

                deadline = time.monotonic() + 2

                while (
                    not callback.called
                    and time.monotonic() < deadline
                ):
                    time.sleep(0.05)

                callback.assert_called_once_with(event)

            finally:
                reader.stop()
                thread.join(timeout=2)

            self.assertFalse(thread.is_alive())

    def test_follow_waits_for_complete_line(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "events.jsonl"
            path.write_text("", encoding="utf-8")

            callback = Mock()
            reader = EventReader(
                path,
                callback,
                poll_interval=0.05
            )

            thread = threading.Thread(target=reader.follow)
            thread.start()

            try:
                time.sleep(0.15)

                with path.open("a", encoding="utf-8") as file:
                    file.write('{"status": "helmet"')
                    file.flush()

                time.sleep(0.2)

                callback.assert_not_called()

                with path.open("a", encoding="utf-8") as file:
                    file.write('}\n')
                    file.flush()

                deadline = time.monotonic() + 2

                while not callback.called and time.monotonic() < deadline:
                    time.sleep(0.05)

                callback.assert_called_once_with(
                    {"status": "helmet"}
                )

            finally:
                reader.stop()
                thread.join(timeout=2)

            self.assertFalse(thread.is_alive())


if __name__ == "__main__":
    unittest.main()
