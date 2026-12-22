"""A plist in ~/Library/LaunchAgents does nothing until launchd has loaded it."""

from ..core import Finding

TITLE = "launchd has loaded every LaunchAgent you installed"
FIX = "launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/<label>.plist, or launchctl disable it if it is meant to be off."
SOURCE = "man launchctl"


def run(ctx):
    if not ctx.launchd_status:
        return
    for label in ctx.launchd_plists:
        if label not in ctx.launchd_status:
            yield Finding(label, "has a plist but is not loaded, so it never runs")
