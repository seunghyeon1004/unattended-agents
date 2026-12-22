"""launchd skips a start while the previous run is still going, so one hung agent call cancels every later run."""

import re

from ..core import Finding, headless_calls

TITLE = "a hung agent call cannot block the schedule"
FIX = "wrap the call in timeout (macOS: brew install coreutils), or pass timeout= to subprocess.run."
SOURCE = "man launchd.plist (StartInterval: an interval that fires while the job is running is missed)"


def run(ctx):
    seen = set()
    for job in ctx.jobs:
        if not job.scheduled:
            continue
        for s in job.scripts:
            if s.path in seen:
                continue
            seen.add(s.path)
            if s.is_shell and re.search(r"\bulimit\s+-t\b|\bg?timeout\b", s.text):
                continue
            for n, _ in headless_calls(s):
                yield Finding(f"{s.path}:{n}", f"no time limit on the agent call (job {job.name})")
            if s.path.suffix == ".py" and re.search(r"[\"'/](?:claude|codex)[\"']", s.text) and "subprocess" in s.text and "timeout" not in s.text:
                yield Finding(str(s.path), f"starts an agent through subprocess with no timeout (job {job.name})")
