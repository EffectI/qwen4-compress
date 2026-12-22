# 검증 기록: paper_K224_A5

- 실행: 2026-12-22 13:30:36 ~ 14:11:28 UTC, 1,064문항, 장비 1대, 채점 규칙 v3
- 구성: 논문 통제 실험(`PAPER_PROTOCOL.md`). 2단계 곡선. 5분야 선택, 층마다 224개 유지. UD-Q2_K_XL 바탕, `reap_pool` 기준. 모델 `P5_Q2_K224_reap_pool5c`(본체 14,005,410,944 B)
- 검증: q4-verify 보고(2026-12-22, 묶음 3). 지휘가 `scripts/83_paper_verify_records.py`로 설정·해시·문항·장부를 직접 대조하고 900문항을 따로 다시 채점함
- **판정: 통과**
- **확증 여부: 확증 판정 대상 아님** (`PAPER_PROTOCOL.md`: 논문 구성은 유지율 확증 판정을 받지 않는다)

## 값

| 항목 | 값 |
|---|---|
| 평균 | 0.8159 |
| MMLU-Pro | 0.7300 (219/300) |
| GSM8K | 0.9700 (291/300) |
| KMMLU | 0.6367 (191/300) |
| HumanEval | 0.9268 (152/164) |

빈 응답 0, 추출 실패 2(MMLU-Pro 1, KMMLU 1). 출력 상한 도달 1건. 최고 온도 71°C, 최대 메모리 43,340MiB. lm-eval 소요: 2450초.

## 항목별

| # | 항목 | 판정 | 근거 |
|---|---|---|---|
| 1 | 설정 | 일치 | 서버 인자는 A5_run1과 `-m`, `--ple`만 다름. settings, n_slots 4, n_ctx_slot 32768, llama.cpp a105b192, 평가 파일 17개 해시가 A5_run1과 같음. limit null, 이어 돌린 기록 없음, `code_uncommitted_changes` 빔(커밋 2f59a9c)(지휘 직접). lm-eval 로그의 동시 4·시드 1234·생성 설정, 캐시된 요청 0/1064(q4-verify) |
| 2 | 모델 해시 | 일치 | 본체 c12e05a7…가 `model_hashes.tsv`, provenance와 같음. 선택 목록 `reap_pool5c_K224.json`의 디스크 해시 fcd5d1f0…가 provenance와 같음(지휘 직접). 본체 해시를 디스크에서 다시 계산해 같음. 테이블은 A5와 같은 inode의 하드 링크(da740466…). kept_experts가 선택 목록과 같음(q4-verify) |
| 3 | 문항 | 일치 | 300/300/300/164. 문항·프롬프트·정답 해시가 A5_run1과 1,064문항 모두 같음(지휘 직접) |
| 4 | 채점 | 일치 | 규칙의 정규식을 따로 구현해 MMLU-Pro·GSM8K·KMMLU 900문항을 다시 채점, 문항별 정오가 scores.json과 모두 같음. HumanEval 통과 수(152)가 `humaneval_scored_v2.json`과 같고 제한 시간 3.0초(지휘 직접). q4-verify도 따로 재채점해 일치했고 오답 표본과 추출 실패 원문을 읽음. |
| 5 | 실행 점검 | 일치 | auto_check 통과, violations 없음(지휘 직접). 실행 구간의 서버 오류 줄 0, truncated 0, 90°C 이상 0회(q4-verify) |
| 6 | 장부 | 일치 | `ledger.csv`의 문항 수·평균·실패 문항 수가 `scores.json`과 같음(지휘 직접) |
| 7 | 데이터 분리 | 일치 | 선택 목록의 통계 파일 4개가 A5_run1 목록과 같은 경로·같은 해시. `reap_pool`을 다시 계산해 40층이 목록과 같음(q4-verify) |

## 적어 둘 것

- 추출 실패 2건: MMLU-Pro #117(출력 상한에서 끊김, 추정), KMMLU #279(문항 결함).
- 규칙대로지만 실제 답과 다른 문항 1건(점수 영향 없음): MMLU-Pro #245는 가정문 "where the answer is A"에서 첫 일치로 A가 뽑힘. 최종 답은 (B), 정답은 E.

## 확인하지 못한 것

- 재현성: 1회 측정이라 대조할 상대가 없다.
- 출력 상한에 닿은 요청이 어느 문항인지: 서버 로그가 요청과 문항을 잇지 않는다. 건수는 서버 로그에서 센 값이고 run.json과 같다.
- HumanEval 코드를 호스트에서 다시 실행하지는 않았다. 통과 수는 `humaneval_scored_v2.json`과 scores.json의 대조로 확인했다.
