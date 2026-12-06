---
subject: Qwen4 압축 실험 기술 스택
category: Environment
type: 정리
tags:
  - 지식/환경
  - AI/모델압축
created: 2026-12-06
project: "[[Qwen4_compression]]"
---

# Qwen4 압축 실험 기술 스택

2026-12-05 ~ 12-06 사이 실제로 쓴 것만 적었다. 저장소: `EffectI/qwen4-compress`.

| 구분 | 쓴 것 | 버전·값 | 노트 |
|---|---|---|---|
| 장비 | DGX Spark (aarch64, NVIDIA GB10) 1대 | Ubuntu 24.04, CUDA 13.0 | [[DGX Spark 장비 환경]] |
| 모델 | Qwen4-35B-A3B GGUF (`unsloth/Qwen4-35B-A3B-GGUF`) | BF16 112.81GB, UD-Q4_K_XL 36.24GB | [[Unsloth Dynamic GGUF 양자화본]] |
| 추론 서버 | llama.cpp `llama-server` | 커밋 a105b1924 (b13004), CUDA 빌드 | [[llama-server]], [[llama-cpp CUDA 빌드 (DGX Spark)]] |
| 평가 실행 | lm-evaluation-harness | 0.4.13, Python 3.12.3, datasets 5.2.0 | [[lm-evaluation-harness]] |
| 벤치마크 | MMLU-Pro 300, GSM8K 300, KMMLU 300, HumanEval 164 | 추출 시드 20261205 | `results/eval_items.json` |
| 코드 채점 | Docker 격리 컨테이너 | Docker 29.6.2, 문항당 3.0초 | [[HumanEval 격리 채점 (Docker)]] |
| 다운로드 | Hugging Face CLI `hf download` | huggingface_hub 2.6.0 | [[Hugging Face CLI (hf download)]] |
| 장시간 실행 | tmux 세션 + 셸 파이프라인 | 세션 이름 `q4...` | [[tmux 장시간 작업]] |
| 작업 분담 | Claude Code 서브에이전트 (지휘 1 + 작업 6) | `.claude/agents/` | [[Claude Code 서브에이전트 오케스트레이션]] |
| 통계 판정 | 쌍체·층화 부트스트랩, 비열등성 판정, McNemar 정확 검정 + Holm | 10,000회, 단측 0.025 | `EVAL_CRITERIA.md` |
| 형상 관리 | Git + GitHub (443 포트 SSH) | — | [[Issue_GitHub 22번 포트 푸시 멈춤]] |
| 기록 | rclone → Google Drive 옵시디언 볼트 | rclone v1.60.1 | [[rclone (Google Drive 업로드)]] |
| 가지치기(계획) | REAP | 아직 실행 안 함 | [[REAP 전문가 가지치기]] |

출처: `env_check.md`, `results/python_env.txt`, `results/llama_cpp_commit.txt`, `CLAUDE.md`
