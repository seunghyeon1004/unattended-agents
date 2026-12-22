"""After a reboot pm2 brings back only what was in the last `pm2 save`."""

import json

from ..core import Finding

TITLE = "pm2 will bring every app back after a reboot"
FIX = "run pm2 save. If nothing starts pm2 at boot, run pm2 startup too."
SOURCE = "https://pm2.keymetrics.io/docs/usage/startup/"


def run(ctx):
    running = {a.get("name") for a in ctx.pm2_apps if (a.get("pm2_env") or {}).get("status") == "online"}
    if not running:
        return
    try:
        saved = {a.get("name") for a in json.loads((ctx.home / ".pm2/dump.pm2").read_text("utf-8"))}
    except (OSError, ValueError):
        yield Finding("pm2", "has no readable ~/.pm2/dump.pm2, so a reboot loses every app")
        return
    for name in sorted(running - saved):
        yield Finding(name, "is running but is not in ~/.pm2/dump.pm2")
