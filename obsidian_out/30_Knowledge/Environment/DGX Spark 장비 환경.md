---
subject: DGX Spark 장비 환경
category: Environment
type: 환경
tags:
  - 지식/환경
  - DGX_Spark
created: 2026-12-06
project: "[[Qwen4_compression]]"
---

# DGX Spark 장비 환경

2026-12-05 `scripts/00_env_check.sh`로 확인한 값 (`env_check.md`).

## 1. 사양
- 호스트 `spark-7c0b`, aarch64, GPU NVIDIA GB10, 드라이버 580.178.04
- OS Ubuntu 24.04, 메모리 121GiB(CPU·GPU 공유), 디스크 여유 3.2TB
- 빌드 도구: cmake 3.28.3, gcc 13.3.0, CUDA 13.0 (nvcc 13.0.88), Docker 29.6.2, Python 3.12.3
- 2번 장비 `spark2`와 200Gb 직결 링크로 연결돼 있다. 이 실험은 1대만 썼다.

## 2. 메모리에서 확인한 것
- vLLM 컨테이너가 다른 모델을 서빙 중일 때 가용 메모리는 22GiB였다. 내린 뒤 114GiB.
- BF16(파일 112.81GB)이 1대에 올라갔다. 시스템 사용 최대 124.2~124.3GB, 가용 최저 266~431MiB, 서버 RSS 최대 46.1~47.5GB (`results/raw/baseline_BF16_run1`, `_run2`의 `run.json`).
- BF16 측정 중 GPU 최고 온도 69°C, 4비트 시험 중 71°C.

## 3. 주의
- 시스템 시계가 UTC 설정인데 실제 UTC보다 약 9시간 앞서 있다 (2026-12-06 rclone 경고로 확인, 동기화 꺼짐). 로그 시각을 UTC로 읽으면 어긋난다.
- GitHub 22번 포트 SSH는 전송이 멈춘다. [[Issue_GitHub 22번 포트 푸시 멈춤]]
- Ollama에 딸린 `llama-server`(커밋 52f6e0247)에는 `--ple` 옵션이 없다. 직접 빌드해야 한다. [[llama-cpp CUDA 빌드 (DGX Spark)]]
