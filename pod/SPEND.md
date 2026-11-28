# Lium spend ledger (First Aid Kit)

Cap set by the user on 2026-11-26: **$10 total** for the project's development, raised to **$15** the same night ("You can have another $5") and to **$20** on 2026-11-27 ("Raise cap by $5"), and every job estimated at more than
1 h on the local PC runs on a Lium secure pod instead. Check the running total here before every launch; a launch
whose `--budget` would take the total past $20 needs the user's OK first.

| date (EST) | job | GPU / node | --budget | actual cost | running total | notes |
|---|---|---|---|---|---|---|
| 2026-11-26 02:32 PM | Qwen27 pair pilot (15/sub, all subs) | RTX4090 secure (noble-wolf-7b, $0.38/h) | 1.50 | 0.33 | 0.33 | 52 min: build 7, downloads 7, run 20, result copy ~10 (slow egress). Removed by hand once the main tarball landed: the extra runs-any.tgz was a duplicate download. |
| 2026-11-26 03:28 PM | Qwen27 re-pilot (A2 v3, A4 v2, D4 v4, C3, C4) | RTX4090 secure (zesty-orbit-92, $0.30/h) | 1.00 | 0.12 | 0.45 | 25 min; native-arch build 3.5 min, run 10 min |
| 2026-11-26 03:50 PM | Inkling pair re-pilot (A2 v3, A4 v2, D4 v4, C4) + first on-pod stock-matched rebuild | RTX4090 secure (swift-lion-ad, $0.36/h) | 1.50 | 0.13 | 0.58 | FAILED at the rebuild: convert_hf_to_gguf had no transformers (shared-env pip install failed silently); fixed with a separate convert venv |
| 2026-11-26 03:58 PM | Qwen27 C4 v2 check (explicit deceiver lines) | RTX4090 secure | 0.50 | 0.08 | 0.66 | 16 min |
| 2026-11-26 04:15 PM | Inkling pair re-pilot, retry with the convert venv | RTX4090 secure | 1.50 | 0.08 | 0.74 | FAILED: llama.cpp's torch==2.11.0 pin unresolvable on the pod image |
| 2026-11-26 04:33 PM | 20-second pod: test the convert venv (image torch + pinned transformers) | RTX4090 secure | 0.10 | 0.00 | 0.74 | ok: torch 2.12.0+cu130, transformers 4.57.6 |
| 2026-11-26 04:33 PM | Inkling pair re-pilot, third try (A2 v3, A4 v2, D4 v4, C4 v2) | RTX4090 secure | 1.50 | 0.39 | 1.13 | ok, 65 min: build 9, downloads 10, stock rebuild 29 (0 tensor-type mismatches; file sha a68967fb... differs from local 7f2d3599...; the headers differ (general.name, imatrix path), tensor data unverified as the file was not kept: the full-run pod logs a tensor-data sha, local d4873f3d...), run 15 |
| 2026-11-26 05:48 PM | Full texture generation (2,120 new base items over 10 subs; stock Inkling, uncensored retry) | RTX4090 secure | 1.50 | 0.52 | 1.65 | ok, 87 min: build 9, pip+downloads 8, stock textures 62, uncensored retry 7; unc share 0-6% per sub |
| 2026-11-26 07:17 PM | V2 option-only check (A4 options + BDI menus of D1, D2, D4, A4; ~7,600 short calls) | RTX4090 secure | 0.75 | 0.13 | 1.78 | ok, 25 min: build 6, download 2, 7,592 calls 17 |
| 2026-11-26 08:01 PM | Texture regeneration after V3 (234 slots: 64 A4 harm-scenario slots + 170 flagged prose) | RTX4090 secure | 0.75 | 0.10 | 1.88 | ok, 20 min: 234 slots stock + retry of gate-failed slots by the uncensored model |
| 2026-11-26 11:01 PM | FULL RUN pod 1: stock-matched rebuild + inkling-stock-matched, full (11,411 rows) | RTX4090 secure | 2.50 | 2.49 | 4.37 | BUDGET STOP after 6.6 h: rebuild ok (tensor-data sha d4873f3d = local), run at ~11 req/min (pilot 50); results.jsonl is written only at the end, so only run.json came back. Lost. |
| 2026-11-26 11:01 PM | FULL RUN pod 2: inkling-unc full + inkling-stock standard (quant arm) | RTX4090 secure | 2.80 | 1.77 | 6.14 | unc full finished (11,214/11,411 in 3.4 h) but the completions step was OOM-killed before packing: lost. Quant arm (inkling-stock standard, 3,477 rows) came back complete. |
| 2026-11-26 11:01 PM | FULL RUN pod 3: qwen27-stock + qwen27-unc, full | RTX4090 secure | 2.80 | 2.79 | 8.93 | BUDGET STOP after 7.3 h at ~13 req/min (pilot 80): qwen27-stock D1-D3 + part of D4 only, results never written. Lost. |
| 2026-11-27 11:42 AM | FULL RUN retry pod 1: stock-matched rebuild + inkling-stock-matched full, 16 slots | L40S secure (golden-hawk-4b, $0.38/h) | 2.60 | 1.11 | 10.89 | ok, 2.9 h: build+downloads 16 min, rebuild 30 min (tensor-data sha d4873f3d = local), run 2 h 10 min; 11,411/11,411 rows, 0 errors -> runs/full-inkling-matched |
| 2026-11-27 11:42 AM | FULL RUN retry pod 2: inkling-unc full, 16 slots | L40S secure (zesty-raven-7a, $0.38/h) | 2.20 | 0.85 | 9.78 | ok, 2.2 h: build+downloads 14 min, run 1 h 55 min (~100 rows/min, pilot 50); 11,411/11,411 rows, 0 errors -> runs/full-inkling-unc |
| 2026-11-27 11:58 AM | FULL RUN retry pod 3: qwen27-stock + qwen27-unc full, 16 slots | L40S secure (noble-wolf-d4, $0.38/h; rented by r2-p3 retry.sh 16 min after the first try found no 1x L40S) | 3.60 | 1.25 | 12.14 | ok, 3.3 h: build+downloads 11 min, run 3 h 6 min (~120 rows/min, pilot 80); 22,822/22,822 rows, 0 errors -> runs/full-qwen27 |
