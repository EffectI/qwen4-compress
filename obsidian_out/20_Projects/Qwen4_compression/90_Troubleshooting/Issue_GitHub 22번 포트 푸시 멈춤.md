---
created: 2026-12-06
type: issue_log
component:
  - git
  - GitHub SSH
hardware:
  - DGX Spark
error_msg: "git push가 전송 89% 근처에서 멈추고 Broken pipe로 끊김"
status: solved
solution_summary: GitHub의 443 포트 SSH(ssh.github.com)로 푸시하도록 저장소 설정에 core.sshCommand를 넣음
---

# GitHub 22번 포트 푸시 멈춤

## 1. 증상
- 2026-12-05, `git push`가 인증은 통과하는데 전송 89% 근처에서 멈추고 끊겼다. 보낼 양은 1MB 미만이었다.
- 파이프라인의 자동 푸시도 `Broken pipe`로 실패했다 (`logs/pilot_pipeline.log`).

## 2. 시도한 해결책
- 기본 푸시 재시도, keep-alive를 켠 푸시: 같은 지점에서 실패.

## 3. 해결 방법
- 저장소 설정에만 넣었다(`~/.ssh`는 건드리지 않음).
```
git config core.sshCommand "ssh -p 443 -o HostName=ssh.github.com -o HostKeyAlias=github.com -o ServerAliveInterval=15"
```
- `HostKeyAlias=github.com`으로 이미 신뢰한 호스트 키를 그대로 쓴다.
- 이후 푸시는 모두 이 경로로 됐다. 22번 포트만 멈추는 원인은 확인하지 못했다.
