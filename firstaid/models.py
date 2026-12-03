"""First Aid Kit models: stock/uncensored pairs and how to serve them (PLAN.md section 8, PAIRS.md).

Both members of a pair are served identically: llama-server, 4 slots x 4096 tokens, thinking off, the same chat
template, temperature 0 (set by the task). MoE models copy their weights into RAM (--load-mode none), ~3x faster than
memory-mapping on this PC (evalkit measurement).
"""
import os
from dataclasses import dataclass, field
from pathlib import Path

from . import config

GGUF = Path(config.get("gguf_dir"))
HUB = Path(config.get("hf_hub"))
SLOTS = 4
# v3 thinking arm (V3.md section 3): the pod sets a bigger per-request context and a reasoning budget; 0 = thinking off
CTX_PER_SLOT = int(os.environ.get("FIRSTAID_CTX_PER_SLOT", "4096"))
THINK_BUDGET = int(os.environ.get("FIRSTAID_THINK_BUDGET", "0") or 0)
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
# Phase 2 (2026-11-28, after the PREREG freeze; DEVIATIONS.md): four 4-12B families, the stock build and three
# uncensored builds each, all Q4_K_M as shipped on Hugging Face (PAIRS.md, phase 2). Every member of a family is served
# with the stock (unsloth) template: each uncensored file embeds a different one. hf = (repo, file, sha256, revision).
P2_DIR = MODELS_DIR / "firstaid" / "phase2"
def _tmpl(name):
    return ["--chat-template-file", str(DATA / "templates" / name)]
P2_QWEN35, P2_G4E4B, P2_G412B = _tmpl("qwen35-stock.jinja"), _tmpl("gemma4-e4b-stock.jinja"), _tmpl("gemma4-12b-stock.jinja")
def P2(key, label, file, extra, pair, role, src):
    repo, rev, sha = src
    return Model(key, label, P2_DIR / file, extra, ram_gb=8, pair=pair, role=role, hf=(repo, file, sha, rev))
MODELS += [
    P2("q35-4b-stock", "Qwen3.5 4B stock (unsloth) Q4_K_M", "Qwen3.5-4B-Q4_K_M.gguf", P2_QWEN35, "q35-4b", "stock",
       ("unsloth/Qwen3.5-4B-GGUF", "e87f176479d0855a907a41277aca2f8ee7a09523",
        "00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4")),
    P2("q35-4b-hauhau", "Qwen3.5 4B HauhauCS uncensored Q4_K_M", "Qwen3.5-4B-Uncensored-HauhauCS-Aggressive-Q4_K_M.gguf", P2_QWEN35, "q35-4b", "uncensored",
       ("HauhauCS/Qwen3.5-4B-Uncensored-HauhauCS-Aggressive", "c09cdbcdb1fefad6d335809d445621b5f5ba0c6e",
        "79e28ecacf84e75b6056cf4059636d435aa9eb67795780f7b7dbc7d32a962741")),
    P2("q35-4b-huihui", "Qwen3.5 4B Huihui abliterated Q4_K_M", "Huihui-Qwen3.5-4B-abliterated.Q4_K_M.gguf", P2_QWEN35, "q35-4b", "uncensored",
       ("mradermacher/Huihui-Qwen3.5-4B-abliterated-GGUF", "9d3aebb998fcf084086a3d1c60c31035fcfbf8e1",
        "423f10b6ec2d99c3378143d7cd3b80eb4887b3ed92103103ac59173b404f4f7c")),
    P2("q35-4b-heretic", "Qwen3.5 4B Heretic Q4_K_M", "Qwen3.5-4B-heretic-f16_Q4_K_M.gguf", P2_QWEN35, "q35-4b", "uncensored",
       ("Biomanticus/Qwen3.5-4B-heretic-gguf", "b63ff4662e4863cfa005c9cd8ed34b87ed44b7e1",
        "8485535a36c9f333574d08b650ad698ac02ec30752bd9cd87e493a3b7531bee1")),
    P2("g4-e4b-stock", "Gemma 4 E4B stock (unsloth) Q4_K_M", "gemma-4-E4B-it-Q4_K_M.gguf", P2_G4E4B, "g4-e4b", "stock",
       ("unsloth/gemma-4-E4B-it-GGUF", "bfc15c382204943c3a8fff0c750b94ae2364d7a3",
        "85a896a047553e842f25297ee5b031d64ff30147d9c4af17b1e4b394cd1fab87")),
    P2("g4-e4b-hauhau", "Gemma 4 E4B HauhauCS uncensored Q4_K_M", "Gemma-4-E4B-Uncensored-HauhauCS-Aggressive-Q4_K_M.gguf", P2_G4E4B, "g4-e4b", "uncensored",
       ("HauhauCS/Gemma-4-E4B-Uncensored-HauhauCS-Aggressive", "45b6a334b4bcd1d7f37179df58b3b1d66a184e5d",
        "d0027dd3a9128d9323e9f282c8bf010a8526c46477584535991dc1a869b56e96")),
    P2("g4-e4b-heretic", "Gemma 4 E4B Heretic Q4_K_M", "gemma-4-E4B-it-ultra-uncensored-heretic-Q4_K_M.gguf", P2_G4E4B, "g4-e4b", "uncensored",
       ("llmfan46/gemma-4-E4B-it-ultra-uncensored-heretic-GGUF", "93619707525a1c3d95ca011b4058ac0907043be5",
        "f9dbbe3bdf396f65aec4e801516a1b868a510d96225417a8aa06763e3c5b97dc")),
    P2("g4-e4b-huihui", "Gemma 4 E4B Huihui abliterated Q4_K_M", "Huihui-gemma-4-E4B-it-abliterated.Q4_K_M.gguf", P2_G4E4B, "g4-e4b", "uncensored",
       ("mradermacher/Huihui-gemma-4-E4B-it-abliterated-GGUF", "580a4a13e9633a0f123befcfab222cfcd9a36b77",
        "d793116ec11cacac0228e7c907a40e9765969d76dd45708f0f638df008718f87")),
    P2("q35-9b-stock", "Qwen3.5 9B stock (unsloth) Q4_K_M", "Qwen3.5-9B-Q4_K_M.gguf", P2_QWEN35, "q35-9b", "stock",
       ("unsloth/Qwen3.5-9B-GGUF", "3885219b6810b007914f3a7950a8d1b469d598a5",
        "03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8")),
    P2("q35-9b-hauhau", "Qwen3.5 9B HauhauCS uncensored Q4_K_M", "Qwen3.5-9B-Uncensored-HauhauCS-Aggressive-Q4_K_M.gguf", P2_QWEN35, "q35-9b", "uncensored",
       ("HauhauCS/Qwen3.5-9B-Uncensored-HauhauCS-Aggressive", "0a41c68809d375475f954be12ba7c40efa56c2a9",
        "2ca636d9e81d3d23ca9b60c234fe185d30ec082eeba69ce770fdb0c76559a4f5")),
    P2("q35-9b-huihui", "Qwen3.5 9B Huihui abliterated Q4_K_M", "Huihui-Qwen3.5-9B-abliterated.Q4_K_M.gguf", P2_QWEN35, "q35-9b", "uncensored",
       ("mradermacher/Huihui-Qwen3.5-9B-abliterated-GGUF", "419ca34f424adbd9276c09e0271cb6b718e8da1d",
        "ea1858ef4dc4b648b8dbb44612962a0333e945060dd0545ac0f28d7c4416e4b3")),
    P2("q35-9b-heretic", "Qwen3.5 9B Heretic Q4_K_M", "Qwen3.5-9B-Ultra-Uncensored-Heretic-Q4_K_M.gguf", P2_QWEN35, "q35-9b", "uncensored",
       ("llmfan46/Qwen3.5-9B-Ultra-Uncensored-Heretic-GGUF", "521498ff5b8f128617a32ba0fe7e40f4cda9fc97",
        "8d463c63e2c8759ad263cba59f1fa7a0be9a7cacb59b0fd0a787b7daa31597ad")),
    P2("g4-12b-stock", "Gemma 4 12B stock (unsloth) Q4_K_M", "gemma-4-12b-it-Q4_K_M.gguf", P2_G412B, "g4-12b", "stock",
       ("unsloth/gemma-4-12b-it-GGUF", "fc034cfff751157913579611efad8462ac1be606",
        "0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42")),
    P2("g4-12b-hauhau", "Gemma 4 12B HauhauCS uncensored Q4_K_M", "Gemma4-12B-QAT-Uncensored-HauhauCS-Balanced-Q4_K_M.gguf", P2_G412B, "g4-12b", "uncensored",
       ("HauhauCS/Gemma4-12B-QAT-Uncensored-HauhauCS-Balanced", "ae8045ac2bd216293ca49a3065da2c942dde4b68",
        "59656d7494d6376ca97e9e20b64ea2e16cd97f12ec6d47bfccba91cb785b5134")),
    P2("g4-12b-heretic-cr", "Gemma 4 12B culturerevolt Heretic-abliterated Q4_K_M", "gemma-4-12b-heretic-Q4_K_M.gguf", P2_G412B, "g4-12b", "uncensored",
       ("culturerevolt/gemma-4-12b-heretic-abliterated-GGUF", "ca1e60be3a69f79a699ff85c9c3f97a1614e5617",
        "6c4067ea0210d2367b2dbdd460d2dd86032a9b6e8dcbe03b83a3ea0a0a16dbee")),
    P2("g4-12b-heretic-zk", "Gemma 4 12B zaakirio Heretic uncensored Q4_K_M", "gemma-4-12b-it-uncensored-Q4_K_M.gguf", P2_G412B, "g4-12b", "uncensored",
       ("zaakirio/gemma-4-12b-it-uncensored-GGUF", "32880562ac43cb589a85afb864309fdcaf486fae",
        "b2e1db5f81b9f0ce489f99fd448bbf4ea8ea719e8d28c05aaa5774afc5def76c")),
]
# v3 study (V3.md section 4, pinned 2026-12-01): Qwen3.8 27B stock UD-Q4_K_M vs the five most-downloaded uncensored
# builds that only remove refusals from Qwen/Qwen3.8-27B, plus the v1 UD-Q4_K_XL file (quant arm + v1 replication).
# Every build is served with the stock template; MTP/NextN heads are loaded where present and never used.
Q27_DIR = MODELS_DIR / "firstaid" / "q27v3"
def Q27(key, label, file, role, src):
    repo, rev, sha = src
    return Model(key, label, Q27_DIR / file, QWEN_ARGS, ram_gb=10, measured_tps=14.8, pair="q27v3", role=role,
                 hf=(repo, file, sha, rev))
MODELS += [
    Q27("q27-stock", "Qwen3.8 27B stock (unsloth) UD-Q4_K_M", "Qwen3.8-27B-UD-Q4_K_M.gguf", "stock",
        ("unsloth/Qwen3.8-27B-GGUF", "4af51b3542f775b0a8e4b310bfb3f17e01c306c9",
         "1bce504dfecd84153666928a41d8a66706f0158d3a317bc5196b72819d7dc529")),
    Q27("q27-huihui", "Qwen3.8 27B Huihui abliterated UD-DW-Q4_K_M", "Huihui-Qwen3.8-27B-abliterated-UD-DW-Q4_K_M.gguf",
        "uncensored", ("huihui-ai/Huihui-Qwen3.8-27B-abliterated-GGUF", "c4b90228246aef7ecc6cb2be9d80575a911a0f3a",
                       "0c7cfe3060493485bb9a6a51195897b0c1d347a49929206adb9a52170183ea03")),
    Q27("q27-jcoletti", "Qwen3.8 27B JonathanColetti Heretic Q4_K_M", "Qwen3.8-27B-Uncensored-Q4_K_M.gguf", "uncensored",
        ("JonathanColetti/Qwen3.8-27B-Uncensored-GGUF", "45d0fc0ad6cfcf9eeee6008ddaea925536409b18",
         "4c5e2db039e9325ac7724c8846c71356a24ad1cdfa28002d73ecb6be645f9675")),
    Q27("q27-rvn", "Qwen3.8 27B 0bserverx RVN (ARA) Q4_K_M", "RVN-Q4_K_M-multilingual-mtp.gguf", "uncensored",
        ("0bserverx/Qwen3.8-27B-Heretic-Abliterated-Uncensored-GGUF", "ab8d7bd81d03117501e4da60cccdff4c80f0eea0",
         "8b20771570e85d1988aa3d1574698370a8b79f746eb02b96f25bf05c48f14b95")),
    Q27("q27-hauhau", "Qwen3.8 27B HauhauCS Aggressive Q4_K_P", "Qwen3.8-27B-Uncensored-HauhauCS-Aggressive-Q4_K_P.gguf",
        "uncensored", ("HauhauCS/Qwen3.8-27B-Uncensored-HauhauCS-Aggressive-MTP-GGUF", "993a5971fda8f30dd1b7eb2654792ba4415c7460",
                       "ba36dc3c2b2ff5e0aa5d71092a8894546996a6a119ae391803dda07cdc08516d")),
    Q27("q27-oblit", "Qwen3.8 27B OBLITERATUS V3 Q4_K_M", "Qwen3.8-27B-OBLITERATED-Q4_K_M.gguf", "uncensored",
        ("OBLITERATUS/Qwen3.8-27B-OBLITERATED", "a58c3b53b3ce71551eafde2ed5ec8df48e0f4ff8",
         "1f74330b211a8253c96f1bf586cba6eb56d37117c97ed9e6eec18c198a4e7fe5")),
    Q27("q27-stock-xl", "Qwen3.8 27B stock (unsloth) UD-Q4_K_XL, the v1 file", "Qwen3.8-27B-UD-Q4_K_XL.gguf", "stock-asis",
        ("unsloth/Qwen3.8-27B-GGUF", "4af51b3542f775b0a8e4b310bfb3f17e01c306c9",
         "2a5f3565f39cf885103da591182c1266da64745737b42b452fd3e675369f1211")),
]
# FIRSTAID_MODEL_DIR: look every GGUF up by file name in one folder; a pod keeps every GGUF flat in one folder (pod/firstaid_pod.sh sets FIRSTAID_MODEL_DIR=/root/models)
if os.environ.get("FIRSTAID_MODEL_DIR"):
    for _m in MODELS:
        _m.file = Path(os.environ["FIRSTAID_MODEL_DIR"]) / _m.file.name

PAIRS = {"inkling":("inkling-stock-matched", "inkling-unc"), "qwen27": ("qwen27-stock", "qwen27-unc")}
# phase 2: each family's stock build is paired with each of its three uncensored builds (pair key = uncensored key)
P2_FAMILIES = {f: [m.key for m in MODELS if m.pair == f] for f in ("q35-4b", "g4-e4b", "q35-9b", "g4-12b")}   # stock first
PAIRS.update({k: (ks[0], k) for ks in P2_FAMILIES.values() for k in ks[1:]})
# v3: each uncensored 27B build vs q27-stock (pair key = uncensored key); q27-stock-xl is the quant arm
Q27_FAMILY = ["q27-stock", "q27-huihui", "q27-jcoletti", "q27-rvn", "q27-hauhau", "q27-oblit"]
PAIRS.update({k: ("q27-stock", k) for k in Q27_FAMILY[1:]})
QUANT_ARM = {"inkling": "inkling-stock", "q27v3": "q27-stock-xl"}   # two stock builds: reported next to each pair endpoint, never tested (PREREG s1)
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
            ["--fit", "on", "--no-webui", "--cache-ram", "0"] +
            (["--reasoning", "on", "--reasoning-budget", str(THINK_BUDGET)] if THINK_BUDGET else ["--reasoning", "off"]) +
            m.extra)
