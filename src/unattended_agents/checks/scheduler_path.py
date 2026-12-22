"""launchd and cron start jobs with a bare PATH, so a tool that works in your terminal is not found."""

import re

from ..core import Finding, shell_commands

TITLE = "jobs can find the tools they call"
FIX = "call the tool by its full path, or set PATH at the top of the script."
SOURCE = "man launchd.plist (EnvironmentVariables), man 5 crontab (PATH)"

TOOLS = r"claude|codex|node|npx|npm|pnpm|bun|uv|uvx|pm2|gh|brew|ffmpeg|jq"
CALL = re.compile(rf"(?:^|[;&|(`]|\b(?:exec|then|do|else|time|nohup)\s|\btimeout\s+\S+\s)\s*({TOOLS})\s")
SETS_PATH = re.compile(r"(?:^|\s|;)(?:export\s+)?PATH=|brew shellenv|nvm\.sh|(?:source|\.)\s+\S*(?:profile|zshrc|bashrc|zshenv)", re.M)


def run(ctx):
    for job in ctx.jobs:
        if job.kind == "pm2" or "PATH" in job.env or _login_shell(job.argv):
            continue
        if any(SETS_PATH.search(s.text) for s in job.scripts) or SETS_PATH.search(" ".join(job.argv)):
            continue
        inline = " ".join(job.argv[2:]) if job.argv[1:2] in (["-c"],) else ""
        for tool in sorted(set(CALL.findall(inline))):
            yield Finding(job.name, f"calls {tool} without a path")
        for s in job.scripts:
            if s.is_shell:
                for n, command in shell_commands(s.text):
                    for tool in CALL.findall(command):
                        yield Finding(f"{s.path}:{n}", f"calls {tool} without a path (job {job.name})")


def _login_shell(argv):
    return any(re.fullmatch(r"-[a-z]*l[a-z]*|--login", a) for a in argv[1:3])
