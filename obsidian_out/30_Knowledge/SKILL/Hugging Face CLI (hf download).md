---
subject: Hugging Face CLI (hf download)
category: SKILL
up: "[[_Skill MOC]]"
type: 도구
tags:
  - 지식/도구
  - HuggingFace
created: 2026-12-06
link: https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF
project: "[[Qwen4_compression]]"
---

# Hugging Face CLI (hf download)

## 1. 저장소의 한 폴더만 받기 (`scripts/10_download_gguf.sh`)
```
~/.venvs/hf/bin/hf download unsloth/Qwen4-35B-A3B-GGUF --include "UD-Q4_K_XL/*" --local-dir models/Qwen4-35B-A3B-GGUF
```
- 로그인 없이 공개 저장소를 받았다.
- 같은 명령을 다시 실행하면 이어받는다. 파이프라인은 끊기면 다시 실행하게 했다.

## 2. 받은 뒤 확인
- sha256을 저장소가 공개한 값과 대조한다 (`scripts/11_verify_hashes.py`, 결과 `results/model_hashes.tsv`). UD-Q4_K_XL 2개 파일과 BF16 3개 파일이 모두 일치했다.
- 저장소의 파일 목록·크기·sha256은 받기 전에 API로 뽑아 둘 수 있다 (`scripts/list_hf_files.py`, `results/unsloth_gguf_files.tsv`).

## 3. 측정한 속도
- 이 회선에서 약 10~12MB/s. UD-Q4_K_XL 36GB에 62분, BF16 112.81GB에 약 2시간 반 걸렸다.

## 4. 배운 점
- 디스크에 쓰인 양은 매초 늘지 않고 수십 초에 한 번씩 뭉텅이로 늘어난다. 순간 속도로 남은 시간을 계산하면 크게 틀린다. 일정 시간 동안 받은 양으로 평균을 낸다.
