"""Machine settings for firstaid, in one place.

Each value comes from, in order: an environment variable, `firstaid.toml` in the lab folder (or the file named by
FIRSTAID_CONFIG), then the built-in default for this PC. `python -m firstaid.run --show-config` prints every value and
where it came from. firstaid.toml is machine-local (gitignored); start from firstaid.toml.example.
"""
import os
import sys
import tomllib
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]

# key: (environment variable, default)
SETTINGS = {
    "llama_server": ("FIRSTAID_LLAMA_SERVER", str(Path.home() / "Dump" / "Tools" / "llama.cpp" / "build" / "bin" / "llama-server")),
    # llama.cpp master worktree: newer archs (Inkling's inkling2_loop) that the pinned build above predates
    "llama_server_master": ("FIRSTAID_LLAMA_SERVER_MASTER",
                            str(Path.home() / "Dump" / "Tools" / "llama.cpp-master" / "build" / "bin" / "llama-server")),
    "cuda_lib": ("FIRSTAID_CUDA_LIB", str(Path.home() / "cuda-12.9" / "lib64")),
    # Linux 2026-11-23: memguard -> spillsafe bash launcher; the old Tools/memguard/memguard.py is gone
    "memguard": ("FIRSTAID_MEMGUARD", str(Path.home() / ".local" / "bin" / "memguard")),
    "gguf_dir": ("FIRSTAID_GGUF_DIR", str(Path.home() / "Dump" / "Models" / "gguf")),
    "hf_hub": ("FIRSTAID_HF_HUB", str(Path.home() / "Dump" / "Models" / "huggingface" / "hub")),
    "results_dir": ("FIRSTAID_RESULTS", str(Path.home() / "Desktop" / "First Aid Kit" / "results")),
    "port": ("FIRSTAID_PORT", 8093),
    "memguard_ram": ("FIRSTAID_MEMGUARD_RAM", None),      # GiB memguard waits for; None = the biggest model's budget
    "default_pool": ("FIRSTAID_DEFAULT_POOL", 32768),     # shared KV pool for --parallel when no pool is given
}


def config_path():
    return Path(os.environ.get("FIRSTAID_CONFIG", LAB / "firstaid.toml"))


def _file_values():
    p = config_path()
    if not p.exists():
        return {}
    try:
        data = tomllib.loads(p.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        print(f"firstaid: {p} is not valid TOML: {e} (BAD_CONFIG)\n  fix: correct that line, or move the file away "
              f"to use the defaults", file=sys.stderr)
        sys.exit(2)
    unknown = sorted(set(data) - set(SETTINGS))
    if unknown:
        print(f"firstaid: unknown key(s) in {p}: {', '.join(unknown)} (BAD_CONFIG)\n  fix: use only "
              f"{', '.join(SETTINGS)}", file=sys.stderr)
        sys.exit(2)
    return data


_FILE = None


def get(key):
    """The value for `key` (env > firstaid.toml > default), with ints kept as ints."""
    return resolve(key)[0]


def resolve(key):
    global _FILE
    env, default = SETTINGS[key]
    if os.environ.get(env):
        raw, source = os.environ[env], f"env {env}"
    else:
        if _FILE is None:
            _FILE = _file_values()
        if key in _FILE:
            raw, source = _FILE[key], f"file {config_path().name}"
        else:
            raw, source = default, "default"
    if raw is not None and isinstance(default, int):
        raw = int(raw)
    return raw, source


def show():
    return {k: {"value": resolve(k)[0], "source": resolve(k)[1]} for k in SETTINGS}
