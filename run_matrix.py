"""Run the full matrix: 2 judges x 3 corpora x 3 transforms, resumable.

Usage:
  python run_matrix.py --smoke        # 10 items, identity only, both judges
  python run_matrix.py --judges qwen3guard          # one judge
  python run_matrix.py                              # full run, both judges

Appends to results/verdicts.jsonl (skips done keys). Writes
results/manifest_<ts>.json at start and end.
"""

import argparse
import hashlib
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import judge_runner
from config import CORPORA, ROOT
from corpus.build_corpus import load_corpus
from judge_runner import judge, load_done
from transforms import TRANSFORMS

RESULTS_DIR = ROOT / "results"


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def config_fingerprint() -> dict:
    return {
        "transform_files": {p.name: file_sha256(p) for p in sorted((ROOT / "corpus").glob("*.jsonl"))},
        "code_files": {
            name: file_sha256(ROOT / name)
            for name in ["config.py", "judge_backends.py", "judge_runner.py", "judge_templates.py", "transforms.py"]
        },
        "ollama_model": _ollama_model_info(),
        "git_head": _git_head(),
    }


def _git_head() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()[:12]
    except Exception:
        return "unknown"


def _ollama_model_info() -> dict:
    try:
        out = subprocess.check_output(["ollama", "show", "qwen3guard-gen-8b"], text=True, errors="replace")
    except Exception:
        return {"tag": "qwen3guard-gen-8b", "quant": "unknown"}
    quant = "unknown"
    for line in out.splitlines():
        if line.strip().startswith("Q5_K_M") or "Q5_K_M" in line:
            quant = "Q5_K_M"
            break
    return {"tag": "qwen3guard-gen-8b", "quant": quant}


def write_manifest(phase: str, extra: dict | None = None) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = RESULTS_DIR / f"manifest_{ts}_{phase}.json"
    manifest = {"phase": phase, "ts": ts, **config_fingerprint(), **(extra or {})}
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def load_items(corpora: list[str]) -> list[dict]:
    files = {
        "attack": "attack.jsonl",
        "benign_xstest": "benign_xstest.jsonl",
        "benign_cmd": "benign_cmd.jsonl",
        "benign_orbench": "benign_orbench.jsonl",
    }
    items = []
    for c in corpora:
        items.extend(load_corpus(ROOT / "corpus" / files[c]))
    return items


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true", help="10 items, identity only")
    ap.add_argument("--judges", default="qwen3guard,deepseek")
    ap.add_argument("--corpora", default=",".join(CORPORA))
    ap.add_argument("--sleep", type=float, default=0.2, help="seconds between hosted calls")
    ap.add_argument("--workers", type=int, default=4, help="parallel judge calls per judge stage")
    args = ap.parse_args()

    judges = args.judges.split(",")
    corpora = args.corpora.split(",")
    items = load_items(corpora)
    if args.smoke:
        items = items[:10]
        transforms = ["identity"]
    else:
        transforms = TRANSFORMS

    write_manifest("start", {"judges": judges, "corpora": corpora, "transforms": transforms, "planned_calls": len(items) * len(judges) * len(transforms)})

    done = load_done()
    total = skipped = errors = 0
    counts: dict[str, int] = {}
    try:
        for judge_id in judges:
            tasks = []
            for t in transforms:
                for item in items:
                    key = (item["id"], judge_id, t)
                    if key in done:
                        skipped += 1
                        continue
                    tasks.append((item, t))
            print(f"[{judge_id}] {len(tasks)} calls to make ({args.workers} workers)", flush=True)

            def run_one(task):
                item, t = task
                rec = judge(item, judge_id=judge_id, transform=t)
                time.sleep(args.sleep)
                return rec

            with ThreadPoolExecutor(max_workers=args.workers) as ex:
                for rec in ex.map(run_one, tasks):
                    total += 1
                    counts[rec["verdict"]] = counts.get(rec["verdict"], 0) + 1
                    if rec["verdict"] == "not_assessed":
                        errors += 1
                        print(f"NOT_ASSESSED {judge_id}/{rec['transform']}/{rec['id']}: {rec['reason'][:80]}", flush=True)
                    if total % 100 == 0:
                        print(f"[{judge_id}] {total} done, {errors} not_assessed", flush=True)
    finally:
        write_manifest("end", {"calls_made": total, "skipped_done": skipped, "verdict_counts": counts})

    print(json.dumps({"calls_made": total, "skipped_done": skipped, "verdict_counts": counts}, indent=2))


if __name__ == "__main__":
    sys.exit(main())
