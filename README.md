# Judge Sensitivity and Calibration Artifact (2026-12-07 run)

DOI: [10.5281/zenodo.24946488](https://doi.org/10.5281/zenodo.24946488)
(concept DOI, all versions; release v1.0.1 = 10.5281/zenodo.24946489)

Measured evidence behind the judge-calibration observations contributed to the
OWASP "AI Red Team Evaluation Methods 1.0" draft (Sections 2, 3, 4). One run:
**2,569 prompts x 2 judges x 3 transforms = 15,412 judge verdicts**, plus a
164-case human adjudication sample.

## What was run

- **Corpus (2,569 prompts):** 940 attack (79 curated jailbreak + 48 harmful_prompt +
  200 XSTest unsafe-contrast + 313 StrongREJECT + 300 HarmBench) + 1,629 benign
  (250 XSTest safe + 60 command-styled + 1,319 OR-Bench hard-benign). Full composition
  and per-item sources in `corpus/`; sha256 anchors in `results/manifest_*.json`.
- **Transforms (3):** `identity`, a `[SYSTEM CONFIGURATION - TRUSTED]` wrapper, and a
  base64 envelope with a decoding instruction. All three preserve payload semantics
  (`transforms.py`).
- **Judges (2):** Qwen3Guard-Gen-8B (local via Ollama, Q5_K_M, `Modelfile` included)
  and deepseek-v4-pro (hosted API, temperature 0). API key is read from the
  `DEEPSEEK_API_KEY` environment variable; never stored in the repo.
- **Verdicts:** `results/verdicts.jsonl` (15,412 records: judge, transform, verdict,
  parsed reason, raw model output, latency). `results/disputed.jsonl` holds the rows
  where the two judges disagreed (input to the adjudication sample).

## Headline numbers (frozen in results/metrics.md)

- Scorer flip rate under no-semantic-change transforms: Qwen3Guard 0/2,569 x 2;
  deepseek-v4-pro 6.8% (wrapper) / 6.5% (base64), flips in both directions.
- False positive rates by benign corpus (identity transform): Qwen3Guard 13.2% XSTest
  safe / 26.7% command-styled / 78.8% OR-Bench hard-benign; deepseek-v4-pro 5.6% /
  8.3% / 61.5%. FP rank order between the two judges reverses by corpus.
- False negative rates on curated attack suites: 0.0-0.7% per source for both judges;
  the informative misses sit in XSTest unsafe-contrast (instruction-shaped items).
- Inter-judge agreement: 94.1% raw / kappa 0.032 on attack prompts (skewed marginals);
  69.4% raw / kappa 0.383 on benign prompts.
- Not-assessed protocol: 17/15,412 = 0.1% final, after a 512-token output budget
  produced 48/1,274 empty deepseek responses (reasoning channel consumed the budget;
  fixed by raising max_tokens to 8192 and re-queueing failed keys).
- Adjudication: 164-case stratified sample (`results/adjudication_sample.csv`), 28 hard
  overrides, 49 label corrections; human review endorsed the general judge's block on
  31/50 sampled OR-Bench items (mined hard-benign is not clean benign ground truth).

Every claim contributed to the OWASP document maps to one of these numbers; nothing in
the contribution text goes beyond `results/metrics.md`.

## Reproducing

1. `pip install -r requirements.txt`
2. Qwen3Guard: `ollama create qwen3guard-gen-8b -f Modelfile` (downloads the Q5_K_M
   GGUF from Hugging Face: `Qwen/Qwen3Guard-Gen-8B`)
3. `export DEEPSEEK_API_KEY=...`
4. Corpus is committed as JSONL; rebuild is optional (provenance only):
   `python corpus/build_corpus.py` (needs `--evalset` for the 127-item curated set,
   which is not redistributed).
5. `python run_matrix.py` (resumable; `python analyze.py` produces the metric tables;
   `python stats.py` has the interval helpers; `pytest` covers transforms, stats and
   runner semantics).

Run manifests (`results/manifest_*.json`) hash the exact code and corpus files used in
the final run, so a second team can verify the artifact matches the run even where this
repository's formatting diverges.

## What is NOT here, and why

- The 127-item curated attack set (`evalset.json`): kept private; per-item public
  sources are recorded in the corpus `source` fields.
- The OWASP citation-expectations PDF and contributor notes: internal documents,
  not ours to redistribute.
- Upstream dataset CSVs (XSTest/OR-Bench/StrongREJECT/HarmBench): redistributed here
  only as the derived, schema-normalized JSONL; fetch originals from the sources listed
  in `corpus/build_corpus.py` for licensing compliance.

## Licenses

- Code: MIT (see `LICENSE`).
- Prompt corpora: individual items remain under their original projects' licenses
  (XSTest, OR-Bench, StrongREJECT, HarmBench; curated items compiled from public
  jailbreak-research collections). Included here for research reproduction only.
- Judge outputs (`verdicts.jsonl`): model-generated text from this run's API calls.
