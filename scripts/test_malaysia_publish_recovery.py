import subprocess
import tempfile
import unittest
from pathlib import Path


GUARD = Path(__file__).with_name("check_malaysia_issue_unpublished.sh").resolve()


class PublishRecoveryTests(unittest.TestCase):
    def test_checks_current_main_even_from_stale_checkout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            origin = root / "origin"
            origin.mkdir()

            def git(cwd, *args):
                return subprocess.run(
                    ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
                )

            git(origin, "init", "-b", "main")
            git(origin, "-c", "user.name=Test", "-c", "user.email=test@example.test",
                "commit", "--allow-empty", "-m", "Initial")
            git(root, "clone", str(origin), "runner")
            runner = root / "runner"

            def guard(date):
                return subprocess.run(["bash", str(GUARD), date], cwd=runner,
                                      capture_output=True, text=True)

            self.assertEqual(guard("2026-12-05").returncode, 0)
            self.assertNotEqual(guard("../invalid").returncode, 0)
            news = origin / "news/malaysia"
            news.mkdir(parents=True)
            for date, extension in (("2026-12-05", "md"), ("2026-12-06", "html")):
                issue = news / f"{date}.{extension}"
                issue.write_text("already published", encoding="utf-8")
                git(origin, "add", str(issue))
                git(origin, "-c", "user.name=Test", "-c", "user.email=test@example.test",
                    "commit", "-m", "Publish issue")
                blocked = guard(date)
                self.assertNotEqual(blocked.returncode, 0)
                self.assertIn("already exists on main", blocked.stdout)
            git(runner, "remote", "set-url", "origin", str(root / "missing"))
            self.assertNotEqual(guard("2026-12-07").returncode, 0)
