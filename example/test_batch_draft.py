"""Exercise the same CLI shown in the README."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("batch_draft.py").resolve()


class DraftBenchmark(unittest.TestCase):
    def test_two_paths_and_refusals(self):
        result = subprocess.run(
            [sys.executable, "-O", str(SCRIPT), "--pairs", "2"],
            check=True, capture_output=True, text=True, timeout=15,
        )
        output = json.loads(result.stdout)
        self.assertEqual(output["pairs"], 2)
        self.assertEqual(output["verified_runs"], 4)
        self.assertEqual(output["verified_refusals"], 3)
        self.assertGreater(output["batch_median_ms"], 0)
        self.assertGreater(output["split_median_ms"], 0)

    def test_worker_refuses_to_write_in_unowned_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "--worker", "prepare", "ok"],
                cwd=directory, capture_output=True, text=True, timeout=5,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(list(Path(directory).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
