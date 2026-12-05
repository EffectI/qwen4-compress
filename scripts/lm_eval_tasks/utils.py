"""Qwen4 압축 실험용 lm-eval 태스크의 프롬프트와 정답 추출.

모든 태스크는 채팅 API(대화 1턴, 예시 없음)로 호출한다. 문항은 data/eval/*.jsonl 에서 읽는다
(scripts/30_prepare_eval_items.py 가 고정 시드로 추출).
정답 추출은 응답 본문(content)에만 적용한다. 추론(thinking) 내용은 서버가 따로 떼어 주므로 여기 들어오지 않는다.
"""
import re

LETTERS = "ABCDEFGHIJ"
INVALID = "[invalid]"


# ── MMLU-Pro ────────────────────────────────────────────────
def mmlu_pro_text(doc):
    opts = "\n".join(f"{LETTERS[i]}. {o.strip()}" for i, o in enumerate(doc["options"][:10]))
    return (
        f"The following is a multiple choice question about {doc['category']}. "
        'Think step by step and then finish your answer with "the answer is (X)" '
        "where X is the correct letter choice.\n\n"
        f"Question:\n{doc['question']}\nOptions:\n{opts}"
    )


def mmlu_pro_extract(resps, docs):
    out = []
    for resp in resps:
        row = []
        for r in resp:
            m = re.findall(r"answer is:?\s*\**\(?([A-J])\)?", r or "", flags=re.IGNORECASE)
            row.append(m[-1].upper() if m else INVALID)
        out.append(row)
    return out


# ── GSM8K ───────────────────────────────────────────────────
def gsm8k_text(doc):
    return (
        "Solve the following math problem step by step. "
        'End your response with "The answer is N." where N is the final number only '
        "(no units, no commas).\n\n"
        f"{doc['question']}"
    )


def _norm_number(s):
    s = s.replace(",", "").replace("$", "").strip().rstrip(".")
    try:
        v = float(s)
    except ValueError:
        return INVALID
    return str(int(v)) if v == int(v) else repr(v)


def gsm8k_target(doc):
    return _norm_number(doc["answer"].split("####")[-1])


def gsm8k_extract(resps, docs):
    num = r"-?\$?\d[\d,]*(?:\.\d+)?"
    out = []
    for resp in resps:
        row = []
        for r in resp:
            r = r or ""
            m = re.findall(rf"answer is:?\s*\**\s*({num})", r, flags=re.IGNORECASE)
            if not m:  # 형식을 안 지킨 경우: 응답의 마지막 숫자
                m = re.findall(num, r)
            row.append(_norm_number(m[-1]) if m else INVALID)
        out.append(row)
    return out


# ── KMMLU ───────────────────────────────────────────────────
def kmmlu_text(doc):
    return (
        "다음 객관식 문제를 풀어라. 풀이를 간단히 쓴 뒤, 마지막 줄에 "
        '"정답: X" 형식으로 답하라 (X는 A, B, C, D 중 하나).\n\n'
        f"{doc['question'].strip()}\nA. {doc['A']}\nB. {doc['B']}\nC. {doc['C']}\nD. {doc['D']}"
    )


def kmmlu_target(doc):
    return "ABCD"[int(doc["answer"]) - 1]


def kmmlu_extract(resps, docs):
    out = []
    for resp in resps:
        row = []
        for r in resp:
            m = re.findall(r"정답\s*(?:은|는)?\s*[:：]?\s*\**\s*\(?([ABCD])(?![A-Za-z])", r or "")
            row.append(m[-1] if m else INVALID)
        out.append(row)
    return out


# ── HumanEval ───────────────────────────────────────────────
# 생성한 코드는 여기서 실행하지 않는다. 응답 원문을 그대로 남기고,
# 채점은 scripts/score_humaneval.py 가 네트워크 없는 컨테이너 안에서 한다.
def humaneval_text(doc):
    return (
        "Complete the following Python function. Reply with the complete function "
        "(the signature, the body and any imports it needs) in a single ```python code block.\n\n"
        f"```python\n{doc['prompt']}\n```"
    )


def not_scored_here(references, predictions, **kwargs):
    """자리 표시용 지표. 실제 점수는 scripts/score_humaneval.py 가 계산한다."""
    return 0.0
