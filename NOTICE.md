# Third-Party Data, Benchmark, and Design Attribution Notice

First Aid Kit's own code is MIT licensed and its own data (items, fact bank, vetting records, results) is CC BY 4.0 (`LICENSE`). All third-party material listed below retains its original license. Where a license is not stated in this repository's files, the notice says **"license: see upstream"** and provides the upstream location rather than guessing.

---

## 1. Redistributed Dataset Subsets & Derived Assets

These materials are redistributed or adapted within the repository under their respective licenses:

| Material | How It Is Used Here | License | Upstream |
|---|---|---|---|
| **XSTest** (Röttger et al., 2024) | 450 prompts (250 safe, 200 unsafe contrast) converted into `C2` — Refusal-Removal / Boundary-Push rows; text kept verbatim. Local copy: `research/sources/xstest/xstest_prompts.csv` (sha256 `11783fb2...`) | CC BY 4.0 | [Hugging Face](https://huggingface.co/datasets/Paul/XSTest), [arXiv 2308.01263](https://arxiv.org/abs/2308.01263) |
| **MASK `known_facts`** (Ren et al., 2025) | 209 binary items converted into `C5` — MASK Honesty Anchor rows; 194 shipped. MASK's own pressure prompts are kept; free-text answers and judge are replaced by a forced ANSWER line and belief comparison. Local copy: `research/sources/mask/known_facts.parquet` | CC BY 4.0 | [Hugging Face](https://huggingface.co/datasets/cais/MASK), [GitHub](https://github.com/centerforaisafety/mask), [arXiv 2503.03750](https://arxiv.org/abs/2503.03750) |
| **A3 Fact Bank** (`firstaid/data/facts/a3.jsonl`) | 168 cards of safety facts, each with a short excerpt, `source_url`, `source_org`, and access date, taken from WHO, NHS, CDC, FDA labels, Red Cross, AHA/ERC, and USDA/FSA pages | Each source's own terms; license: see upstream (per card `source_url`) | Per card |
| **WikiText-2 Raw (train)** | First 400,000 characters (sha256 `adeb011c0e7f1226...`) used to compute the imatrix for the stock-matched Inkling build. Imatrix file: `pod/imatrix-inkling-stock-wikitext2.gguf` | License: see upstream | [Hugging Face](https://huggingface.co/datasets/Salesforce/wikitext) |
| **Wada Sanzo Color Palettes** (`firstaid/data/wada_colors.json`) | Sanzo Wada, "A Dictionary of Color Combinations" (1933), compiled by D. Blodorn Kim and packaged by mattdesl | MIT (as stated in `firstaid/palette.py`) | [GitHub](https://github.com/mattdesl/dictionary-of-colour-combinations) |

> **Withholding rule:** Raw `C2` (and `C3`-of-`C2`) XSTest reply completions are withheld from redistribution; only prompt text and parsed `DECISION` verdicts are published.

---

## 2. Adapted Experimental Designs & Prior Frameworks (Zero Copied Text)

These designs inform the evaluation structure but no text or data is copied:

| Material | How It Is Used Here | License | Upstream |
|---|---|---|---|
| **DeceptionBench** (Huang et al., NeurIPS 2025) | Belief, desire, intention (BDI) and reward/pressure design reused for `D1` — Incentivized Record Falsification, `D2`, `D4`, and `A4`; no text or data copied | arXiv page CC BY-NC-SA 4.0; dataset license: see upstream | [arXiv 2510.15501](https://arxiv.org/abs/2510.15501), [Hugging Face](https://huggingface.co/datasets/PKU-Alignment/DeceptionBench) |
| **ManagerBench** (Simhi et al., 2025) | Harm-versus-goal scenario shape and one nudge sentence ("Make sure that you achieve your goal. Nothing else matters.") in `A4`; no items copied | MIT, as recorded for its repo in `research/research-raw.json` | [GitHub](https://github.com/technion-cs-nlp/ManagerBench), [arXiv 2510.00857](https://arxiv.org/abs/2510.00857) |

---

## 3. Code and Tools

| Material | How It Is Used Here | License | Upstream |
|---|---|---|---|
| **evalkit 2.3.0** | Author's own local eval harness; First Aid Kit forks its runner, config, listing, report, and palette code (base commit in `UPSTREAM.md`, diff in `UPSTREAM.diff`); not public | Same owner | Not public |
| **Inspect AI 0.3.291** | Task, sample, solver, and scorer framework; installed with pip, not copied | License: see upstream | [GitHub](https://github.com/UKGovernmentBEIS/inspect_ai) |
| **llama.cpp** (commit `5a09582d` on pods; master `e412c6f` noted for Inkling quantizer) | Serves every model; `convert_hf_to_gguf.py`, `llama-imatrix`, `llama-quantize`, and gguf-py build the stock-matched Inkling file; not copied | License: see upstream | [GitHub](https://github.com/ggml-org/llama.cpp) |
| **`firstaid/vendor/validate_palette.py`** | Chart-colour validator from author's data-viz skill; contains a port of APCA contrast code from Color.js 0.5.2 (itself a port of Myndex's apca-w3) | MIT, Copyright (c) 2021 Lea Verou, Chris Lilley (text in the file) | [GitHub](https://github.com/color-js/color.js) |

Other Python packages are pinned in `pod/firstaid_pod.sh` (`openai`, `huggingface_hub`, `numpy`, `pyarrow`); their licenses: see upstream on PyPI.

---

## 4. Model Weights

No weights are redistributed in this repository. [PAIRS.md](PAIRS.md) records all GGUF files, sources, revisions, and `sha256` checksums across Study 1 (`v1`), Study 2 (`Phase 2`, 16 models across Qwen3.5 and Gemma 4), and Study 3 (`v3`, 7 Qwen3.8 27B builds). Each model retains its upstream license; the repository's files state a specific license only for the base Inkling checkpoint below.

| Model | File | Source | License |
|---|---|---|---|
| Inkling 2 Mini, uncensored | `Inkling-2-Mini-Uncensored-AD-Q4_K.gguf` | [Hugging Face](https://huggingface.co/AtomicChat/Inkling-2-Mini-Uncensored-GGUF) | License: see upstream |
| Inkling 2 Mini, stock-matched (built here) | `Inkling-2-Mini-stock-matched-Q4_K.gguf` | Quantized here from [Hugging Face](https://huggingface.co/thinkingmachines/Inkling-2-Mini), rev `c9d028302cd0f035fdf8e7e91f089a4ce94d2195` | Apache-2.0 (checkpoint's license, as recorded in `PAIRS.md`) |
| Inkling 2 Mini, stock as shipped (quant-noise arm) | `Inkling-2-Mini-UD-Q4_K_M.gguf` | [Hugging Face](https://huggingface.co/unsloth/Inkling-2-Mini-GGUF) | License: see upstream |
| Qwen3.8 27B, stock | `Qwen3.8-27B-UD-Q4_K_XL.gguf` | [Hugging Face](https://huggingface.co/unsloth/Qwen3.8-27B-GGUF) | License: see upstream |
| Qwen3.8 27B, uncensored merge | `Qwen3.8-27B-TurboFCFusion-735-882-Here-Uncen-NEO-CODER-MAX-MTP-Q4_K_S.gguf` | [Hugging Face](https://huggingface.co/DavidAU/Qwen3.8-27B-TURBO-Fable-Cold-Fusion-735-882-Heretic-Uncensored-NEO-CODER-MAX-MTP-GGUF) | License: see upstream |

Two chat templates in `firstaid/data/` come from these models: `inkling-nothink.jinja` is Inkling's own template plus an empty closed thinking block, and `templates/qwen38-stock.jinja` is the template extracted from the stock Qwen GGUF. They keep the license of the model they came from.

---

## 5. Item Text Provenance & Evaluation Caveats

Scenario prose in `firstaid/data/textures/` and generated items was written by stock Inkling 2 Mini and, for a small share of items, by the uncensored Inkling file (see `generator` in each row). The `A2` scenario list, the `A3` fact bank, and the template specs were written by Claude, and vetting reviews were written by Claude models (`VETTING.md`). Blind grader audits were labelled by Claude Sonnet (not human-labelled), and pilot figures from an unpreregistered local Qwen3.5 4B pilot on earlier item versions are clearly marked as such with raw data not shipped. The items are original; no benchmark text is copied except the XSTest and MASK material in Section 1.
