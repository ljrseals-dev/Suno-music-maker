import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from suno_music_maker.cli import main


class ContinuousCompositionCLITests(unittest.TestCase):
    def run_cli(self, argv):
        output = io.StringIO()
        with patch("sys.argv", ["suno-music-maker", *argv]), contextlib.redirect_stdout(output):
            self.assertEqual(main(), 0)
        return json.loads(output.getvalue())

    def test_continuous_checkpoint_inspect_and_resume_commands(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            first_midi = root / "continuous.mid"
            state = root / "composition-state.json"
            first = self.run_cli([
                "compose", "continuous", "--style", "neo_soul", "--tempo", "82",
                "--key", "C", "--mode", "natural_minor", "--seed", "20261220",
                "--segment-bars", "4", "--segments", "2", "--state", str(state),
                "--output", str(first_midi),
            ])
            self.assertTrue(first["validation"]["note_count"] > 0)
            self.assertTrue(state.is_file())
            checked = self.run_cli(["compose", "checkpoint", "--state", str(state)])
            self.assertTrue(checked["valid"])
            inspected = self.run_cli(["compose", "inspect-state", "--state", str(state)])
            self.assertEqual(inspected["current_bar"], 8)
            resumed_midi = root / "resumed.mid"
            resumed = self.run_cli([
                "compose", "resume", "--state", str(state), "--segments", "1",
                "--segment-bars", "4", "--output", str(resumed_midi),
            ])
            self.assertTrue(resumed["validation"]["note_count"] > 0)
            self.assertEqual(resumed["current_bar"], 12)
            self.assertTrue(resumed_midi.is_file())


if __name__ == "__main__":
    unittest.main()
