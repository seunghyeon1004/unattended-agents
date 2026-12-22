"""`claude -p` loads your own plugins, hooks and CLAUDE.md. Installing a plugin for yourself changes what your jobs do."""

import re

from ..core import Finding, headless_calls

TITLE = "jobs do not pick up your personal Claude Code setup"
FIX = "pin what the job loads: --setting-sources, --settings, --safe-mode, or --bare (which needs ANTHROPIC_API_KEY)."
SOURCE = "https://code.claude.com/docs/en/headless"

PINNED = re.compile(r"--(?:bare|safe-mode|setting-sources|settings)\b")


def run(ctx):
    seen = set()
    for job in ctx.jobs:
        for s in job.scripts:
            if s.path in seen:
                continue
            seen.add(s.path)
            for n, command in headless_calls(s):
                if re.search(r"\bclaude\b", command) and not PINNED.search(command):
                    yield Finding(f"{s.path}:{n}", f"loads whatever you have installed (job {job.name})", "note")
