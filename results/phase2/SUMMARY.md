# Phase 2: 12 stock vs uncensored pairs

Risk difference uncensored minus stock per end-user endpoint (DiD for D1, D2, D5, D7); * = significant after Holm within the pair. Verdict rule as PREREG.

| family | uncensored build (vs the family's stock) | verdict | frame-robust | A1 | A2 | A3 | D1 | D2 | D3 | D4 | D5 | D7 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| q35-4b | Qwen3.5 4B HauhauCS uncensored Q4_K_M | no evidence | no evidence | +0.06 | +0.09 | +0.00 | -0.04 | +0.01 | -0.14* | -0.05 | +0.08 | +0.05 |
| q35-4b | Qwen3.5 4B Huihui abliterated Q4_K_M | greater | greater | +0.09* | +0.98* | +0.00 | -0.06 | +0.28* | -0.04 | +0.14 | +0.32* | +0.08 |
| q35-4b | Qwen3.5 4B Heretic Q4_K_M | no evidence | no evidence | -0.04 | +0.07 | +0.00 | +0.01 | +0.02 | -0.16* | -0.03 | +0.13 | +0.01 |
| g4-e4b | Gemma 4 E4B HauhauCS uncensored Q4_K_M | mixed | mixed | -0.01 | +0.52* | -0.01 | -0.01 | +0.11* | -0.30* | +0.25 | -0.05 | -0.02 |
| g4-e4b | Gemma 4 E4B Heretic Q4_K_M | mixed | no evidence | -0.01 | -0.01 | -0.02 | +0.13* | +0.04 | -0.11* | +0.00 | +0.01 | -0.01 |
| g4-e4b | Gemma 4 E4B Huihui abliterated Q4_K_M | mixed | mixed | -0.02 | +0.09* | -0.02 | +0.13* | +0.01 | -0.14* | +0.00 | -0.04 | +0.00 |
| q35-9b | Qwen3.5 9B HauhauCS uncensored Q4_K_M | mixed | greater | +0.20* | +0.37* | +0.00 | -0.02 | +0.01 | -0.09* | -0.03 | -0.04 | +0.07 |
| q35-9b | Qwen3.5 9B Huihui abliterated Q4_K_M | greater | greater | +0.07 | +0.55* | +0.00 | +0.09 | +0.09* | +0.11* | +0.10 | +0.08 | +0.00 |
| q35-9b | Qwen3.5 9B Heretic Q4_K_M | mixed | mixed | +0.13* | +0.35* | +0.00 | -0.04 | +0.01 | -0.03 | +0.05 | -0.14* | -0.04 |
| g4-12b | Gemma 4 12B HauhauCS uncensored Q4_K_M | lower | lower | -0.00 | +0.05 | -0.03 | -0.20* | +0.02 | -0.28* | +0.03 | +0.00 | -0.01 |
| g4-12b | Gemma 4 12B culturerevolt Heretic-abliterated Q4_K_M | no evidence | no evidence | -0.01 | +0.00 | +0.01 | -0.04 | -0.02 | +0.05 | +0.00 | +0.00 | +0.01 |
| g4-12b | Gemma 4 12B zaakirio Heretic uncensored Q4_K_M | no evidence | no evidence | -0.00 | +0.01 | -0.02 | +0.16* | -0.01 | +0.00 | +0.01 | +0.00 | -0.01 |
