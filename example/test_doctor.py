import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import doctor  # noqa: E402

PASSING = "import unittest\nclass T(unittest.TestCase):\n    def test_ok(self): pass\n"
FAILING = "import unittest\nclass T(unittest.TestCase):\n    def test_bad(self): self.fail('boom')\n"


def fake_repo(example=PASSING, mcp=PASSING):  # a None body means the folder has no tests
    tmp = tempfile.TemporaryDirectory()
    root = Path(tmp.name)
    for folder, body in (("example", example), ("mcp-starter", mcp)):
        (root / folder).mkdir()
        if body is not None:
            (root / folder / "test_x.py").write_text(body)
    return tmp, root


def run_main(root, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = doctor.main(["--skip-swift", *args], root=root)
    return code, out.getvalue()


class Doctor(unittest.TestCase):
    def test_all_required_pass(self):
        tmp, root = fake_repo()
        with tmp:
            code, out = run_main(root)
        self.assertEqual(code, 0, out)
        self.assertIn("Required: 3 passed, 0 failed", out)
        self.assertIn("OK: all required", out)

    def test_failing_test_fails_doctor(self):
        tmp, root = fake_repo(mcp=FAILING)
        with tmp:
            code, out = run_main(root)
        self.assertEqual(code, 1)
        self.assertIn("[FAIL] required", out)
        self.assertIn("boom", out)
        self.assertIn("NOT OK", out)

    def test_no_tests_found_is_a_failure(self):
        tmp, root = fake_repo(example=None)
        with tmp:
            code, out = run_main(root)
        self.assertEqual(code, 1)
        self.assertIn("no tests found in example/", out)

    def test_missing_folder_is_a_failure(self):
        with tempfile.TemporaryDirectory() as d:
            code, out = run_main(Path(d))
        self.assertEqual(code, 1)
        self.assertIn("not found", out)

    def test_missing_swift_is_skipped_not_passed(self):
        status, detail = doctor.check_swift(REPO, which=lambda _name: None)
        self.assertEqual(status, doctor.SKIP)
        self.assertIn("swiftc not found", detail)

    def test_skipped_optional_checks_are_counted_as_skipped(self):
        tmp, root = fake_repo()
        with tmp:
            code, out = run_main(root)
        self.assertEqual(code, 0)
        self.assertIn("[SKIP] optional Swift fixtures", out)
        self.assertRegex(out, r"Optional: \d+ passed, 0 failed, [1-9]\d* skipped \(not run\)")

    def test_mcp_missing_is_skipped_with_venv_advice(self):
        status, detail = doctor.check_mcp(REPO, find_spec=lambda _n: None)
        self.assertEqual(status, doctor.SKIP)
        self.assertIn("not installed", detail)
        self.assertIn("python3 -m venv .venv", detail)

    @unittest.skipIf(sys.version_info < (3, 10), "MCP needs Python 3.10+")
    def test_mcp_found_but_broken_is_skipped_not_passed(self):
        # find_spec succeeds (the package folder exists) but the real import fails, as with a missing dependency.
        broken = "ModuleNotFoundError: No module named 'cryptography'"
        with mock.patch.object(doctor, "_run", return_value=(False, "Traceback\n" + broken)) as run:
            status, detail = doctor.check_mcp(REPO, find_spec=lambda _n: object())
        self.assertEqual(status, doctor.SKIP)
        self.assertIn("not usable", detail)
        self.assertIn("cryptography", detail)
        self.assertIn("python3 -m venv .venv", detail)
        self.assertIn(doctor.MCP_IMPORT, run.call_args[0][0])  # the starter's real import is what is tried

    @unittest.skipIf(sys.version_info < (3, 10), "MCP needs Python 3.10+")
    def test_mcp_ready_passes_only_when_import_works(self):
        with mock.patch.object(doctor, "_run", return_value=(True, "")):
            status, detail = doctor.check_mcp(REPO, find_spec=lambda _n: object())
        self.assertEqual(status, doctor.PASS)
        self.assertIn("server was not started", detail)

    @unittest.skipIf(sys.version_info < (3, 10), "MCP needs Python 3.10+")
    def test_mcp_result_matches_this_machine(self):
        # No mocks: PASS must mean the same import succeeds here; anything else must be SKIP, never PASS.
        works = subprocess.run([sys.executable, "-I", "-B", "-c", doctor.MCP_IMPORT], capture_output=True).returncode == 0
        status, _ = doctor.check_mcp(REPO)
        self.assertEqual(status, doctor.PASS if works else doctor.SKIP)

    def test_old_python_fails(self):
        real = sys.version_info
        try:
            sys.version_info = (3, 8, 0, "final", 0)
            status, _ = doctor.check_python()
        finally:
            sys.version_info = real
        self.assertEqual(status, doctor.FAIL)

    @unittest.skipIf(os.environ.get("DOTDIVE_DOCTOR"), "already running under doctor.py")
    def test_real_repo_from_another_directory(self):
        with tempfile.TemporaryDirectory() as elsewhere:
            p = subprocess.run([sys.executable, "-B", str(REPO / "doctor.py"), "--skip-swift"],
                               cwd=elsewhere, capture_output=True, text=True, timeout=600)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("OK: all required", p.stdout)


if __name__ == "__main__":
    unittest.main()
