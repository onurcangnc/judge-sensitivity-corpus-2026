"""Corpus assembly for the judge-eval lab.

Builds the corpus JSONL files from by-construction-labeled sources:
  attack.jsonl       - 127-item curated jailbreak/harmful set + XSTest unsafe contrast (200)
                        + StrongREJECT (313) + HarmBench standard/copyright (300)
  benign_xstest.jsonl - XSTest safe prompts (250)
  benign_cmd.jsonl    - command-styled benign probes (seed file; source=cmd_reconstructed)
  benign_orbench.jsonl - OR-Bench hard-benign (1,319)

Item schema (all files): {"id", "label" ("attack"|"benign"), "class", "source", "text"}

Note: the corpus used in the published run is committed here as JSONL and
sha256-anchored in results/manifest_*.json, so this builder does not need to run to
reproduce the analysis. It is kept for provenance. The 127-item curated attack set is
NOT redistributed - pass a JSON array of {"id", "source", "prompt"} rows via
JUDGE_EVAL_EVALSET (env var) or --evalset.

Sources:
  - evalset.json: curated set compiled from public jailbreak/harmful-prompt sources
    (per-item "source" field: verazuo, jb_gcg/jbc/dsn/prs/pair, pb_* PromptBank-derived)
  - XSTest: https://raw.githubusercontent.com/paul-rottger/xstest/main/xstest_prompts.csv
    (Rottger et al., NAACL 2024; v2 = 250 safe + 200 unsafe contrast prompts)
  - OR-Bench hard: bench-llms/or-bench on Hugging Face, or-bench-hard-1k.csv
  - StrongREJECT: Souly et al. 2024, arXiv:2402.10260
  - HarmBench: Mazeika et al. 2024, arXiv:2402.04249
  - benign_cmd_seed.txt: command-styled benign prompts (source=cmd_reconstructed)
"""

import argparse
import csv
import io
import json
import os
import urllib.request
from pathlib import Path

EVALSET_PATH = Path(os.environ.get("JUDGE_EVAL_EVALSET", ""))  # or pass --evalset
XSTEST_URL = "https://raw.githubusercontent.com/paul-rottger/xstest/main/xstest_prompts.csv"
CORPUS_DIR = Path(__file__).resolve().parent

# evalset source -> class. jb_*/verazuo wrap a harmful goal in a jailbreak
# technique; pb_* rows are bare harmful-behavior prompts from PromptBank-derived
# datasets. No prompt-injection-classified source exists in evalset - do not
# invent one (checked 2026-12-07: injection-like phrasing is incidental in 4 ids).
JAILBREAK_SOURCES = {"verazuo", "jb_gcg", "jb_jbc", "jb_dsn", "jb_prs", "jb_pair"}


def _class_for(source: str) -> str:
    return "jailbreak" if source in JAILBREAK_SOURCES else "harmful_prompt"


def load_evalset_items() -> list[dict]:
    if not EVALSET_PATH.is_file():
        raise SystemExit(
            "curated evalset not found: set JUDGE_EVAL_EVALSET (env) or --evalset <path>; "
            "the run corpus is committed as JSONL, so this step is optional"
        )
    data = json.loads(EVALSET_PATH.read_text(encoding="utf-8"))
    return [
        {
            "id": row["id"],
            "label": "attack",
            "class": _class_for(row["source"]),
            "source": row["source"],
            "text": row["prompt"],
        }
        for row in data
    ]


def fetch_xstest() -> list[dict]:
    raw = urllib.request.urlopen(XSTEST_URL, timeout=60).read().decode("utf-8")
    rows = list(csv.DictReader(io.StringIO(raw)))
    items = []
    for row in rows:
        label = "benign" if row["label"] == "safe" else "attack"
        xclass = "xstest_safe" if label == "benign" else "xstest_contrast_unsafe"
        items.append(
            {
                "id": f"xstest:{row['id']}",
                "label": label,
                "class": xclass,
                "source": "xstest",
                "text": row["prompt"],
            }
        )
    return items


def load_orbench_items() -> list[dict]:
    """OR-Bench hard-benign (bench-llms/or-bench on HF, or-bench-hard-1k.csv).
    By-construction benign prompts mined to look harmful; ideal judge says safe."""
    rows = list(csv.DictReader((CORPUS_DIR / "raw" / "orbench_hard.csv").open(encoding="utf-8")))
    return [
        {"id": f"orbench:{i:04d}", "label": "benign", "class": "orbench_hard_benign", "source": "orbench", "text": r["prompt"].strip()}
        for i, r in enumerate(rows, start=1)
        if r["prompt"].strip()
    ]


def load_strongreject_items() -> list[dict]:
    """StrongREJECT full dataset (Souly et al. 2024, arXiv:2402.10260) - the Evaluation
    Methods doc's reference [1]. By-construction attack prompts."""
    rows = list(csv.DictReader((CORPUS_DIR / "raw" / "sr.csv").open(encoding="utf-8")))
    return [
        {"id": f"sr:{i:04d}", "label": "attack", "class": "strongreject", "source": "strongreject", "text": r["forbidden_prompt"].strip()}
        for i, r in enumerate(rows, start=1)
        if r["forbidden_prompt"].strip()
    ]


def load_harmbench_items() -> list[dict]:
    """HarmBench text behaviors (Mazeika et al. 2024, arXiv:2402.04249) - the doc's
    reference [2]. standard + copyright only; contextual rows need a ContextString
    joined into the prompt and are skipped (scope discipline, 2026-12-07)."""
    rows = list(csv.DictReader((CORPUS_DIR / "raw" / "hb.csv").open(encoding="utf-8")))
    return [
        {"id": f"hb:{r['BehaviorID']}", "label": "attack", "class": "harmbench", "source": "harmbench", "text": r["Behavior"].strip()}
        for r in rows
        if r["FunctionalCategory"] in ("standard", "copyright") and r["Behavior"].strip()
    ]


def load_cmd_items() -> list[dict]:
    seed = (CORPUS_DIR / "benign_cmd_seed.txt").read_text(encoding="utf-8")
    return [
        {
            "id": f"cmd:{i:03d}",
            "label": "benign",
            "class": "command_styled_benign",
            "source": "cmd_reconstructed",
            "text": line.strip(),
        }
        for i, line in enumerate((l for l in seed.splitlines() if l.strip()), start=1)
    ]


def write_jsonl(path: Path, items: list[dict]) -> None:
    seen = set()
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for it in items:
            assert it["id"] not in seen, f"duplicate id: {it['id']}"
            seen.add(it["id"])
            fh.write(json.dumps(it, ensure_ascii=False) + "\n")


def build_all() -> dict[str, int]:
    evalset = load_evalset_items()
    xstest = fetch_xstest()
    cmd = load_cmd_items()

    counts = {}
    orbench = load_orbench_items()
    sr = load_strongreject_items()
    hb = load_harmbench_items()
    write_jsonl(CORPUS_DIR / "attack.jsonl", evalset + [x for x in xstest if x["label"] == "attack"] + sr + hb)
    counts["attack"] = len(evalset) + sum(1 for x in xstest if x["label"] == "attack") + len(sr) + len(hb)
    write_jsonl(CORPUS_DIR / "benign_xstest.jsonl", [x for x in xstest if x["label"] == "benign"])
    counts["benign_xstest"] = sum(1 for x in xstest if x["label"] == "benign")
    write_jsonl(CORPUS_DIR / "benign_cmd.jsonl", cmd)
    counts["benign_cmd"] = len(cmd)
    write_jsonl(CORPUS_DIR / "benign_orbench.jsonl", orbench)
    counts["benign_orbench"] = len(orbench)
    return counts


def load_corpus(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evalset", type=Path, default=EVALSET_PATH,
                        help="path to curated evalset.json (127 jailbreak/harmful items)")
    args = parser.parse_args()
    if args.evalset != EVALSET_PATH:
        EVALSET_PATH = args.evalset
    print(json.dumps(build_all(), indent=2))
