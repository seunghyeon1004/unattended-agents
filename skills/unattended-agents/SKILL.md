---
name: unattended-agents
description: Diagnose or set up Claude Code and Codex jobs that run with nobody watching (launchd, cron, pm2, claude -p, codex exec). Use when a scheduled agent stopped, hangs, processes only the first item, reports success but produced nothing, or did not come back after a reboot, and before scheduling a new one.
allowed-tools: Bash("${CLAUDE_PLUGIN_ROOT}/skills/unattended-agents/doctor.sh" *)
---

# Unattended agents

## Start with the doctor

Run `"${CLAUDE_PLUGIN_ROOT}/skills/unattended-agents/doctor.sh" --json`. It only reads. It looks at the user's launchd jobs, crontab, pm2 apps and the scripts they call, and returns findings with a fix and a source for each.

A finding is a lead. Open the script at the line it names and confirm the problem before you say it is one. `note` findings can be deliberate.

Report what you confirmed, then propose the fix. Editing, reloading or restarting a scheduled job changes something that runs without the user, so get their yes first. Do not start a job by hand to test it if it publishes, sends or pays.

## When a job "stopped"

1. Find when it last produced its real output: the newest file, row or post. Process status and exit codes come second.
2. Read the log around that time, not the end of the log.
3. Reproduce with the scheduler's environment, not your shell: `env -i HOME="$HOME" PATH=/usr/bin:/bin:/usr/sbin:/sbin /bin/bash job.sh < /dev/null`.
4. After the fix, wait for one scheduled run to produce output. A manual run does not test the schedule.

## When you write a new job

- Set PATH in the script. Launchd and cron do not read your shell profile.
- Give each agent call `< /dev/null` and a time limit.
- For `claude -p --output-format json`, test the exit code and `is_error`. `subtype` can say `success` when sign-in failed.
- Pin what `claude -p` loads (`--setting-sources`, `--settings`, `--safe-mode`), or your own plugins and hooks run inside the job.
- Do not schedule lasting work with an in-session cron. It belongs to that session.
- If a publish or payment times out, the outcome is unknown. Check the other side before you send again.
- Add the job's output to `~/.config/unattended-agents/outputs.json`, so the doctor can tell when it goes quiet.
