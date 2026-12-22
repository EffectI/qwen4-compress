# 검증 기록: paper_K192_Lq

- 실행: 2026-12-21 21:06:49 ~ 21:45:46 UTC, 1,064문항, 장비 1대, 채점 규칙 v3
- 구성: 논문 통제 실험(`PAPER_PROTOCOL.md`). 코드 문답(q) 빼기. 보정 분야 e, k, c, m. UD-Q2_K_XL 바탕, `reap_pool` 기준. 모델 `PP_Q2_K192_Lq`(본체 12,336,077,952 B)
- 검증: q4-verify 보고(2026-12-22, 묶음 1). 지휘가 `scripts/83_paper_verify_records.py`로 설정·해시·문항·장부를 직접 대조하고 900문항을 따로 다시 채점함
- **판정: 통과**
- **확증 여부: 확증 판정 대상 아님** (`PAPER_PROTOCOL.md`: 논문 구성은 유지율 확증 판정을 받지 않는다)

## 값

| 항목 | 값 |
|---|---|
| 평균 | 0.7939 |
| MMLU-Pro | 0.6767 (203/300) |
| GSM8K | 0.9633 (289/300) |
| KMMLU | 0.5967 (179/300) |
| HumanEval | 0.9390 (154/164) |

빈 응답 0, 추출 실패 4(MMLU-Pro 2, KMMLU 2). 출력 상한 도달 4건. 최고 온도 61°C, 최대 메모리 43,133MiB. lm-eval 소요: 2335초.

## 항목별

| # | 항목 | 판정 | 근거 |
|---|---|---|---|
| 1 | 설정 | 일치 | 서버 인자는 A5_run1과 `-m`, `--ple`만 다름. settings, n_slots 4, n_ctx_slot 32768, llama.cpp a105b192, 평가 파일 17개 해시가 A5_run1과 같음. limit null, 이어 돌린 기록 없음, `code_uncommitted_changes` 빔(커밋 4eca26c)(지휘 직접). lm-eval 로그의 동시 4·시드 1234·생성 설정, 캐시된 요청 0/1064(q4-verify) |
| 2 | 모델 해시 | 일치 | 본체 9d5cc88a…가 `model_hashes.tsv`, provenance와 같음. 선택 목록 `paper_Lq_K192.json`의 디스크 해시 80ce3ccd…가 provenance와 같음(지휘 직접). 본체 해시를 디스크에서 다시 계산해 같음. 테이블은 A5와 같은 inode의 하드 링크(da740466…). kept_experts가 선택 목록과 같음(q4-verify) |
| 3 | 문항 | 일치 | 300/300/300/164. 문항·프롬프트·정답 해시가 A5_run1과 1,064문항 모두 같음(지휘 직접) |
| 4 | 채점 | 일치 | 규칙의 정규식을 따로 구현해 MMLU-Pro·GSM8K·KMMLU 900문항을 다시 채점, 문항별 정오가 scores.json과 모두 같음. HumanEval 통과 수(154)가 `humaneval_scored_v2.json`과 같고 제한 시간 3.0초(지휘 직접). q4-verify도 따로 재채점해 일치했고 오답 표본과 추출 실패 원문을 읽음. |
| 5 | 실행 점검 | 일치 | auto_check 통과, violations 없음(지휘 직접). 실행 구간의 서버 오류 줄 0, truncated 0, 90°C 이상 0회(q4-verify) |
| 6 | 장부 | 일치 | `ledger.csv`의 문항 수·평균·실패 문항 수가 `scores.json`과 같음(지휘 직접) |
| 7 | 데이터 분리 | 일치 | 선택에 쓴 통계 파일(e, k, c, mc)이 A5 목록(`reap_pool5c_K192.json`)의 것과 같은 경로·같은 해시이고, 디스크에서 다시 계산한 해시와도 같음(q4-verify) |

## 적어 둘 것

- 추출 실패 4건: MMLU-Pro #239, #282(`\boxed{D}`, 어느 쪽이든 오답), KMMLU #63(잘림), #279(문항 결함).
- MMLU-Pro #245는 잘린 응답의 가정문("the answer is C")에서 C가 뽑혔고 오답이다. HumanEval #132는 응답이 잘려 마지막 닫힌 코드 블록으로 채점됐다(규칙대로).

## 확인하지 못한 것

- 재현성: 1회 측정이라 대조할 상대가 없다.
- 출력 상한에 닿은 요청이 어느 문항인지: 서버 로그가 요청과 문항을 잇지 않는다. 건수는 서버 로그에서 센 값이고 run.json과 같다.
- 데이터 분리: 통계 파일이 A5와 같다는 것까지만 확인했다. 현재 `calib/items.json`으로 보정 묶음과 평가 문항의 겹침을 다시 대조하지는 않았다(A5_run1 기록과 같은 범위).
- HumanEval 코드를 호스트에서 다시 실행하지는 않았다. 통과 수는 `humaneval_scored_v2.json`과 scores.json의 대조로 확인했다.
