"""When sign-in or the API fails, `claude -p --output-format json` reports is_error: true and still says subtype: "success"."""

import re

from ..core import Finding

TITLE = "a failed Claude run is not read as a success"
FIX = "test is_error (and the exit code), not subtype."
SOURCE = "https://code.claude.com/docs/en/headless"


def run(ctx):
    seen = set()
    for job in ctx.jobs:
        for s in job.scripts:
            if s.path in seen:
                continue
            seen.add(s.path)
            if re.search(r"\bclaude\b", s.text) and "subtype" in s.text and "is_error" not in s.text:
                line = s.text[: s.text.index("subtype")].count("\n") + 1
                yield Finding(f"{s.path}:{line}", f"reads subtype but never is_error (job {job.name})")
