from __future__ import annotations

import argparse
import importlib
import json
import pkgutil

from . import __version__, checks
from .core import Context, Finding


def load_checks():
    names = sorted(m.name for m in pkgutil.iter_modules(checks.__path__))
    return [importlib.import_module(f"{checks.__name__}.{name}") for name in names]


def check_id(module) -> str:
    return module.__name__.rsplit(".", 1)[1].replace("_", "-")


def main(argv: list[str] | None = None, ctx: Context | None = None) -> int:
    ap = argparse.ArgumentParser(prog="unattended-doctor", description="Find why an unattended agent went quiet. Read-only.")
    ap.add_argument("--list", action="store_true", help="list the checks and exit")
    ap.add_argument("--only", metavar="ID", action="append", help="run only this check (repeatable)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args(argv)

    modules = load_checks()
    if args.only:
        unknown = set(args.only) - {check_id(m) for m in modules}
        if unknown:
            ap.error(f"unknown check: {', '.join(sorted(unknown))}")
        modules = [m for m in modules if check_id(m) in args.only]
    if args.list:
        for m in modules:
            print(f"{check_id(m):22} {m.TITLE}")
        return 0

    ctx = ctx or Context()
    results = []
    for m in modules:
        try:
            found = list(m.run(ctx))
        except Exception as e:  # one broken check must not hide the others, or look like a pass
            found = [Finding(check_id(m), f"this check crashed: {type(e).__name__}: {e}")]
        results.append((m, found))

    if args.json:
        print(json.dumps([{"check": check_id(m), "title": m.TITLE, "fix": m.FIX, "source": m.SOURCE,
                           "findings": [vars(f) for f in found]} for m, found in results], ensure_ascii=False, indent=2))
    else:
        kinds = {k: sum(j.kind == k for j in ctx.jobs) for k in ("launchd", "cron", "pm2")}
        print("Looked at " + ", ".join(f"{n} {k}" for k, n in kinds.items()) + " jobs.\n")
        for m, found in results:
            worst = "FAIL" if any(f.level == "fail" for f in found) else "note" if found else "ok"
            print(f"{worst:4}  {check_id(m)}: {m.TITLE}")
            for f in found:
                print(f"        {f.where}: {f.detail}")
            if found:
                print(f"      fix: {m.FIX}\n      why: {m.SOURCE}")
    return int(any(f.level == "fail" for _, found in results for f in found))
