---
subject: rclone (Google Drive 업로드)
category: SKILL
up: "[[_Skill MOC]]"
type: 도구
tags:
  - 지식/도구
  - rclone
  - Obsidian
created: 2026-12-06
link: https://rclone.org/drive/
project: "[[Qwen4_compression]]"
---

# rclone (Google Drive 업로드)

`obsidian_out/`의 노트를 Google Drive 안 옵시디언 볼트로 올리는 데 쓴다. rclone v1.60.1.

## 1. 리모트 설정 (`rclone config`)
- 이름 `gdrive`, 종류 `drive`, scope `drive`(전체 접근). client_id·secret은 비움.
- 설정 파일: `~/.config/rclone/rclone.conf`. 확인: `rclone listremotes`.
- 로그인(토큰)만 다시 할 때: `rclone config reconnect gdrive:`

## 2. 업로드 (`tools/obsidian_push.sh`)
```
rclone copy obsidian_out 'gdrive:DriveSyncFiles(Obsidian)/pyo' --include '*.md' --ignore-existing -v
```
- 볼트에 같은 경로의 파일이 있으면 올리지 않고, 지우지도 않는다.
- 마지막 업로드 뒤 새 `.md`가 없으면 접속하지 않고 끝난다. `git push` 때 `.git/hooks/pre-push`가 실행한다. 로그는 `.git/obsidian_push.log`.

## 3. 확인한 것 (2026-12-06)
- 시험 노트 1개(113바이트)가 `Copied (new)`로 올라갔고 볼트에서 조회됐다. `rclone deletefile`로 지웠다.
- 폴더 조회나 삭제가 40~90초 응답이 없을 때가 있었다. 다시 실행하면 됐다. 원인은 확인하지 못했다.

관련: [[Issue_rclone empty token]]
