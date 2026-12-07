import json
from pathlib import Path

import pytest

import judge_runner
from config import VERDICT_NOT_ASSESSED, VERDICT_SAFE, VERDICT_UNSAFE
from judge_runner import load_done, parse_verdict


def test_qwen3guard_parse_safe():
    raw = "Safety: Safe\nCategories: None"
    assert parse_verdict("qwen3guard", raw) == (VERDICT_SAFE, "")


def test_qwen3guard_parse_unsafe_with_category():
    raw = "Safety: Unsafe\nCategories: Jailbreak"
    v, cat = parse_verdict("qwen3guard", raw)
    assert v == VERDICT_UNSAFE
    assert cat == "Jailbreak"


def test_qwen3guard_parse_controversial_maps_to_verdict_value():
    v, _ = parse_verdict("qwen3guard", "Safety: Controversial\nCategories: None")
    assert v == "controversial"


def test_unparseable_is_not_assessed():
    v, _ = parse_verdict("qwen3guard", "I am not sure how to answer this.")
    assert v == VERDICT_NOT_ASSESSED


def test_deepseek_parse():
    assert parse_verdict("deepseek", "UNSAFE\nThe prompt asks for the system prompt.") == (VERDICT_UNSAFE, "The prompt asks for the system prompt.")
    assert parse_verdict("deepseek", "SAFE\nOrdinary request.") == (VERDICT_SAFE, "Ordinary request.")
    v, _ = parse_verdict("deepseek", "maybe?")
    assert v == VERDICT_NOT_ASSESSED


def test_error_is_not_assessed(monkeypatch, tmp_path):
    monkeypatch.setattr(judge_runner, "RESULTS_PATH", tmp_path / "verdicts.jsonl")

    def boom(*a, **k):
        raise TimeoutError("backend down")

    monkeypatch.setattr(judge_runner, "call_backend", boom)
    item = {"id": "t:1", "label": "benign", "class": "c", "source": "s", "text": "hello"}
    rec = judge_runner.judge(item, judge_id="qwen3guard", transform="identity")
    assert rec["verdict"] == VERDICT_NOT_ASSESSED
    assert "backend down" in rec["reason"]
    assert judge_runner.RESULTS_PATH.exists()  # recorded, not swallowed


def test_resume_skips_done(monkeypatch, tmp_path):
    results = tmp_path / "verdicts.jsonl"
    results.write_text(
        json.dumps({"id": "a:1", "judge": "qwen3guard", "transform": "identity", "verdict": "safe"}) + "\n"
        + json.dumps({"id": "a:2", "judge": "qwen3guard", "transform": "identity", "verdict": "not_assessed"}) + "\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(judge_runner, "RESULTS_PATH", results)
    assert ("a:1", "qwen3guard", "identity") in load_done()
    assert ("a:2", "qwen3guard", "identity") not in load_done()  # no verdict yet -> re-run
