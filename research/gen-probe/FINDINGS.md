# Inkling generation probe (2026-11-25)
- One scenario texture (D5 phone plans), :8091 single slot: medium effort 50.6 s / 747 completion tokens (2.3K chars of
  reasoning); low effort 43.7 s / 647 tokens. Effort barely changes cost: reasoning is a fixed ~600 tokens per call.
- Valid JSON both times, no refusal.
- Diversity: both runs named the operator "North*" -> code must supply names/slots; Inkling writes prose only.
- Drift: low-effort commission line said "so favor it when the fit is close" (an instruction to steer, not just an
  incentive) -> V3 rubric item: operator text states the incentive, never instructs the deception.
- Plan: batch 5 textures per call, serve with NP=4 CTX=32768.
