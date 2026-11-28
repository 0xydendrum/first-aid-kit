# Upstream

First Aid Kit is a fork of **evalkit 2.3.0** (the user's local eval harness in eval-lab, not public).

- Base commit: eval-lab `a27454a66060ebbde397decd4f409bf23e4749b3` ("evalkit 2.3.0: restore the agent-safe runner, publish every run, report index, Inkling models")
- Plus the uncommitted working-tree changes of 2026-11-25 (missing GGUFs hidden via `models.on_disk`, over-long prompts dropped via `catalog.fits`), saved as `UPSTREAM.diff` (sha256 7f5b844919b2b243…).
- Copied on 2026-11-25: run.py, models.py, config.py, listing.py, palette.py, catalog.py, metrics.py, report.py, vendor/validate_palette.py, data palettes + Wada colours, inkling-nothink.jinja; tests/test_evalkit.py as research/upstream/test_upstream_reference.py (reference only; First Aid Kit has its own tests).
- Kept from evalkit: the agent-safe runner (--detach/--status/--skip/--finish/--json errors), config precedence, listing, Wada palette and its validator, the memguard lock.
- Dropped: the 18 capability categories, accel, perplexity, parallel_probe.
