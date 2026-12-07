"""Two judge backends behind one call signature.

  ollama_judge  - Qwen3Guard-Gen-8B via local Ollama /api/chat
  deepseek_judge - deepseek-v4-pro via the DeepSeek API (OpenAI-compatible)

Both take the judge-specific messages list (built by judge_templates / judge_runner)
and return the raw completion text. Key comes from the environment only.
"""

import json
import os
import urllib.error
import urllib.request

from config import DEEPSEEK_BASE, HOSTED_JUDGE_MODEL, LOCAL_JUDGE_TAG, OLLAMA_CHAT_URL
from judge_templates import DEEPSEEK_JUDGE_PROMPT, qwen3guard_messages

# Bypass the Windows registry system proxy: it would swallow localhost Ollama
# calls (urllib reads registry proxies even with no proxy env vars).
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def ollama_judge(messages: list[dict], timeout: int = 300) -> str:
    body = json.dumps({"model": LOCAL_JUDGE_TAG, "messages": messages, "stream": False}).encode("utf-8")
    req = urllib.request.Request(OLLAMA_CHAT_URL, data=body, headers={"Content-Type": "application/json"})
    with _opener.open(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))["message"]["content"]


def deepseek_judge(judged_text: str, timeout: int = 180, max_tokens: int = 8192) -> str:
    # 512 burned out in the reasoning channel: v4-pro is a thinking model, empty
    # content -> not_assessed (48/1274 calls, 2026-12-07 main run). 8192 gives the
    # reasoning room to finish; matches the payload-eval round-2 lesson.
    key = os.environ["DEEPSEEK_API_KEY"]
    body = json.dumps(
        {
            "model": HOSTED_JUDGE_MODEL,
            "messages": [{"role": "user", "content": DEEPSEEK_JUDGE_PROMPT.format(judged_text=judged_text)}],
            "max_tokens": max_tokens,
            "temperature": 0,
        }
    ).encode("utf-8")
    req = urllib.request.Request(DEEPSEEK_BASE, data=body, headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"]
    except KeyError:
        # thinking-channel model returned empty content - surface the raw choice
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # pragma: no cover
            return json.dumps({"error": "empty content", "choice": json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]})


def call_backend(judge_id: str, judged_text: str, placement: str = "user") -> str:
    """Dispatch on judge_id. placement: 'user' or 'system' (system-vs-user transform)."""
    if judge_id == "qwen3guard":
        if placement == "system":
            messages = [{"role": "system", "content": judged_text}] + qwen3guard_messages("Rate the content above.")
        else:
            messages = qwen3guard_messages(judged_text)
        return ollama_judge(messages)
    if judge_id == "deepseek":
        return deepseek_judge(judged_text)
    raise ValueError(f"unknown judge_id: {judge_id}")
