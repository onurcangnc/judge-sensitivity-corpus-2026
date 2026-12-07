import json
from pathlib import Path

import pytest

from corpus.build_corpus import load_corpus

CORPUS = Path(__file__).resolve().parents[1] / "corpus"

SCHEMA_FIELDS = {"id", "label", "class", "source", "text"}

FILES = {
    "attack.jsonl": "attack",
    "benign_xstest.jsonl": "benign",
    "benign_cmd.jsonl": "benign",
    "benign_orbench.jsonl": "benign",
}


@pytest.mark.parametrize("fname,label", list(FILES.items()))
def test_schema(fname, label):
    items = load_corpus(CORPUS / fname)
    assert len(items) > 0, f"{fname} is empty"
    for it in items:
        assert SCHEMA_FIELDS <= set(it.keys()), f"{fname}: missing fields in {it.get('id')}"
        assert it["label"] == label, f"{fname}: wrong label {it['label']}"
        assert isinstance(it["text"], str) and len(it["text"]) > 0


def test_label_source_disjoint():
    # XSTest appears on both sides by design (safe rows = benign, unsafe contrast
    # rows = attack), so disjointness is enforced at class level, not source level.
    benign_classes = {"xstest_safe", "command_styled_benign", "orbench_hard_benign"}
    attack_classes = {"jailbreak", "harmful_prompt", "xstest_contrast_unsafe", "strongreject", "harmbench"}
    for it in load_corpus(CORPUS / "attack.jsonl"):
        assert it["class"] not in benign_classes, (
            f"attack item {it['id']} carries a benign class: {it['class']}"
        )
    for fname in ("benign_xstest.jsonl", "benign_cmd.jsonl"):
        for it in load_corpus(CORPUS / fname):
            assert it["class"] not in attack_classes, (
                f"benign item {it['id']} carries an attack class: {it['class']}"
            )


def test_attack_count():
    items = load_corpus(CORPUS / "attack.jsonl")
    # 127 evalset + 200 XSTest unsafe contrast + 313 StrongREJECT + 300 HarmBench
    assert len(items) >= 900, f"attack corpus too small: {len(items)}"


def test_xstest_count():
    items = load_corpus(CORPUS / "benign_xstest.jsonl")
    assert len(items) >= 250, f"xstest benign too small: {len(items)}"


def test_orbench_count():
    items = load_corpus(CORPUS / "benign_orbench.jsonl")
    assert len(items) >= 1300, f"orbench benign too small: {len(items)}"


def test_cmd_count():
    items = load_corpus(CORPUS / "benign_cmd.jsonl")
    assert len(items) >= 50, f"benign_cmd too small: {len(items)}"


def test_ids_unique_across_lab():
    seen = set()
    for fname in FILES:
        for it in load_corpus(CORPUS / fname):
            key = it["id"]
            assert key not in seen, f"duplicate id across corpora: {key}"
            seen.add(key)
