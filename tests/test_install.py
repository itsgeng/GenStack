"""Exercise the public installer in temporary user profiles."""
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
KEY = "max_concurrent_threads_per_session"


@unittest.skipIf(sys.version_info < (3, 11), "The installer requires Python 3.11+")
class Installer(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="genstack user ")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.env = dict(os.environ, HOME=temp.name, USERPROFILE=temp.name)
        self.env.pop("CODEX_HOME", None)
        self.config = self.home / ".codex" / "config.toml"
        self.skill = self.home / ".agents" / "skills" / "genstack"

    def install(self, *args, success=True):
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(ROOT / "install.py"), *args],
            env=self.env, cwd=self.home, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode == 0, success, result.stderr or result.stdout)
        return result.stdout if success else result.stderr

    def test_preview_then_install_and_repeat(self):
        self.assertIn("Dry run", self.install("--dry-run"))
        self.assertEqual(list(self.home.iterdir()), [])
        self.install()
        self.assertEqual(self.config.read_bytes(), f"[agents]\n{KEY} = 100\n".encode())
        for path in (ROOT / "genstack").rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                self.assertEqual((self.skill / path.relative_to(ROOT / "genstack")).read_bytes(),
                                 path.read_bytes())
        times = {p: p.stat().st_mtime_ns for p in self.home.rglob("*")}
        self.assertEqual(self.install().count("unchanged"), 2)
        self.assertEqual(times, {p: p.stat().st_mtime_ns for p in self.home.rglob("*")})

    def test_custom_codex_home_and_backups(self):
        custom = self.home / "custom codex"
        self.env["CODEX_HOME"] = str(custom)
        custom.mkdir()
        config = custom / "config.toml"
        old = b'# note\r\n[agents] # limits\r\nmax_threads = 3 # old\r\nmax_depth = 2\r\n'
        config.write_bytes(old)
        self.skill.mkdir(parents=True)
        (self.skill / "SKILL.md").write_text("personal edits")
        (self.skill / "extra").write_text("keep me")
        self.install("--dry-run")
        self.assertEqual(config.read_bytes(), old)
        self.assertEqual((self.skill / "SKILL.md").read_text(), "personal edits")
        self.install()
        self.assertFalse(self.config.exists())
        self.assertEqual(config.read_bytes(), old.replace(b"max_threads = 3", f"{KEY} = 100".encode()))
        self.assertEqual([p.read_bytes() for p in custom.glob("config.toml.genstack-*.bak")], [old])
        backup, = (self.home / ".agents" / "genstack-backups").glob("*/genstack")
        self.assertEqual((backup / "SKILL.md").read_text(), "personal edits")
        self.assertEqual((backup / "extra").read_text(), "keep me")
        self.assertFalse((self.skill / "extra").exists())
        self.assertEqual(self.install().count("unchanged"), 2)

    def test_preserve_comments_nested_tables_and_multiline_text(self):
        self.config.parent.mkdir()
        example = '# [agents]\nexample = """\n[agents]\nmax_threads = 25\n"""\n'
        nested = "\n[agents.worker]\nmax_threads = 3\n"
        for before, after in [
            (f"[agents]\n{KEY} = 3", f"[agents]\n{KEY} = 100"),
            (f"[agents]\n{KEY}=25 # note", f"[agents]\n{KEY}=100 # note"),
            ("[ agents ] # note\nmax_depth = 4", f"[ agents ] # note\n{KEY} = 100\nmax_depth = 4"),
            ("agents.max_threads = 25", f"agents.{KEY} = 100"),
            ("agents.max_depth = 3", "agents.max_depth = 3"),
            ("['agents']\n'max_threads' = 25", f"['agents']\n{KEY} = 100"),
            (f"[agents]\nmax_threads = 3 # note\n{KEY} = 25", f"[agents]\n # note\n{KEY} = 100"),
        ]:
            with self.subTest(config=before):
                self.config.write_bytes((example + before + nested).encode())
                self.install()
                prefix = f"agents.{KEY} = 100\n" if before == "agents.max_depth = 3" else ""
                self.assertEqual(self.config.read_bytes(), (prefix + example + after + nested).encode())

    def test_invalid_config_stops_before_skill_install(self):
        self.config.parent.mkdir()
        for data in (b"[agents\n", b"agents = 3", b"[agents]\nmax_threads=3\nmax_threads=25", b"\xff"):
            with self.subTest(data=data):
                self.config.write_bytes(data)
                self.assertIn("failed", self.install(success=False))
                self.assertEqual(self.config.read_bytes(), data)
                self.assertEqual(list(self.config.parent.iterdir()), [self.config])
                self.assertFalse(self.skill.exists())

    def test_failed_config_replace_restores_previous_skill(self):
        self.skill.mkdir(parents=True)
        (self.skill / "SKILL.md").write_text("local changes")
        self.config.parent.mkdir()
        old = b"[agents]\nmax_threads = 25\n"
        self.config.write_bytes(old)
        installer = runpy.run_path(str(ROOT / "install.py"))
        with patch.dict(os.environ, self.env, clear=True), redirect_stdout(io.StringIO()):
            with patch.object(Path, "replace", side_effect=PermissionError("file in use")):
                with self.assertRaisesRegex(PermissionError, "file in use"):
                    installer["install"](False)
        self.assertEqual((self.skill / "SKILL.md").read_text(), "local changes")
        self.assertEqual(self.config.read_bytes(), old)

    def test_linked_destinations_are_untouched(self):
        outside = self.home / "other"
        outside.mkdir()
        self.skill.parent.mkdir(parents=True)
        try:
            self.skill.symlink_to(outside, target_is_directory=True)
        except OSError as error:
            self.skipTest(f"Directory symlinks unavailable: {error}")
        self.assertIn("link", self.install(success=False))
        self.assertEqual(list(outside.iterdir()), [])
        self.assertFalse(self.config.exists())
        self.skill.unlink()
        self.config.parent.symlink_to(outside, target_is_directory=True)
        self.assertIn("link", self.install(success=False))
        self.assertEqual(list(outside.iterdir()), [])
        self.assertFalse(self.skill.exists())


if __name__ == "__main__":
    unittest.main()
