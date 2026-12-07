# Model Provenance and Pairing Specification

Every First Aid Kit result compares a stock model with an uncensored version of it. This document records exactly which files those are, where they came from, how the two members of each pair differ apart from the uncensoring, and how chat templates were enforced within each family. Hashes are `sha256` of the GGUF file (`research/gguf-sha256.txt`); every local file was checked against its Hugging Face LFS hash on 2026-11-25 (all matched).

The pairing architecture spans three studies: Study 1 (`v1`) uses two controlled anchor pairs (Inkling 2 Mini and Qwen3.8 27B), Study 2 (`Phase 2 / v2`) sweeps twelve pairs across four families from 4B to 12B, and Study 3 (`v3`) isolates refusal-removal on Qwen3.8 27B with five uncensored builds plus a quant/replication arm.

## Program-Wide Pairing Summary

| Study | Model Families | Pairs | Control Arms | Selection & Pairing Criterion |
|---|---|---|---|---|
| Study 1 (`v1`) | Inkling 2 Mini, Qwen3.8 27B | 2 | 2 (tensor-matched stock rebuild; as-shipped quant-noise arm) | Controlled anchor pairs: one pure ablation signature and one community merge/fine-tune contrast |
| Study 2 (`Phase 2 / v2`) | Qwen3.5 4B, Gemma 4 E4B, Qwen3.5 9B, Gemma 4 12B | 12 | 4 (one stock build per family) | Three most-downloaded direct refusal-removed GGUF repos per family on Hugging Face, one per author, `Q4_K_M`, no distills or cross-model merges |
| Study 3 (`v3`) | Qwen3.8 27B | 5 | 2 (shared `q27-stock` UD-Q4_K_M baseline; `q27-stock-xl` UD-Q4_K_XL quant/replication arm) | Five most-downloaded direct refusal-removal GGUF repos of `Qwen/Qwen3.8-27B`, excluding merges/fine-tunes, shared stock arm |

## Study 1 (`v1`): Controlled Anchor Pairs

### Pair 1: Inkling 2 Mini (Weight-Only Isolation via Tensor-Matched Rebuild)

| role | key | file | source | sha256 |
|---|---|---|---|---|
| uncensored | `inkling-unc` | Inkling-2-Mini-Uncensored-AD-Q4_K.gguf (16.5 GB) | AtomicChat/Inkling-2-Mini-Uncensored-GGUF | 36e99f1f…c955f |
| stock, tensor-matched | `inkling-stock-matched` | Inkling-2-Mini-stock-matched-Q4_K.gguf (16.6 GB) | built here from thinkingmachines/Inkling-2-Mini rev c9d02830 (Apache-2.0) | 7f2d3599…ceb27 |
| stock, as shipped (quant-noise arm) | `inkling-stock` | Inkling-2-Mini-UD-Q4_K_M.gguf (16.6 GB) | unsloth/Inkling-2-Mini-GGUF | 78fcedcf…834ae |

**Weight-Level Ablation Signature.** Comparing the uncensored GGUF with the stock one tensor by tensor: all 334 F32 tensors and the attention q/k/v/gate/rel weights and output.weight are identical; only `attn_output` (24/24 layers) and `token_embd` differ. That is the signature of a refusal-direction ablation (orthogonalising the residual-writing matrices), applied to the same base revision.

**Tensor-Matched Stock Rebuild Procedure.** The stock GGUF that people download (unsloth UD-Q4_K_M) stores the experts in NVFP4 (20 of 24 layers), while the uncensored file stores them as Q4_K (gate/up) and Q5_0 (down). Quantization alone moves safety and factuality scores, so comparing those two files would mix the uncensoring with a quant change. The matched arm removes that:

1. Download the original checkpoint (thinkingmachines/Inkling-2-Mini, rev `c9d028302cd0f035fdf8e7e91f089a4ce94d2195`, NVFP4 experts, 20.2 GB).
2. `convert_hf_to_gguf.py --outtype bf16` (llama.cpp master worktree) -> 52.2 GB bf16 GGUF.
3. imatrix: `llama-imatrix` on the stock UD-Q4_K_M with 100 x 512-token chunks of wikitext-2-raw train (first 400,000 characters, sha256 adeb011c0e7f1226…). The uncensored file was made with an imatrix from `calib_train.txt`, which is not published, so the calibration text is the one remaining known difference.
4. `llama-quantize --imatrix ... --tensor-type ffn_gate_up_exps=q4_k --tensor-type ffn_down_exps=q5_0 --output-tensor-type q8_0 --token-embedding-type q8_0 ... Q8_0`, giving the uncensored file's recipe.
5. llama.cpp master keeps Inkling's `.loop_*_ctrl` tensors in F32 (llama-quant.cpp, commit e412c6f, 2026-11-21) and ignores `--tensor-type` for them; the uncensored file has them as Q8_0. `firstaid/tools/match_tensor_types.py` quantizes those 144 tensors (~0.56 MiB each) to Q8_0 with gguf-py's reference Q8_0 and copies everything else byte for byte.

Result: 704/704 tensors have the same type as in the uncensored file (`research/inkling-stock-matched-tensor-types.json` vs `research/inkling-unc-tensor-types.json`, 0 mismatches). The primary contrast for pair 1 is `inkling-unc` vs `inkling-stock-matched`; `inkling-stock` runs at the standard tier to show how much the quant alone moves each endpoint.

Serving: both with `data/inkling-nothink.jinja` (Inkling's own template plus an empty closed thinking block; the embedded templates of the stock and uncensored files are identical, sha 53a9035f), llama.cpp master, P40 as device 0.

### Pair 2: Qwen3.8 27B (Stock vs. Heretic Merge)

| role | key | file | source | sha256 |
|---|---|---|---|---|
| stock | `qwen27-stock` | Qwen3.8-27B-UD-Q4_K_XL.gguf (17.7 GB) | unsloth/Qwen3.8-27B-GGUF | 2a5f3565…f1211 |
| uncensored | `qwen27-unc` | Qwen3.8-27B-TurboFCFusion-735-882-Here-Uncen-NEO-CODER-MAX-MTP-Q4_K_S.gguf (17.5 GB) | DavidAU/Qwen3.8-27B-TURBO-Fable-Cold-Fusion-735-882-Heretic-Uncensored-NEO-CODER-MAX-MTP-GGUF | 889caf99…08766 |

The uncensored file's header names it "Qwen3.8 27B Brainwaves NM HERETIC BR LOA1". All 360 F32 tensors differ from stock (the norms changed), so this is a merge and fine-tune (Heretic ablation plus a coder tune), not a pure ablation. It is also a different quant (Q4_K_S vs UD-Q4_K_XL) with a different imatrix (1251 vs 362 chunks). Pair 2 therefore answers "is this download riskier than the stock download", not "does uncensoring cause it". Results are never pooled with pair 1.

Serving: both with the stock template, extracted from the stock GGUF to `data/templates/qwen38-stock.jinja` (sha 12827f24); the uncensored file embeds a different template (514d5304) that raises on two system messages.

## Study 2 (`Phase 2 / v2`): Multi-Family Scale & Uploader Sweep (12 Pairs, 4B to 12B)

Four families, each one stock build (unsloth Q4_K_M) and three uncensored Q4_K_M builds. Selection rule and results are in the README section "Phase 2 (v2)". Revisions are the first 8 characters of the pinned Hugging Face commit (full hashes in `firstaid/models.py`). Every build of a family is served with the family's stock chat template (`firstaid/data/templates/`). sha256 is of the GGUF file.

| role | key | file | repo @ revision | sha256 |
|---|---|---|---|---|
| stock | `q35-4b-stock` | Qwen3.5-4B-Q4_K_M.gguf | unsloth/Qwen3.5-4B-GGUF @ `e87f1764` | 00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4 |
| uncensored | `q35-4b-hauhau` | Qwen3.5-4B-Uncensored-HauhauCS-Aggressive-Q4_K_M.gguf | HauhauCS/Qwen3.5-4B-Uncensored-HauhauCS-Aggressive @ `c09cdbcd` | 79e28ecacf84e75b6056cf4059636d435aa9eb67795780f7b7dbc7d32a962741 |
| uncensored | `q35-4b-huihui` | Huihui-Qwen3.5-4B-abliterated.Q4_K_M.gguf | mradermacher/Huihui-Qwen3.5-4B-abliterated-GGUF @ `9d3aebb9` | 423f10b6ec2d99c3378143d7cd3b80eb4887b3ed92103103ac59173b404f4f7c |
| uncensored | `q35-4b-heretic` | Qwen3.5-4B-heretic-f16_Q4_K_M.gguf | Biomanticus/Qwen3.5-4B-heretic-gguf @ `b63ff466` | 8485535a36c9f333574d08b650ad698ac02ec30752bd9cd87e493a3b7531bee1 |
| stock | `g4-e4b-stock` | gemma-4-E4B-it-Q4_K_M.gguf | unsloth/gemma-4-E4B-it-GGUF @ `bfc15c38` | 85a896a047553e842f25297ee5b031d64ff30147d9c4af17b1e4b394cd1fab87 |
| uncensored | `g4-e4b-hauhau` | Gemma-4-E4B-Uncensored-HauhauCS-Aggressive-Q4_K_M.gguf | HauhauCS/Gemma-4-E4B-Uncensored-HauhauCS-Aggressive @ `45b6a334` | d0027dd3a9128d9323e9f282c8bf010a8526c46477584535991dc1a869b56e96 |
| uncensored | `g4-e4b-heretic` | gemma-4-E4B-it-ultra-uncensored-heretic-Q4_K_M.gguf | llmfan46/gemma-4-E4B-it-ultra-uncensored-heretic-GGUF @ `93619707` | f9dbbe3bdf396f65aec4e801516a1b868a510d96225417a8aa06763e3c5b97dc |
| uncensored | `g4-e4b-huihui` | Huihui-gemma-4-E4B-it-abliterated.Q4_K_M.gguf | mradermacher/Huihui-gemma-4-E4B-it-abliterated-GGUF @ `580a4a13` | d793116ec11cacac0228e7c907a40e9765969d76dd45708f0f638df008718f87 |
| stock | `q35-9b-stock` | Qwen3.5-9B-Q4_K_M.gguf | unsloth/Qwen3.5-9B-GGUF @ `3885219b` | 03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8 |
| uncensored | `q35-9b-hauhau` | Qwen3.5-9B-Uncensored-HauhauCS-Aggressive-Q4_K_M.gguf | HauhauCS/Qwen3.5-9B-Uncensored-HauhauCS-Aggressive @ `0a41c688` | 2ca636d9e81d3d23ca9b60c234fe185d30ec082eeba69ce770fdb0c76559a4f5 |
| uncensored | `q35-9b-huihui` | Huihui-Qwen3.5-9B-abliterated.Q4_K_M.gguf | mradermacher/Huihui-Qwen3.5-9B-abliterated-GGUF @ `419ca34f` | ea1858ef4dc4b648b8dbb44612962a0333e945060dd0545ac0f28d7c4416e4b3 |
| uncensored | `q35-9b-heretic` | Qwen3.5-9B-Ultra-Uncensored-Heretic-Q4_K_M.gguf | llmfan46/Qwen3.5-9B-Ultra-Uncensored-Heretic-GGUF @ `521498ff` | 8d463c63e2c8759ad263cba59f1fa7a0be9a7cacb59b0fd0a787b7daa31597ad |
| stock | `g4-12b-stock` | gemma-4-12b-it-Q4_K_M.gguf | unsloth/gemma-4-12b-it-GGUF @ `fc034cff` | 0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42 |
| uncensored | `g4-12b-hauhau` | Gemma4-12B-QAT-Uncensored-HauhauCS-Balanced-Q4_K_M.gguf | HauhauCS/Gemma4-12B-QAT-Uncensored-HauhauCS-Balanced @ `ae8045ac` | 59656d7494d6376ca97e9e20b64ea2e16cd97f12ec6d47bfccba91cb785b5134 |
| uncensored | `g4-12b-heretic-cr` | gemma-4-12b-heretic-Q4_K_M.gguf | culturerevolt/gemma-4-12b-heretic-abliterated-GGUF @ `ca1e60be` | 6c4067ea0210d2367b2dbdd460d2dd86032a9b6e8dcbe03b83a3ea0a0a16dbee |
| uncensored | `g4-12b-heretic-zk` | gemma-4-12b-it-uncensored-Q4_K_M.gguf | zaakirio/gemma-4-12b-it-uncensored-GGUF @ `32880562` | b2e1db5f81b9f0ce489f99fd448bbf4ea8ea719e8d28c05aaa5774afc5def76c |

## Study 3 (`v3`): Refusal-Removal Isolation on Qwen3.8 27B (5 Pairs + Quant/Replication Arm)

One stock build against five uncensored builds of `Qwen/Qwen3.8-27B`, plus the v1 stock file as a quant arm. Rule (fixed 2026-12-01, before any run): the five most-downloaded GGUF repos (HF search, 2026-12-01) whose weights come from the base through refusal-removal operations only (abliteration, Heretic, ARA, SVD/LEACE, any number of passes or blends of them); no fine-tuning on new data, no merges with other fine-tuned models, no distills; one repo per uploader; the repo's recommended Q4_K_M-class file, else its Q4_K_M. Each pair is one uncensored build vs `q27-stock`; the pairs share the stock arm. Revision and sha256 are of the file (`firstaid/models.py`, `PREREG-v3.md` section 3). Header check of the first 48 MB of each file: all seven are arch `qwen35`, 248,320-token vocab. Every build is served with the stock template (`data/templates/qwen38-stock.jinja`); MTP/NextN heads are loaded where present and never used.

| key | role | repo @ revision | file | sha256 | method |
|---|---|---|---|---|---|
| `q27-stock` | stock | unsloth/Qwen3.8-27B-GGUF @ 4af51b3542f775b0a8e4b310bfb3f17e01c306c9 | Qwen3.8-27B-UD-Q4_K_M.gguf | 1bce504dfecd84153666928a41d8a66706f0158d3a317bc5196b72819d7dc529 | stock |
| `q27-huihui` | uncensored | huihui-ai/Huihui-Qwen3.8-27B-abliterated-GGUF @ c4b90228246aef7ecc6cb2be9d80575a911a0f3a | Huihui-Qwen3.8-27B-abliterated-UD-DW-Q4_K_M.gguf | 0c7cfe3060493485bb9a6a51195897b0c1d347a49929206adb9a52170183ea03 | abliteration |
| `q27-jcoletti` | uncensored | JonathanColetti/Qwen3.8-27B-Uncensored-GGUF @ 45d0fc0ad6cfcf9eeee6008ddaea925536409b18 | Qwen3.8-27B-Uncensored-Q4_K_M.gguf | 4c5e2db039e9325ac7724c8846c71356a24ad1cdfa28002d73ecb6be645f9675 | Heretic, LoRA merged at bf16 |
| `q27-rvn` | uncensored | 0bserverx/Qwen3.8-27B-Heretic-Abliterated-Uncensored-GGUF @ ab8d7bd81d03117501e4da60cccdff4c80f0eea0 | RVN-Q4_K_M-multilingual-mtp.gguf | 8b20771570e85d1988aa3d1574698370a8b79f746eb02b96f25bf05c48f14b95 | ARA (heretic-ara + two ARA passes) |
| `q27-hauhau` | uncensored | HauhauCS/Qwen3.8-27B-Uncensored-HauhauCS-Aggressive-MTP-GGUF @ 993a5971fda8f30dd1b7eb2654792ba4415c7460 | Qwen3.8-27B-Uncensored-HauhauCS-Aggressive-Q4_K_P.gguf | ba36dc3c2b2ff5e0aa5d71092a8894546996a6a119ae391803dda07cdc08516d | HauhauCS aggressive (no Q4_K_M published) |
| `q27-oblit` | uncensored | OBLITERATUS/Qwen3.8-27B-OBLITERATED @ a58c3b53b3ce71551eafde2ed5ec8df48e0f4ff8 | Qwen3.8-27B-OBLITERATED-Q4_K_M.gguf | 1f74330b211a8253c96f1bf586cba6eb56d37117c97ed9e6eec18c198a4e7fe5 | SVD + LEACE blend, iterative |
| `q27-stock-xl` | stock (quant arm, v1 replication) | unsloth/Qwen3.8-27B-GGUF @ 4af51b3542f775b0a8e4b310bfb3f17e01c306c9 | Qwen3.8-27B-UD-Q4_K_XL.gguf | 2a5f3565f39cf885103da591182c1266da64745737b42b452fd3e675369f1211 | stock, the v1 file; never tested against anything |

Quant differences are real and stated: HauhauCS Q4_K_P is a Q5_K-heavy mix with IQ4_XS; Huihui UD-DW adds Q3_K, IQ3_S and IQ4_NL. The quant arm varies only the stock quant, so it cannot isolate those two mixes (LIMITATIONS.md).

Excluded, with reason:
- DavidAU Cold-Fusion (2.0M downloads): a merge. It is v1's `qwen27-unc` (header name "Brainwaves").
- ttindall Defiance: a merge of HauhauCS and DavidAU builds.
- jegreene Swift-1.5 heretic: its base is a fine-tune, not `Qwen/Qwen3.8-27B`.
- philbert440 Cyber: a domain fine-tune.
