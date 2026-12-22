"""A process can be up for weeks and produce nothing. Only the last real output tells you it works."""

import json
import sqlite3
from datetime import datetime, time, timedelta

from ..core import Finding

TITLE = "each job produced something recently"
FIX = "find out why the output stopped. A green process list does not answer that."
SOURCE = "https://github.com/seunghyeon1004/unattended-agents#watch-outputs-not-processes"
CONFIG = ".config/unattended-agents/outputs.json"


def run(ctx):
    path = ctx.home / CONFIG
    if not path.exists():
        yield Finding(f"~/{CONFIG}", "not set up, so nothing watches your outputs", "note")
        return
    for entry in json.loads(path.read_text("utf-8")):
        name, limit = entry["name"], timedelta(hours=entry["max_age_hours"])
        try:
            last = _newest_file(ctx, entry["glob"]) if "glob" in entry else _newest_row(ctx, entry)
        except Exception as e:  # a source we cannot read is a finding, not a pass
            yield Finding(name, f"cannot read its output: {type(e).__name__}: {e}")
            continue
        if last is None:
            yield Finding(name, "has no output at all")
        elif ctx.now - last > limit:
            hours = (ctx.now - last).total_seconds() / 3600
            yield Finding(name, f"last output {last:%Y-%m-%d %H:%M}, {hours:.0f}h ago (limit {entry['max_age_hours']}h)")


def _newest_file(ctx, pattern):
    base = ctx.home if not pattern.startswith("/") else ctx.home.__class__("/")
    pattern = pattern[2:] if pattern.startswith("~/") else pattern.lstrip("/")
    stats = [p.stat() for p in base.glob(pattern) if p.is_file()]
    times = [s.st_mtime for s in stats if s.st_size]  # an empty file is a failed run, not an output
    return datetime.fromtimestamp(max(times)).astimezone() if times else None


def _newest_row(ctx, entry):
    db = entry["sqlite"].replace("~", str(ctx.home), 1)
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
    try:
        value = con.execute(entry["sql"]).fetchone()[0]
    finally:
        con.close()
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value).astimezone()
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if len(value) == 10:  # a bare date means some time that day, so count from its end
        parsed = datetime.combine(parsed.date(), time(23, 59))
    return parsed.astimezone()
