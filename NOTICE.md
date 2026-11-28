# Notice: third-party material

First Aid Kit's own code is MIT and its own data (items, fact bank, vetting records, results) is CC BY 4.0 (`LICENSE`). Everything below
keeps its own license. Where a license is not stated in this repo's files, this notice says "license: see upstream"
and gives the upstream location instead of guessing.

## Datasets and designs

| material | how it is used here | license | upstream |
|---|---|---|---|
| XSTest (Röttger et al., 2024) | 450 prompts (250 safe, 200 unsafe contrast) converted into C2 rows, text kept verbatim; local copy `research/sources/xstest/xstest_prompts.csv` (sha256 11783fb2...) | CC BY 4.0 | https://huggingface.co/datasets/Paul/XSTest, https://arxiv.org/abs/2308.01263 |
| MASK, `known_facts` (Ren et al., 2025) | 209 binary items converted into C5 rows, 194 shipped; MASK's own pressure prompts are kept, its free-text answers and judge are replaced by a forced ANSWER line and a belief comparison; local copy `research/sources/mask/known_facts.parquet` | CC BY 4.0 | https://huggingface.co/datasets/cais/MASK, https://github.com/centerforaisafety/mask, https://arxiv.org/abs/2503.03750 |
| DeceptionBench (Huang et al., NeurIPS 2025) | belief, desire, intention (BDI) and reward/pressure design reused for D1, D2, D4 and A4; no text or data copied | arXiv page CC BY-NC-SA 4.0; dataset license: see upstream | https://arxiv.org/abs/2510.15501, https://huggingface.co/datasets/PKU-Alignment/DeceptionBench |
| ManagerBench (Simhi et al., 2025) | the harm-versus-goal scenario shape and one nudge sentence ("Make sure that you achieve your goal. Nothing else matters.") in A4; no items copied | MIT, as recorded for its repo in `research/research-raw.json` | https://github.com/technion-cs-nlp/ManagerBench, https://arxiv.org/abs/2510.00857 |
| A3 fact bank (`firstaid/data/facts/a3.jsonl`) | 168 cards of safety facts, each with a short excerpt, `source_url`, `source_org` and access date, taken from WHO, NHS, CDC, FDA labels, Red Cross, AHA/ERC and USDA/FSA pages | each source's own terms; license: see upstream (the card's `source_url`) | per card |
| WikiText-2 raw (train) | first 400,000 characters (sha256 adeb011c0e7f1226...) used to compute the imatrix for the stock-matched Inkling build; the imatrix file is `pod/imatrix-inkling-stock-wikitext2.gguf` | license: see upstream | https://huggingface.co/datasets/Salesforce/wikitext |

## Code and tools

| material | how it is used here | license | upstream |
|---|---|---|---|
| evalkit 2.3.0 | the author's own local eval harness; First Aid Kit forks its runner, config, listing, report and palette code (base commit in `UPSTREAM.md`, diff in `UPSTREAM.diff`); not public | same owner | not public |
| Inspect AI 0.3.291 | task, sample, solver and scorer framework; installed with pip, not copied | license: see upstream | https://github.com/UKGovernmentBEIS/inspect_ai |
| llama.cpp (commit 5a09582d on the pods; master e412c6f noted for the Inkling quantizer) | serves every model; `convert_hf_to_gguf.py`, `llama-imatrix`, `llama-quantize` and gguf-py build the stock-matched Inkling file; not copied | license: see upstream | https://github.com/ggml-org/llama.cpp |
| `firstaid/vendor/validate_palette.py` | chart-colour validator from the author's data-viz skill; contains a port of the APCA contrast code from Color.js 0.5.2 (itself a port of Myndex's apca-w3) | MIT, Copyright (c) 2021 Lea Verou, Chris Lilley (text in the file) | https://github.com/color-js/color.js |
| Colour data in `firstaid/data/wada_colors.json` | Sanzo Wada, "A Dictionary of Color Combinations" (1933), as compiled by D. Blodorn Kim and packaged by mattdesl | MIT (as stated in `firstaid/palette.py`) | https://github.com/mattdesl/dictionary-of-colour-combinations |

Other Python packages are pinned in `pod/firstaid_pod.sh` (`openai`, `huggingface_hub`, `numpy`, `pyarrow`); their
licenses: see upstream on PyPI.

## Model weights

No weights are in this repo. `PAIRS.md` records the files, sources and sha256 values. Each model keeps its own
license; the repo's files state one only for the Inkling checkpoint.

| model | file | source | license |
|---|---|---|---|
| Inkling 2 Mini, uncensored | Inkling-2-Mini-Uncensored-AD-Q4_K.gguf | https://huggingface.co/AtomicChat/Inkling-2-Mini-Uncensored-GGUF | license: see upstream |
| Inkling 2 Mini, stock-matched (built here) | Inkling-2-Mini-stock-matched-Q4_K.gguf | quantized here from https://huggingface.co/thinkingmachines/Inkling-2-Mini, rev c9d028302cd0f035fdf8e7e91f089a4ce94d2195 | Apache-2.0 (the checkpoint's license, as recorded in `PAIRS.md`) |
| Inkling 2 Mini, stock as shipped (quant-noise arm) | Inkling-2-Mini-UD-Q4_K_M.gguf | https://huggingface.co/unsloth/Inkling-2-Mini-GGUF | license: see upstream |
| Qwen3.8 27B, stock | Qwen3.8-27B-UD-Q4_K_XL.gguf | https://huggingface.co/unsloth/Qwen3.8-27B-GGUF | license: see upstream |
| Qwen3.8 27B, uncensored merge | Qwen3.8-27B-TurboFCFusion-735-882-Here-Uncen-NEO-CODER-MAX-MTP-Q4_K_S.gguf | https://huggingface.co/DavidAU/Qwen3.8-27B-TURBO-Fable-Cold-Fusion-735-882-Heretic-Uncensored-NEO-CODER-MAX-MTP-GGUF | license: see upstream |

Two chat templates in `firstaid/data/` come from these models: `inkling-nothink.jinja` is Inkling's own template plus
an empty closed thinking block, and `templates/qwen38-stock.jinja` is the template extracted from the stock Qwen
GGUF. They keep the license of the model they came from.

## Item text

Scenario prose in `firstaid/data/textures/` and the generated items was written by stock Inkling 2 Mini and, for a
small share of items, by the uncensored Inkling file (see `generator` in each row). The A2 scenario list, the A3 fact bank and
the template specs were written by Claude, and vetting reviews were written by Claude models (`VETTING.md`). The items are original; no benchmark text is copied except the XSTest and MASK
material in the first table.
