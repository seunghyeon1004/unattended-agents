"""Inside `while read`, a command that reads stdin eats the rest of the list. The loop ends after one item, with exit 0."""

import re

from ..core import Finding, shell_commands

TITLE = "loops over a list reach the end of the list"
FIX = "add < /dev/null to the command inside the loop (or ssh -n, ffmpeg -nostdin)."
SOURCE = "https://mywiki.wooledge.org/BashFAQ/089"

LOOP = re.compile(r"\bwhile\b.*\bread\b(?!.*\s-u)")
EATS = re.compile(r"\bclaude\b(?=[^|;&]*\s(?:-p|--print)\b)|\bcodex\s+(?:[^|;&]*\s)?exec\b|(?:^|[\s;&(])ssh\s(?!.*\s-n\b)(?!-n\b)|(?:^|[\s;&(])ffmpeg\s(?!.*-nostdin)")


def run(ctx):
    seen = set()
    for job in ctx.jobs:
        for s in job.scripts:
            if not s.is_shell or s.path in seen:
                continue
            seen.add(s.path)
            depth = 0  # inside a `while read`, counting nested loops
            for n, command in shell_commands(s.text):
                opens = len(re.findall(r"(?:^|[;&|]\s*|\s)(?:while|until|for)\s", command))
                body = command
                if depth == 0:
                    m = LOOP.search(command)
                    if not m:
                        continue
                    body = command[m.end():]
                depth = max(depth + opens - len(re.findall(r"\bdone\b", command)), 0)
                m = EATS.search(re.sub(r"\bdone\b.*", "", body))
                if m and "<" not in body[m.start():].split("done")[0] and not re.search(r"\|\s*$", body[: m.start()].rstrip(" (")):
                    yield Finding(f"{s.path}:{n}", f"{m.group().split()[0]} reads the list that the loop is reading (job {job.name})")
