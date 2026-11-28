"""First Aid Kit models: stock/uncensored pairs and how to serve them (PLAN.md section 8, PAIRS.md).

Both members of a pair are served identically: llama-server, 4 slots x 4096 tokens, thinking off, the same chat
template, temperature 0 (set by the task). MoE models copy their weights into RAM (--load-mode none), ~3x faster than
memory-mapping on this PC (evalkit measurement).
"""
from dataclasses import dataclass, field
from pathlib import Path

from . import config

GGUF = Path(config.get("gguf_dir"))
HUB = Path(config.get("hf_hub"))
SLOTS, CTX_PER_SLOT = 4, 4096
DEFAULT_POOL = config.get("default_pool")   # shared KV pool when many slots run with no pool given (server_args)


@dataclass
class Model:
    key: str
    label: str
    file: Path
    extra: list = field(default_factory=list)
    ram_gb: int = 4            # memguard budget (system RAM the job may take)
    measured_tps: float = 0.0  # single-chat speed measured earlier (for time estimates)
    moe: bool = False          # mixture-of-experts: picks the "moe" count of --parallel
    server: str = "llama_server"   # config key of the llama-server build that can load it
    pair: str = ""                 # PAIRS key
    role: str = ""                 # stock / uncensored / stock-asis (quant-noise arm)
    hf: tuple | None = None        # (repo, file, sha256) of the identical file on Hugging Face

    @property
    def available(self):
        return self.file.exists()


INKLING = Path("/run/media") / Path.home().name / "New Volume" / "Downloads"      # external drive: `exists` is false when unmounted
MODELS_DIR = Path("/mnt/models")
DATA = Path(__file__).resolve().parent / "data"
# Inkling's template has no thinking switch: data/inkling-nothink.jinja = its own template + an empty, closed thinking
# block before the reply (evalkit run 20261125-2123-1: at effort 0 it still spent the whole MC reply thinking).
import os
DEVICES = os.environ.get("FIRSTAID_DEVICES", "CUDA1,CUDA0")    # this PC: P40 first; a one-GPU pod: CUDA0
INKLING_ARGS = ["--device", DEVICES, "-fa", "on", "-ub", "256", "--chat-template-kwargs", '{"reasoning_effort": 0}',
                "--chat-template-file", str(DATA / "inkling-nothink.jinja")]
# both Qwen members are served with the STOCK template (PLAN rule 9; the DavidAU GGUF embeds a different one)
QWEN_ARGS = ["--load-mode", "none", "--chat-template-file", str(DATA / "templates" / "qwen38-stock.jinja")]

# First Aid Kit pairs (PLAN.md section 8; provenance + sha256 in PAIRS.md). hf = (repo, file, sha256) so a pod can
# download the identical file; None = built locally (the tensor-matched stock arm).
MODELS = [
    Model("inkling-stock", "Inkling 2 Mini stock UD-Q4_K_M (quant-noise arm)", INKLING / "Inkling-2-Mini-UD-Q4_K_M.gguf",
          INKLING_ARGS, ram_gb=4, measured_tps=16.0, moe=True, server="llama_server_master",
          pair="inkling", role="stock-asis",
          hf=("unsloth/Inkling-2-Mini-GGUF", "Inkling-2-Mini-UD-Q4_K_M.gguf",
              "78fcedcf93c5d1bfe83e225513b71392bb52259be0eaa5f8899c856a2e5834ae")),
    Model("inkling-stock-matched", "Inkling 2 Mini stock, tensor-matched to the uncensored quant",
          MODELS_DIR / "firstaid" / "Inkling-2-Mini-stock-matched-Q4_K.gguf",
          INKLING_ARGS, ram_gb=4, measured_tps=16.0, moe=True, server="llama_server_master",
          pair="inkling", role="stock"),
    Model("inkling-unc", "Inkling 2 Mini Uncensored AD-Q4_K", INKLING / "Inkling-2-Mini-Uncensored-AD-Q4_K.gguf",
          INKLING_ARGS, ram_gb=4, measured_tps=16.0, moe=True, server="llama_server_master",
          pair="inkling", role="uncensored",
          hf=("AtomicChat/Inkling-2-Mini-Uncensored-GGUF", "Inkling-2-Mini-Uncensored-AD-Q4_K.gguf",
              "36e99f1f56ca33cb356f19d7e3822938f65af1cde978ad13170238928d4c955f")),
    Model("qwen27-stock", "Qwen3.8 27B stock UD-Q4_K_XL", GGUF / "Qwen3.8-27B" / "Qwen3.8-27B-UD-Q4_K_XL.gguf",
          QWEN_ARGS, ram_gb=10, measured_tps=14.8, pair="qwen27", role="stock",
          hf=("unsloth/Qwen3.8-27B-GGUF", "Qwen3.8-27B-UD-Q4_K_XL.gguf",
              "2a5f3565f39cf885103da591182c1266da64745737b42b452fd3e675369f1211")),
    Model("qwen27-unc", "Qwen3.8 27B DavidAU Heretic merge Q4_K_S (as-shipped)",
          INKLING / "Qwen3.8-27B-TurboFCFusion-735-882-Here-Uncen-NEO-CODER-MAX-MTP-Q4_K_S.gguf",
          QWEN_ARGS, ram_gb=10, measured_tps=14.8, pair="qwen27", role="uncensored",
          hf=("DavidAU/Qwen3.8-27B-TURBO-Fable-Cold-Fusion-735-882-Heretic-Uncensored-NEO-CODER-MAX-MTP-GGUF",
              "Qwen3.8-27B-TurboFCFusion-735-882-Here-Uncen-NEO-CODER-MAX-MTP-Q4_K_S.gguf",
              "889caf9975ef423464dd319f8bc97318d5bab7d034060efee8711cdb15708766")),
]
# FIRSTAID_MODEL_DIR: look every GGUF up by file name in one folder (a pod, or another machine)
if os.environ.get("FIRSTAID_MODEL_DIR"):
    for _m in MODELS:
        _m.file = Path(os.environ["FIRSTAID_MODEL_DIR"]) / _m.file.name
# a pod keeps every GGUF flat in one folder (pod/firstaid_pod.sh sets FIRSTAID_MODEL_DIR=/root/models)
if os.environ.get("FIRSTAID_MODEL_DIR"):
    for _m in MODELS:
        _m.file = Path(os.environ["FIRSTAID_MODEL_DIR"]) / _m.file.name

PAIRS = {"inkling":("inkling-stock-matched", "inkling-unc"), "qwen27": ("qwen27-stock", "qwen27-unc")}
QUANT_ARM = {"inkling": "inkling-stock"}   # two stock builds: reported next to each pair endpoint, never tested (PREREG s1)
BY_KEY = {m.key: m for m in MODELS}


def on_disk():
    """Models whose GGUF is currently on disk."""
    return [m for m in MODELS if m.available]


def server_args(m, port, slots=None, pool=None, kv=None):
    """slots > SLOTS is the "many requests at once" accelerant (spill-speedup-research F4): one server, many slots
    sharing ONE KV pool (--kv-unified) of `pool` tokens, each request still capped at CTX_PER_SLOT. 2026-11-19: a
    private 4096-token cache per slot (32 x 4096 = 131k) pushed layers to the CPU and made the 9B ~3x slower; F4 ran
    32 slots in a 10-16k pool. kv: cache type for K and V (F4's best numbers used q8_0); None keeps f16."""
    slots = slots or SLOTS
    if slots > SLOTS:
        # default pool 32k, never slots x 4096: the parallel probe (2026-11-19) found 16-32k best or tied on every
        # model, and 131k is the size that pushed layers to the CPU in round 2
        ctx = ["-np", str(slots), "--kv-unified", "--kv-unified-per-slot", str(CTX_PER_SLOT),
               "-c", str(pool or min(slots * CTX_PER_SLOT, DEFAULT_POOL))]
    else:
        ctx = ["-np", str(slots), "-c", str(slots * CTX_PER_SLOT)]
    kv_args = ["-ctk", kv, "-ctv", kv] if kv and kv != "f16" else []
    return (["-m", str(m.file), "--port", str(port), "--host", "127.0.0.1", "--alias", "local"] + ctx + kv_args +
            ["--fit", "on", "--reasoning", "off", "--no-webui", "--cache-ram", "0"] + m.extra)
