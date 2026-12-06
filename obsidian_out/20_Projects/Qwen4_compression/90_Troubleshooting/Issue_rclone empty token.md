---
created: 2026-12-06
type: issue_log
component:
  - rclone
  - Google Drive
hardware:
  - DGX Spark
error_msg: "failed to create oauth client: empty token found - please run rclone config reconnect gdrive:"
status: solved
solution_summary: rclone config reconnect gdrive: 로 로그인만 다시 함
---

# rclone empty token

## 1. 증상
- `rclone config`를 다시 실행하니 `gdrive`가 이미 있다고 나왔다.
- `rclone lsd gdrive:`는 `empty token found`로 실패했다.
- `rclone config show`로 보니 `gdrive`는 `type = drive`, `scope = drive`로 저장돼 있고 토큰만 없었다. 앞선 설정이 로그인 직전에 끝난 상태였다.

## 2. 시도한 해결책
- 리모트를 지우고 다시 만드는 것은 필요 없었다.

## 3. 해결 방법
- `rclone config reconnect gdrive:`를 실행해 로그인만 다시 했다.
- 이 장비는 SSH로 접속하는 화면 없는 장비라 브라우저 로그인은 PC 쪽에서 한다.
- 로그인 뒤 `rclone lsf 'gdrive:DriveSyncFiles(Obsidian)/pyo/20_Projects'`로 볼트 폴더가 보였다.

## 4. 남은 것
- 같은 설정 시도에서 `drive`라는 이름의 리모트가 종류 `fichier`로 잘못 만들어져 남아 있다. `rclone config delete drive`로 지울 수 있다.

관련: [[rclone (Google Drive 업로드)]]
