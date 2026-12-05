#!/usr/bin/env bash
# 0단계: 환경 점검 (업무지시서 3장). 읽기 전용 — 아무것도 바꾸지 않는다.
# 사용: scripts/00_env_check.sh | tee logs/env_check_$(date +%Y%m%d_%H%M%S).log
set -u
sec() { printf '\n== %s\n' "$1"; }

sec "1. 장비"
hostname; uname -m; uname -r; date '+%F %T %Z'
nvidia-smi --query-gpu=name,driver_version,temperature.gpu,utilization.gpu --format=csv,noheader

sec "2. 메모리와 디스크"
free -h
df -h "$HOME" | tail -1

sec "3. llama.cpp"
command -v llama-server llama-cli || echo "PATH 에 llama-server / llama-cli 없음"
find "$HOME" /usr/local /opt -xdev \( -name 'llama-server' -o -name 'llama-cli' \) 2>/dev/null
echo "빌드 도구:"; cmake --version | head -1; gcc --version | head -1
(command -v nvcc >/dev/null && nvcc --version | tail -2) || ls /usr/local/cuda/bin/nvcc

sec "4. Python 과 lm-eval"
python3 --version
python3 -c "import lm_eval; print('lm_eval', lm_eval.__version__)" 2>&1 | tail -1
python3 -c "import venv, ensurepip; print('venv 모듈 사용 가능')"

sec "5. Hugging Face 접속"
curl -s -m 15 -o /dev/null -w "huggingface.co HTTP %{http_code} (%{time_total}s)\n" \
  https://huggingface.co/api/models/unsloth/Qwen4-35B-A3B-GGUF

sec "6. 메모리를 쓰는 다른 작업"
echo "[GPU 프로세스]"; nvidia-smi --query-compute-apps=pid,used_memory,name --format=csv,noheader
echo "[컨테이너]"; docker ps --format '{{.Names}}\t{{.Image}}\t{{.Status}}'
echo "[메모리 상위 5개 프로세스 (RSS GB)]"
ps -eo pid,user,rss,comm --sort=-rss | awk 'NR>1 && NR<=6 {printf "%s\t%s\t%.1f\t%s\n",$1,$2,$3/1048576,$4}'
echo "[Ollama 에 올라간 모델]"; "$HOME/.local/ollama/bin/ollama" ps 2>&1

sec "7. 격리 실행 환경 (HumanEval 용)"
docker --version
