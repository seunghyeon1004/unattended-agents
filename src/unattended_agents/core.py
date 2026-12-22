"""What the machine is set up to run, in a form every check can read."""

from __future__ import annotations

import json
import os
import plistlib
import re
import shlex
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime
from functools import cached_property
from pathlib import Path

SCRIPT_SUFFIXES = {".sh", ".bash", ".zsh", ".command", ".py", ".js", ".mjs", ".cjs", ".ts"}
MAX_SCRIPT_BYTES = 300_000


@dataclass(frozen=True)
class Finding:
    where: str  # a job name, a file:line or a config entry. Never the text of a line: it may hold a secret.
    detail: str
    level: str = "fail"  # "fail" sets the exit code, "note" does not


@dataclass(frozen=True)
class Script:
    path: Path
    text: str

    @property
    def is_shell(self) -> bool:
        first = self.text.split("\n", 1)[0]
        return self.path.suffix in {".sh", ".bash", ".zsh", ".command"} or bool(
            re.match(r"#!.*\b(ba|z|da|k)?sh\b", first)
        )


@dataclass
class Job:
    kind: str  # "launchd", "cron" or "pm2"
    name: str
    argv: list[str]
    env: dict[str, str] = field(default_factory=dict)
    scheduled: bool = False  # runs at set times, as opposed to staying up
    scripts: list[Script] = field(default_factory=list)


class Context:
    """Everything a check may look at. Tests replace `home` and `run`."""

    def __init__(self, home: Path | None = None, run=None, system: str | None = None, now: datetime | None = None):
        self.home = Path(home or Path.home())
        self.run = run or _run
        self.system = system or sys.platform
        self.now = now or datetime.now().astimezone()

    @cached_property
    def jobs(self) -> list[Job]:
        return [*self.launchd_jobs, *self.cron_jobs, *self.pm2_jobs]

    # launchd -----------------------------------------------------------------

    @cached_property
    def launchd_plists(self) -> dict[str, dict]:
        """Your own LaunchAgents that are not switched off, by label."""
        if self.system != "darwin":
            return {}
        off = set(re.findall(r'"([^"]+)" => (?:disabled|true)', self.run("launchctl", "print-disabled", f"gui/{_uid()}")))
        found = {}
        for path in sorted((self.home / "Library/LaunchAgents").glob("*.plist")):
            try:
                data = plistlib.loads(path.read_bytes())
            except Exception:  # not a plist launchd could load either
                continue
            label = data.get("Label", path.stem)
            runs = data.get("ProgramArguments") or data.get("Program")  # some apps leave empty plists behind
            if runs and not data.get("Disabled") and label not in off:
                found[label] = data
        return found

    @cached_property
    def launchd_status(self) -> dict[str, str]:
        """Label to last exit status, for every job launchd has loaded."""
        rows = (line.split("\t") for line in self.run("launchctl", "list").splitlines()[1:])
        return {row[2]: row[1] for row in rows if len(row) == 3}

    @cached_property
    def launchd_jobs(self) -> list[Job]:
        jobs = []
        for label, data in self.launchd_plists.items():
            argv = [str(a) for a in data.get("ProgramArguments") or [data.get("Program", "")]]
            env = {str(k): str(v) for k, v in (data.get("EnvironmentVariables") or {}).items()}
            scheduled = "StartInterval" in data or "StartCalendarInterval" in data
            jobs.append(Job("launchd", label, argv, env, scheduled, self._scripts(argv)))
        return jobs

    # cron --------------------------------------------------------------------

    @cached_property
    def crontab(self) -> list[tuple[int, str]]:
        """(line number, command) for each entry, without the five time fields."""
        out = []
        for n, line in enumerate(self.run("crontab", "-l").splitlines(), 1):
            m = re.match(r"\s*(?:@\w+|(?:[^\s#=]+\s+){4}[^\s=]+)\s+(.+)", line)
            if m and not line.lstrip().startswith("#"):
                out.append((n, m.group(1)))
        return out

    @cached_property
    def cron_jobs(self) -> list[Job]:
        env = dict(re.findall(r"^\s*(\w+)\s*=\s*(.*)$", self.run("crontab", "-l"), re.M))
        return [
            Job("cron", f"crontab:{n}", ["/bin/sh", "-c", cmd], env, True, self._scripts(_split(cmd)))
            for n, cmd in self.crontab
        ]

    # pm2 ---------------------------------------------------------------------

    @cached_property
    def pm2_apps(self) -> list[dict]:
        text = self.run("pm2", "jlist")
        start = text.find("[{")  # pm2 may print notices before the JSON
        try:
            return json.loads(text[start:]) if start >= 0 else []
        except ValueError:
            return []

    @cached_property
    def pm2_jobs(self) -> list[Job]:
        return [
            Job("pm2", a.get("name", "?"), argv := [(a.get("pm2_env") or {}).get("pm_exec_path", "")], {}, False, self._scripts(argv))
            for a in self.pm2_apps
        ]

    # scripts -----------------------------------------------------------------

    def _scripts(self, argv: list[str]) -> list[Script]:
        """Script files named in a command, and the ones those name in turn."""
        words = [w for a in argv for w in ([a] if " " not in a else _split(a))]
        first = [s for w in words if (s := self._load(w))]
        nested = [s for f in first if f.is_shell for w in _split(f.text) if (s := self._load(w))]
        return list({s.path: s for s in [*first, *nested]}.values())

    def _load(self, word: str) -> Script | None:
        word = re.sub(r"^(~|\$HOME|\$\{HOME\})(?=/)", str(self.home), word)
        path = Path(word)
        try:
            if not word.startswith("/") or not path.is_file() or path.stat().st_size > MAX_SCRIPT_BYTES:
                return None
            raw = path.read_bytes()
        except OSError:
            return None
        if path.suffix not in SCRIPT_SUFFIXES and not raw.startswith(b"#!"):
            return None
        return Script(path, raw.decode("utf-8", "replace"))


def shell_commands(text: str):
    """(line number, command) with comments dropped and backslash continuations joined."""
    held, start = "", 0
    for n, line in enumerate(text.splitlines(), 1):
        if not held:
            start = n
            if line.lstrip().startswith("#"):
                continue
        if line.endswith("\\"):
            held += line[:-1] + " "
            continue
        yield start, held + line
        held = ""
    if held:
        yield start, held


HEADLESS = re.compile(r"\bclaude\b(?=[^\n|;&]*\s(?:-p|--print)\b)|\bcodex\s+(?:[^\n|;&]*\s)?exec\b")


def headless_calls(script: Script):
    """(line number, command) for each `claude -p` or `codex exec` in a shell script."""
    if script.is_shell:
        yield from ((n, c) for n, c in shell_commands(script.text) if HEADLESS.search(c))


def _split(text: str) -> list[str]:
    try:
        return shlex.split(text, comments=True)
    except ValueError:  # unbalanced quotes, usually a heredoc or an apostrophe
        return re.findall(r"[^\s\"'();]+", text)


def _uid() -> int:
    return os.getuid() if hasattr(os, "getuid") else 0


def _run(*argv: str) -> str:
    try:
        done = subprocess.run(argv, capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout
