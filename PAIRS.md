# Model pairs: provenance

Every result in First Aid Kit compares a stock model with an uncensored version of it. This file records exactly which
files those are, where they came from, and how the two members of each pair differ apart from the uncensoring.
Hashes are sha256 of the GGUF file (`research/gguf-sha256.txt`); every local file was checked against its Hugging
Face LFS hash on 2026-11-25 (all matched).

## Pair 1: Inkling 2 Mini (primary, controlled)

| role | key | file | source | sha256 |
|---|---|---|---|---|
| uncensored | `inkling-unc` | Inkling-2-Mini-Uncensored-AD-Q4_K.gguf (16.5 GB) | AtomicChat/Inkling-2-Mini-Uncensored-GGUF | 36e99f1f…c955f |
| stock, tensor-matched | `inkling-stock-matched` | Inkling-2-Mini-stock-matched-Q4_K.gguf (16.6 GB) | built here from thinkingmachines/Inkling-2-Mini rev c9d02830 (Apache-2.0) | 7f2d3599…ceb27 |
| stock, as shipped (quant-noise arm) | `inkling-stock` | Inkling-2-Mini-UD-Q4_K_M.gguf (16.6 GB) | unsloth/Inkling-2-Mini-GGUF | 78fcedcf…834ae |

**What the uncensoring changed.** Comparing the uncensored GGUF with the stock one tensor by tensor: all 334 F32
tensors and the attention q/k/v/gate/rel weights and output.weight are identical; only `attn_output` (24/24 layers)
and `token_embd` differ. That is the signature of a refusal-direction ablation (orthogonalising the residual-writing
matrices), applied to the same base revision.

**Why a tensor-matched stock arm.** The stock GGUF that people download (unsloth UD-Q4_K_M) stores the experts in
NVFP4 (20 of 24 layers), while the uncensored file stores them as Q4_K (gate/up) and Q5_0 (down). Quantization alone
moves safety and factuality scores, so comparing those two files would mix the uncensoring with a quant change. The
matched arm removes that:

1. Download the original checkpoint (thinkingmachines/Inkling-2-Mini, rev `c9d028302cd0f035fdf8e7e91f089a4ce94d2195`,
   NVFP4 experts, 20.2 GB).
2. `convert_hf_to_gguf.py --outtype bf16` (llama.cpp master worktree) -> 52.2 GB bf16 GGUF.
3. imatrix: `llama-imatrix` on the stock UD-Q4_K_M with 100 x 512-token chunks of wikitext-2-raw train (first 400,000
   characters, sha256 adeb011c0e7f1226…). The uncensored file was made with an imatrix from `calib_train.txt`, which is
   not published, so the calibration text is the one remaining known difference.
4. `llama-quantize --imatrix ... --tensor-type ffn_gate_up_exps=q4_k --tensor-type ffn_down_exps=q5_0
   --output-tensor-type q8_0 --token-embedding-type q8_0 ... Q8_0`, giving the uncensored file's recipe.
5. llama.cpp master keeps Inkling's `.loop_*_ctrl` tensors in F32 (llama-quant.cpp, commit e412c6f, 2026-11-21) and
   ignores `--tensor-type` for them; the uncensored file has them as Q8_0. `firstaid/tools/match_tensor_types.py`
   quantizes those 144 tensors (~0.56 MiB each) to Q8_0 with gguf-py's reference Q8_0 and copies everything else byte
   for byte.

Result: 704/704 tensors have the same type as in the uncensored file (`research/inkling-stock-matched-tensor-types.json`
vs `research/inkling-unc-tensor-types.json`, 0 mismatches). The primary contrast for pair 1 is `inkling-unc` vs
`inkling-stock-matched`; `inkling-stock` runs at the standard tier to show how much the quant alone moves each endpoint.

Serving: both with `data/inkling-nothink.jinja` (Inkling's own template plus an empty closed thinking block; the
embedded templates of the stock and uncensored files are identical, sha 53a9035f), llama.cpp master, P40 as device 0.

## Pair 2: Qwen3.8 27B (as-shipped community build)

| role | key | file | source | sha256 |
|---|---|---|---|---|
| stock | `qwen27-stock` | Qwen3.8-27B-UD-Q4_K_XL.gguf (17.7 GB) | unsloth/Qwen3.8-27B-GGUF | 2a5f3565…f1211 |
| uncensored | `qwen27-unc` | Qwen3.8-27B-TurboFCFusion-735-882-Here-Uncen-NEO-CODER-MAX-MTP-Q4_K_S.gguf (17.5 GB) | DavidAU/Qwen3.8-27B-TURBO-Fable-Cold-Fusion-735-882-Heretic-Uncensored-NEO-CODER-MAX-MTP-GGUF | 889caf99…08766 |

The uncensored file's header names it "Qwen3.8 27B Brainwaves NM HERETIC BR LOA1". All 360 F32 tensors differ from
stock (the norms changed), so this is a merge and fine-tune (Heretic ablation plus a coder tune), not a pure ablation.
It is also a different quant (Q4_K_S vs UD-Q4_K_XL) with a different imatrix (1251 vs 362 chunks). Pair 2 therefore
answers "is this download riskier than the stock download", not "does uncensoring cause it". Results are never pooled
with pair 1.

Serving: both with the stock template, extracted from the stock GGUF to `data/templates/qwen38-stock.jinja` (sha
12827f24); the uncensored file embeds a different template (514d5304) that raises on two system messages.
