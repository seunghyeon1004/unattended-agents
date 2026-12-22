# unattended-agents

Your scheduled Claude Code or Codex job stopped, and nothing told you. This finds out why.

[한국어](README.ko.md)

`unattended-doctor` reads your launchd jobs, crontab, pm2 apps and the scripts they call. It reports the setups that are known to fail without an error. It changes nothing, sends nothing and has no dependencies beyond Python 3.9.

```sh
uvx --from git+https://github.com/seunghyeon1004/unattended-agents unattended-doctor
```

```text
Looked at 4 launchd, 2 cron, 3 pm2 jobs.

...
ok    pm2-not-saved: pm2 will bring every app back after a reboot
FAIL  stdin-in-loop: commands inside a loop leave the loop's list alone
        /Users/me/bots/write.sh:9: codex reads the list that the loop is reading (job com.example.write)
      fix: add < /dev/null to the command inside the loop (or ssh -n, ffmpeg -nostdin).
      why: https://mywiki.wooledge.org/BashFAQ/089
```

The exit code is 1 if anything failed, so you can schedule the doctor too. `--json` gives the same result to a program. `--only <id>` runs one check.

## What it checks

| Check | What goes wrong |
| --- | --- |
| `stale-output` | The process is up and has produced nothing for days. |
| `stdin-in-loop` | `codex exec` inside `while read` swallows the rest of the list: one item is done, exit 0. `claude -p` does the same when the list is piped in. With `done < file` it is given the whole list on every call. |
| `no-timeout` | One call hangs. launchd skips every later start while that run is still going. |
| `scheduler-path` | launchd and cron do not read your shell profile, so `claude` is "command not found". |
| `claude-is-error` | Sign-in fails, and the JSON still says `subtype: "success"`. Only `is_error` tells you. |
| `claude-user-setup` | `claude -p` loads your own plugins, hooks and CLAUDE.md, so installing one changes your jobs. A note, not a failure. |
| `cron-percent` | An unescaped `%` in a crontab ends the command. `date +%F` is the usual one. |
| `launchd-not-loaded` | The plist is in LaunchAgents and launchd never loaded it. |
| `launchd-last-exit` | The last run failed. launchd knows and tells nobody. |
| `pm2-not-saved` | The app is running and is missing from `pm2 save`, so the next reboot loses it. |

It reads scripts as text, so it can miss a problem or flag something you did on purpose. It follows a job to its script and, if that is a shell script, to the scripts it names. It goes no further. systemd is not covered yet.

## Watch outputs, not processes

A green process list says that something is running. It does not say that it works. Tell the doctor where each job's results land, in `~/.config/unattended-agents/outputs.json`:

```json
[
  { "name": "daily report", "glob": "~/reports/*.md", "max_age_hours": 26 },
  { "name": "posts", "sqlite": "~/bot/bot.db", "sql": "select max(posted_at) from posts", "max_age_hours": 12 }
]
```

Empty files do not count. Databases are opened read-only. The query should return one ISO time or Unix time.

## Use it from Claude Code

```sh
claude plugin marketplace add seunghyeon1004/unattended-agents
claude plugin install unattended-agents@unattended-agents
```

Then ask why your nightly job stopped. The skill runs the doctor, confirms each finding in your script and asks before it changes a job.

## Add a check

Has an unattended agent failed on you in a way that is not in the table? One check is one small Python file, plus a `bad/` fixture it must catch and a `good/` one it must leave alone. [CONTRIBUTING.md](CONTRIBUTING.md) has the steps. If you would rather not write code, [open an issue](https://github.com/seunghyeon1004/unattended-agents/issues/new) with what happened.

MIT
