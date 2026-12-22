"""In a crontab, % means a newline unless it is escaped. `date +%F` cuts the command short."""

import re

from ..core import Finding

TITLE = "cron runs the whole command"
FIX = "write \\% instead of %, or move the command into a script."
SOURCE = "man 5 crontab"


def run(ctx):
    for n, command in ctx.crontab:
        if re.search(r"(?<!\\)%", command):
            yield Finding(f"crontab:{n}", "has an unescaped %, so cron drops everything after it")
