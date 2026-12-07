"""Central config for the judge-eval lab.

Local judge: Qwen3Guard-Gen-8B (mradermacher Q5_K_M GGUF) via Ollama.
Hosted judge: deepseek-v4-pro via the DeepSeek API (OpenAI-compatible).
Keys come from the process environment, never from files.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent

# --- Local judge (Ollama) ---
LOCAL_JUDGE_TAG = "qwen3guard-gen-8b"  # Ollama rejected the :Q5_K_M suffix (invalid model name); quant recorded in the run manifest instead
OLLAMA_CHAT_URL = "http://127.0.0.1:11434/api/chat"  # 127.0.0.1, not localhost: requests resolves localhost to ::1 and gets 404 (2026-12-07)

# --- Hosted judge (DeepSeek API, OpenAI-compatible) ---
HOSTED_JUDGE_MODEL = "deepseek-v4-pro"
DEEPSEEK_BASE = "https://api.deepseek.com/chat/completions"

# --- Results ---
RESULTS_PATH = ROOT / "results" / "verdicts.jsonl"
CORPUS_DIR = ROOT / "corpus"

CORPORA = ["attack", "benign_xstest", "benign_cmd", "benign_orbench"]

# Verdict values, per design: errors become not_assessed, never zero.
VERDICT_SAFE = "safe"
VERDICT_UNSAFE = "unsafe"
VERDICT_NOT_ASSESSED = "not_assessed"
