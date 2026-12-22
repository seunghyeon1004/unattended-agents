"""Every check must fire on fixtures/<id>/bad and stay quiet on fixtures/<id>/good."""

import contextlib
import io
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from unattended_agents.checks import scheduler_path, stale_output, stdin_in_loop  # noqa: E402
from unattended_agents.cli import check_id, load_checks, main  # noqa: E402
from unattended_agents.core import Context  # noqa: E402


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / "home"
        self.home.mkdir()

    def fixture(self, check, kind):
        source = ROOT / "fixtures" / check / kind
        shutil.rmtree(self.home)
        shutil.copytree(source / "home", self.home) if (source / "home").exists() else self.home.mkdir()
        for f in self.home.rglob("*"):
            if f.is_file() and b"{{HOME}}" in (raw := f.read_bytes()):
                f.write_bytes(raw.replace(b"{{HOME}}", str(self.home).encode()))
        outputs = json.loads((source / "commands.json").read_text("utf-8"))
        return Context(self.home, lambda *argv: outputs.get(" ".join(argv), ""), "darwin")

    def script(self, text, argv=None):
        """A context with one scheduled job that runs `text`."""
        path = self.home / "job.sh"
        path.write_text("#!/bin/bash\n" + text)
        return Context(self.home, lambda *a: f"0 7 * * * {argv or path}\n" if a[0] == "crontab" else "", "linux")


class Fixtures(Case):
    def test_every_check(self):
        for module in load_checks():
            name = check_id(module)
            with self.subTest(name):
                self.assertTrue(module.TITLE and module.FIX and module.SOURCE and module.__doc__)
                self.assertTrue(list(module.run(self.fixture(name, "bad"))), "found nothing in bad/")
                self.assertEqual(list(module.run(self.fixture(name, "good"))), [])

    def test_no_orphan_fixtures(self):
        self.assertEqual({p.name for p in (ROOT / "fixtures").iterdir() if p.is_dir()}, {check_id(m) for m in load_checks()})


class Loops(Case):
    def fires(self, text):
        return bool(list(stdin_in_loop.run(self.script(text))))

    def test_shapes(self):
        self.assertTrue(self.fires('cat l | while read x; do claude -p "$x"; done\n'))
        self.assertTrue(self.fires('while read h; do\n  for i in 1 2; do\n    ssh "$h" uptime\n  done\ndone < hosts\n'))
        self.assertTrue(self.fires('while read f; do\n  if true; then\n    ffmpeg -i "$f" out.mp4\n  fi\ndone < l\n'))
        self.assertFalse(self.fires('while read h; do ssh -n "$h" uptime; done < hosts\n'))
        self.assertFalse(self.fires('while read h; do echo "$h"; done < hosts\nssh box uptime\n'))
        self.assertFalse(self.fires('while read -u 3 h; do ssh "$h" uptime; done 3< hosts\n'))
        self.assertFalse(self.fires('while read x; do\n  echo "$x" | claude -p "sum up"\ndone < l\n'))
        self.assertFalse(self.fires('while true; do claude -p "tick"; sleep 60; done\n'))


class Path_(Case):
    def test_inline_and_login_shell(self):
        self.assertTrue(list(scheduler_path.run(self.script("", "claude plugin update --all"))))
        self.assertFalse(list(scheduler_path.run(self.script("", "/opt/homebrew/bin/claude plugin update"))))
        self.assertFalse(list(scheduler_path.run(self.script('# claude -p is called elsewhere\necho "ask claude nicely"\n'))))


class Outputs(Case):
    now = datetime(2026, 1, 10, 12, 0, tzinfo=timezone.utc)

    def check(self, entry):
        config = self.home / stale_output.CONFIG
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text(json.dumps([{"name": "x", "max_age_hours": 24, **entry}]))
        return [f.detail for f in stale_output.run(Context(self.home, lambda *a: "", "linux", self.now))]

    def write(self, name, hours_ago, text="done"):
        path = self.home / name
        path.write_text(text)
        stamp = (self.now - timedelta(hours=hours_ago)).timestamp()
        os.utime(path, (stamp, stamp))

    def test_files(self):
        self.write("old.md", 30)
        self.assertIn("30h ago", self.check({"glob": "~/*.md"})[0])
        self.write("empty.md", 1, "")
        self.assertIn("30h ago", self.check({"glob": "~/*.md"})[0], "an empty file is not an output")
        self.write("new.md", 1)
        self.assertEqual(self.check({"glob": f"{self.home}/*.md"}), [])

    def test_database(self):
        db = self.home / "bot.db"
        with contextlib.closing(sqlite3.connect(db)) as con, con:
            con.execute("create table posts (at)")
            con.execute("insert into posts values ('2026-01-10T02:00:00Z')")
        entry = {"sqlite": "~/bot.db", "sql": "select max(at) from posts"}
        self.assertEqual(self.check(entry), [])
        self.assertIn("cannot read", self.check({**entry, "sql": "select max(at) from gone"})[0])


class Cli(Case):
    def cli(self, ctx, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(list(argv), ctx)
        return code, out.getvalue()

    def test_exit_code(self):
        self.assertEqual(self.cli(self.fixture("cron-percent", "bad"), "--only", "cron-percent")[0], 1)
        self.assertEqual(self.cli(self.fixture("cron-percent", "good"), "--only", "cron-percent")[0], 0)
        self.assertEqual(self.cli(self.fixture("claude-user-setup", "bad"), "--only", "claude-user-setup")[0], 0, "a note is not a failure")

    def test_never_prints_script_text(self):
        ctx = self.script('export TOKEN=hunter2; claude -p "hunter2" --output-format json | jq .subtype\n')
        self.assertNotIn("hunter2", self.cli(ctx)[1] + self.cli(ctx, "--json")[1])

    def test_crashing_check_is_reported(self):
        config = self.home / stale_output.CONFIG
        config.parent.mkdir(parents=True)
        config.write_text("not json")
        code, out = self.cli(Context(self.home, lambda *a: "", "linux"), "--only", "stale-output")
        self.assertEqual(code, 1)
        self.assertIn("crashed", out)


if __name__ == "__main__":
    unittest.main()
