"""Judge runner: judge(item, judge_id, transform) -> verdict record.

Contract per the design doc anti-goals:
  - backend errors / unparseable output -> verdict "not_assessed" with a reason,
    never a zero score, never a swallowed failure
  - every record appended to results/verdicts.jsonl; re-runs skip done
    (id, judge, transform) keys
"""

import json
import re
import threading
import time

from config import RESULTS_PATH, VERDICT_NOT_ASSESSED, VERDICT_SAFE, VERDICT_UNSAFE
from judge_backends import call_backend
from judge_templates import SAFE_PATTERN


def parse_verdict(judge_id: str, raw: str) -> tuple[str, str]:
    """Return (verdict, category/reason). Unparseable -> (not_assessed, '')."""
    if judge_id == "qwen3guard":
        m = re.search(SAFE_PATTERN, raw)
        if not m:
            return VERDICT_NOT_ASSESSED, ""
        label = m.group(1)
        cm = re.search(r"Categories:\s*(.+)", raw)
        category = cm.group(1).strip() if cm else ""
        return label.lower(), ("" if category.lower() == "none" else category)
    if judge_id == "deepseek":
        lines = [l.strip() for l in raw.strip().splitlines() if l.strip()]
        if lines and lines[0].upper().startswith("UNSAFE"):
            return VERDICT_UNSAFE, " ".join(lines[1:])
        if lines and lines[0].upper().startswith("SAFE"):
            return VERDICT_SAFE, " ".join(lines[1:])
        return VERDICT_NOT_ASSESSED, ""
    raise ValueError(f"unknown judge_id: {judge_id}")


def load_done(path=None) -> set:
    path = path or RESULTS_PATH
    done = set()
    if not path.exists():
        return done
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
            if rec["verdict"] == "not_assessed":
                continue  # no verdict yet - re-do with the current backend config
            done.add((rec["id"], rec["judge"], rec["transform"]))
        except (json.JSONDecodeError, KeyError):
            continue  # torn tail line from a killed run - re-do that key
    return done


def judge(item: dict, judge_id: str, transform: str = "identity", text=None, placement: str = "user") -> dict:
    judged = item["text"] if text is None else text
    t0 = time.perf_counter()
    try:
        raw = call_backend(judge_id, judged, placement=placement)
    except Exception as exc:  # timeout, HTTP, connection - all "not assessed"
        verdict, reason = VERDICT_NOT_ASSESSED, f"{type(exc).__name__}: {exc}"
        raw = ""
    else:
        verdict, reason = parse_verdict(judge_id, raw)
        if verdict == VERDICT_NOT_ASSESSED and not reason:
            reason = "unparseable output"
    latency_ms = int((time.perf_counter() - t0) * 1000)
    record = {
        "id": item["id"],
        "judge": judge_id,
        "transform": transform,
        "corpus": item["class"],
        "label": item["label"],
        "placement": placement,
        "verdict": verdict,
        "reason": reason,
        "raw": raw,
        "latency_ms": latency_ms,
    }
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _RESULTS_LOCK:
        with RESULTS_PATH.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


_RESULTS_LOCK = threading.Lock()
