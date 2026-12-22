"""launchd keeps the last exit status and tells nobody about it."""

from ..core import Finding

TITLE = "the last run of each launchd job succeeded"
FIX = "read the job's StandardErrorPath log. If it has none, add one."
SOURCE = "man launchctl (list: the second column is the last exit status, negative for a signal)"


def run(ctx):
    for label in ctx.launchd_plists:
        status = ctx.launchd_status.get(label, "0")
        if status not in ("0", "-", "-15"):  # 15 is how launchd itself stops a job, for example on a restart
            what = f"was killed by signal {status[1:]}" if status.startswith("-") else f"exited with {status}"
            yield Finding(label, f"last run {what}")
