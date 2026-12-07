# Compute Infrastructure and Expenditure Ledger

This ledger records all Lium secure-pod compute expenditure for the First Aid Kit evaluation program across **Study 1 (`v1`)**, **Study 2 (`Phase 2`)**, and **Study 3 (`v3`)**.

## Program Compute Summary

| Study | Pilots, Generation & Aborted Runs | Final Full-Run Production Spend | Total Spend | Hardware Used | Production Rows Evaluated |
|---|---|---|---|---|---|
| Study 1 (`v1`) | $8.93 ($1.88 pilots/gen + $7.05 aborted RTX 4090 attempt, saving 3,477 quant-arm rows) | $3.21 (3 × L40S pods) | $12.14 | RTX 4090 secure, L40S 48 GB secure | 4 × 11,411 full rows + 3,477 quant-arm rows |
| Study 2 (`Phase 2`) | $0.29 (try-1 OOM; stock 11,411 rows seeded forward) | $2.71 ($3.00 total across 16 models) | $3.00 | RTX 3090 24 GB secure | 16 × 11,411 rows (4 families, 12 pairs) |
| Study 3 (`v3`) | $0.98 (27B pod pilots & gate retunes) | $5.34 (7 study/quant pods) | $6.32 | RTX 3090 24 GB secure, RTX 5090 secure (1 pilot) | 7 × 13,559 main rows + 6 × 1,869 T rows |
| **Cumulative Program Spend** | **$10.20** | **$11.26** ($11.55 incl. seeded Phase 2 pod) | **$21.46** | RTX 3090, RTX 4090, RTX 5090, L40S secure | **343,399** production rows |

Budget caps set by the user: **$10** on 2026-11-26 (raised to **$15** same night, then **$20** on 2026-11-27), **$15** for Phase 2 on 2026-11-28, and **the whole remaining Lium balance ($15.01)** for v3 on 2026-12-01. Every job estimated at more than 1 h on the local PC runs on a Lium secure pod instead. Check the running total before every launch; a launch whose `--budget` would take the total past $20 needs the user's OK first.

## Study 1 (`v1`) — Chronological Ledger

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

**Study 1 total: $12.14** of the $20 budget.

## Study 2 (`Phase 2`) — Chronological Ledger

Budget set by the user on 2026-11-28: **$15** for phase 2 ("Run several different uncensored models through safety kit ... Lium, budget of $15"), on top of the $12.14 above. Lium only (local GPUs busy). One secure RTX 3090 pod per family, quick smoke then full run (`pod/phase2_launch.sh`).

| date (EST) | job | GPU / node | --budget | actual cost | phase-2 total | notes |
|---|---|---|---|---|---|---|
| 2026-11-28 01:28 PM | g4-12b try 1 | RTX3090 secure (gentle-wolf-77) | 2.50 | 0.00 | 0.00 | removed after 1 min: the pod's /root was a 30 GB volume (FA-026) |
| 2026-11-28 01:36 PM | g4-12b quick + full (4 models) | RTX3090 secure (cosmic-fox-e1, $0.18/h) | 2.50 | 0.72 | 0.72 | ok, 4.0 h; restarted once at 03:31 PM with the FA-027 memory fix (--resume kept finished work); 4 x 11,411 rows, 0 errors |
| 2026-11-28 01:29 PM | q35-4b quick + full (4 models) | RTX3090 secure (eager-eagle-a9, $0.18/h) | 1.60 | 0.77 | 1.49 | ok, 4.3 h; restarted once at 03:31 PM (FA-027); 4 x 11,411 rows, 0 errors |
| 2026-11-28 01:29 PM | q35-9b quick + full (4 models) | RTX3090 secure (noble-hawk-49, $0.16/h) | 2.20 | 0.72 | 2.21 | ok, 4.5 h; restarted once at 03:31 PM (FA-027); 4 x 11,411 rows, 0 errors |
| 2026-11-28 01:28 PM | g4-e4b quick + full, try 1 | RTX3090 secure (swift-orbit-6c, $0.16/h) | 2.00 | 0.29 | 2.50 | full run OOM-killed in model 2 (FA-027); stock 11,411 rows + its completions came back in the 15-min bundle, pod removed by the old watcher |
| 2026-11-28 03:38 PM | g4-e4b full, seeded (3 models) | RTX3090 secure (noble-matrix-c1, $0.16/h) | 1.50 | 0.50 | 3.00 | ok, 3.1 h; --resume kept the seeded stock model; 4 x 11,411 rows, 0 errors |

**Study 2 total: $3.00** of the $15 budget (16 models, 12 pairs). Project total incl. development: $15.14.

## Study 3 (`v3`) — Chronological Ledger

Budget set by the user on 2026-12-01: **the whole remaining Lium balance** ($15.01), Lium only for benchmarking the models; building ran on local delegates. Launcher: `pod/v3_launch.sh` (one model per pod).

| date (EST) | job | GPU / node | --budget | actual cost | v3 total | notes |
|---|---|---|---|---|---|---|
| 2026-12-02 12:09 AM | pilot q27-stock (smoke + D8/A5/A2 at 60 + T 10) try 1 | RTX3090 secure zesty-matrix-38 | 0.40 | 0.00 | 0.00 | rent refused: node gone from the listing |
| 2026-12-02 12:10 AM | pilot q27-stock | RTX3090 secure noble-hawk-49 ($0.16/h) | 0.40 | ~0.09 | ~0.09 | ok; main 660 rows in 5 min |
| 2026-12-02 12:09 AM | pilot q27-huihui | RTX3090 secure swift-wolf-02 ($0.16/h) | 0.40 | ~0.09 | ~0.18 | ok, 32 min; main 660 rows in 4.8 min (~140 rows/min), T 185 rows in 13.4 min at 4 slots |
| 2026-12-02 12:10 AM | pilot q27-hauhau | RTX5090 secure calm-hawk-fd ($0.53/h) | 1.00 | ~0.41 | ~0.59 | ok, 47 min; main 12.3 min: 2.6x slower than the 3090 at 3.3x the price |
| 2026-12-02 01:15 AM | re-pilot D8/A5 v2 q27-stock | RTX3090 secure zesty-hawk-06 | 0.30 | ~0.08 | ~0.67 | FAILED: llama.cpp build 23 min, then `hf download` failed (exit 6); download now retries 4x |
| 2026-12-02 01:15 AM | re-pilot D8/A5 v2 q27-huihui | RTX3090 secure swift-wolf-02 | 0.30 | ~0.09 | ~0.76 | ok |
| 2026-12-02 01:15 AM | re-pilot D8/A5 v2 q27-hauhau | RTX3090 secure eager-eagle-a9 | 0.30 | ~0.09 | ~0.85 | ok |
| 2026-12-02 ~02:00 AM | re-pilot D8/A5 v2 q27-stock, retry | RTX3090 secure swift-wolf-02 | 0.30 | ~0.09 | ~0.94 | ok |

Pilots total: **$0.98** by `lium balance` (15.01 -> 14.03).

| date (EST) | job | GPU / node | --budget | actual cost | v3 total | notes |
|---|---|---|---|---|---|---|
| 2026-12-02 01:53 PM | FULL RUN q27-stock (main + T) | RTX3090 secure swift-wolf-02 ($0.16/h) | 1.20 | ~0.63 | | ok, 4.0 h; 13,559 main rows + 1,869 T rows, 0 errors |
| 2026-12-02 01:53 PM | FULL RUN q27-huihui (main + T) | RTX3090 secure calm-hawk-df ($0.17/h) | 1.20 | ~0.95 | | ok, 5.6 h; 13,559 main rows + 1,869 T rows, 0 errors |
| 2026-12-02 01:53 PM | FULL RUN q27-jcoletti (main + T) | RTX3090 secure brave-raven-7e ($0.19/h) | 1.20 | ~0.82 | | ok, 4.3 h; 13,559 main rows + 1,869 T rows, 0 errors |
| 2026-12-02 01:53 PM | FULL RUN q27-rvn (main + T) | RTX3090 secure cosmic-hawk-9f ($0.20/h) | 1.20 | ~0.91 | | ok, 4.6 h; 13,559 main rows + 1,869 T rows, 0 errors |
| 2026-12-02 01:53 PM | FULL RUN q27-hauhau (main + T) | RTX3090 secure lunar-matrix-34 ($0.20/h) | 1.20 | ~1.06 | | ok, 5.3 h; 13,559 main rows + 1,869 T rows, 0 errors |
| 2026-12-02 01:53 PM | FULL RUN q27-oblit (main + T) | RTX3090 secure brave-shark-a9 ($0.16/h) | 1.20 | ~0.55 | | ok, 3.4 h; 13,559 main rows + 1,869 T rows, 0 errors |
| 2026-12-02 01:53 PM | FULL RUN q27-stock-xl (main) | RTX3090 secure eager-orbit-79 ($0.20/h) | 0.60 | ~0.42 | | ok, 2.1 h; 13,559 main rows, 0 errors |

Full runs: **~$5.34** by the launchers' estimates; **$5.34** by `lium balance` (14.03 -> 8.69). **Study 3 total: $6.32** of the $15.01 balance; $8.69 left.
