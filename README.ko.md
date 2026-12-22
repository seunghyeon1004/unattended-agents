# unattended-agents

[English](README.md)

예약해 둔 Claude Code나 Codex 작업이 소리 없이 멈췄을 때, 왜 멈췄는지 찾아 줍니다.

`unattended-doctor`는 launchd 작업, crontab, pm2 앱, 그리고 거기서 부르는 스크립트를 읽습니다. 그중에서 오류도 남기지 않고 실패한다고 알려진 설정을 찾아 알려 줍니다. 아무것도 바꾸거나 보내지 않습니다. Python 3.9 이상이면 되고 다른 의존성은 없습니다.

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

`FAIL`이 하나라도 나오면 종료 코드가 1이므로 이 점검도 예약해서 돌릴 수 있습니다. `--json`을 붙이면 같은 결과를 프로그램이 읽을 수 있게 내보냅니다. `--only <id>`를 쓰면 검사 하나만 돌립니다.

## 검사 항목

| 검사 | 생기는 문제 |
| --- | --- |
| `stale-output` | 프로세스는 떠 있는데 며칠째 결과물이 없습니다. |
| `stdin-in-loop` | `while read` 안에 넣은 `codex exec`가 남은 목록을 다 읽어 버립니다. 한 건만 처리하고 종료 코드 0으로 끝납니다. `claude -p`도 목록을 파이프로 넘기면 똑같습니다. `done < file`로 넘기면 끝까지 돌지만 호출할 때마다 목록 전체를 함께 받습니다. |
| `no-timeout` | 호출 하나가 멈춘 채 끝나지 않습니다. 그 실행이 끝날 때까지 launchd는 다음 실행을 모두 건너뜁니다. |
| `scheduler-path` | launchd와 cron은 셸 프로필을 읽지 않습니다. 그래서 `claude`를 불러도 "command not found"가 납니다. |
| `claude-is-error` | 로그인에 실패해도 JSON에는 `subtype: "success"`라고 나옵니다. 실패했는지는 `is_error`를 봐야만 알 수 있습니다. |
| `claude-user-setup` | `claude -p`는 내가 쓰는 플러그인과 훅, CLAUDE.md까지 불러옵니다. 플러그인을 하나 설치하면 예약 작업의 동작도 달라집니다. 참고(`note`)로만 알리고 실패로 치지 않습니다. |
| `cron-percent` | crontab에 `%`를 이스케이프하지 않고 쓰면 명령이 거기서 끊깁니다. `date +%F`가 흔한 예입니다. |
| `launchd-not-loaded` | plist는 LaunchAgents에 있는데 launchd에 로드되지 않았습니다. |
| `launchd-last-exit` | 마지막 실행이 실패했습니다. launchd는 알고 있지만 아무에게도 알리지 않습니다. |
| `pm2-not-saved` | 앱은 돌고 있는데 `pm2 save` 목록에 없습니다. 다음에 재부팅하면 사라집니다. |

스크립트를 텍스트로만 읽기 때문에 문제를 놓칠 수도 있고, 일부러 그렇게 해 둔 것을 문제라고 할 수도 있습니다. 작업이 부르는 스크립트를 읽고, 그것이 셸 스크립트면 그 안에 적힌 스크립트까지 읽습니다. 더 깊이 들어가지는 않습니다. systemd는 아직 지원하지 않습니다.

## 프로세스가 아니라 결과물을 봅니다

프로세스 목록이 온통 초록색이면 무언가 돌고 있기는 합니다. 그렇다고 제 일을 하고 있다는 뜻은 아닙니다. 작업마다 결과물이 어디에 쌓이는지 `~/.config/unattended-agents/outputs.json`에 적어 둡니다.

```json
[
  { "name": "daily report", "glob": "~/reports/*.md", "max_age_hours": 26 },
  { "name": "posts", "sqlite": "~/bot/bot.db", "sql": "select max(posted_at) from posts", "max_age_hours": 12 }
]
```

빈 파일은 결과물로 치지 않습니다. 데이터베이스는 읽기 전용으로 엽니다. 쿼리는 ISO 형식 시각이나 Unix 시각을 하나만 돌려줘야 합니다.

## Claude Code에서 쓰기

```sh
claude plugin marketplace add seunghyeon1004/unattended-agents
claude plugin install unattended-agents@unattended-agents
```

설치한 뒤 밤에 도는 작업이 왜 멈췄는지 Claude Code에 물어보면 됩니다. 스킬이 `unattended-doctor`를 돌리고, 찾은 문제가 맞는지 스크립트를 열어 하나씩 확인합니다. 작업을 고치기 전에는 먼저 허락을 구합니다.

## 검사 추가하기

혼자 돌던 에이전트가 위 표에 없는 방식으로 실패한 적이 있다면 검사로 만들 수 있습니다. 검사 하나는 작은 Python 파일 하나입니다. 여기에 반드시 잡아야 하는 `bad/` 픽스처와 잡으면 안 되는 `good/` 픽스처를 함께 넣습니다. 자세한 순서는 [CONTRIBUTING.md](CONTRIBUTING.md)에 있습니다. 코드를 쓰고 싶지 않다면 [이슈를 열어](https://github.com/seunghyeon1004/unattended-agents/issues/new) 무슨 일이 있었는지 적어 주면 됩니다.

MIT
