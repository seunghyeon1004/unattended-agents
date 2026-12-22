# Contributing

The most useful contribution is a failure that happened to you: an unattended agent that stopped, or did nothing, without an error.

## Add a check

1. Create `src/unattended_agents/checks/your_check.py`. The file name is the check's id.

   ```python
   """What goes wrong, in one or two sentences."""

   from ..core import Finding

   TITLE = "what is true when all is well"
   FIX = "what to do about it"
   SOURCE = "a manual page or URL that shows this really happens"


   def run(ctx):
       for job in ctx.jobs:
           if "--forever" in job.argv:
               yield Finding(job.name, "what you found")
   ```

   `ctx` has `jobs` (each with `kind`, `name`, `argv`, `env`, `scheduled` and `scripts`), `crontab`, `launchd_plists`, `launchd_status`, `pm2_apps`, `home`, `now` and `run(...)` for a read-only command. See `core.py`.

2. Add `fixtures/your-check/bad/` and `fixtures/your-check/good/`. In each, `home/` is a pretend home folder and `commands.json` maps a command line to its output. `{{HOME}}` in a file becomes the path of the pretend home.

3. Run `python -m unittest discover -s tests`. It finds your check by itself. The check must report something in `bad/` and nothing in `good/`.

Put the setup that looks similar and is fine into `good/`. That is what keeps false alarms out.

## Rules

- Checks only read. They never start, stop or edit a job, and never use the network.
- Never put the text of a script line into a finding. It can hold a token. Give the file and the line number.
- Standard library only, Python 3.9 and newer.
- If it can be deliberate, use `level="note"`.
- Remove names, paths and tokens from fixtures you take from your own machine.

Using an AI assistant is fine. Say so in the pull request, and run the check on a real case yourself.
