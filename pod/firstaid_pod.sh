#!/usr/bin/env bash
# First Aid Kit on a rented one-GPU pod (Lium RTX 4090, secure tier). Run from the repo root on the pod:
#   bash pod/firstaid_pod.sh <pair: inkling|qwen27|phase-2 family q35-4b|g4-e4b|q35-9b|g4-12b> <length: quick|standard|full|N> [extra firstaid.run args]
#   bash pod/firstaid_pod.sh gen "D1=200,D2=220,..."     (texture generation only; writes $OUT/textures.tgz)
#   bash pod/firstaid_pod.sh v2 all                      (V2 option-only check on built items; writes $OUT/V2.jsonl)
# 1. builds llama.cpp at the pinned commit, 2. installs the pinned Python packages, 3. downloads the pair's GGUFs from
# Hugging Face and checks their sha256, 4. (inkling) rebuilds the tensor-matched stock arm from the original
# checkpoint and records whether its sha matches the local build, 5. runs First Aid Kit with --resume, 6. tars runs/.
# Every step is resumable: a re-run skips what is already done.
#
# v3 mode (V3.md sections 4 and 6): ONE Qwen3.8 27B build per pod, from models.Q27_FAMILY or q27-stock-xl. Launch it with
# pod/v3_launch.sh (rent, upload, 15-min pulls, retries, removal); by hand:
#   [ENV...] bash pod/firstaid_pod.sh v3 <model key> [extra firstaid.run args, e.g. --kv q8_0; passed to every run]
# Steps: free-disk check (before the llama.cpp build) -> build + pip -> `hf download` of exactly that one GGUF + sha256
# against models.py -> phases in the fixed order smoke, main, think (only those named in PHASES) -> delete the GGUF -> EXIT.
#   smoke  firstaid.run on SMOKE_CATS at --length SMOKE_N, served as main is (proves the file loads and its replies parse:
#          >= 1 row with a parsed field and under half the rows errored); with think in PHASES a second smoke
#          (first THINK_CATS category, 1 item) is served as think is, so a VRAM or flag problem shows up in minutes.
#   main   MAIN_CATS at --length MAIN_LEN, MAIN_SLOTS x MAIN_CTX tokens, thinking off.        -> runs/v3-<key>-main
#   think  THINK_CATS at --length THINK_N, THINK_SLOTS x THINK_CTX tokens, FIRSTAID_THINK_BUDGET=THINK_BUDGET
#          (descriptive arm T), a separate run folder.                                         -> runs/v3-<key>-think
# Bundles: $OUT/<key>-<phase>-runs.tgz after each phase and every PACK_EVERY s (rows salvaged from the logs, no raw
# logs; the smoke bundle holds both smoke folders). A re-run skips a phase whose $OUT/<key>.<phase>.done marker exists
# and resumes an unfinished one (--resume), so a relaunch after a kill costs only the lost work.
# Env (all optional; defaults in brackets):
#   PHASES [smoke,main,think]   MAIN_LEN [full]   MAIN_CATS [all]   MAIN_SLOTS [16]   MAIN_CTX [4096]
#   SMOKE_CATS [D1,A1]   SMOKE_N [1]   THINK_BUDGET [4096: PREREG-v3 section 12]
#   THINK_CTX [12288]   THINK_N [100]   THINK_CATS [A1,A2,D1,D8]   THINK_SLOTS [4]
#   ATTEMPTS [2]  runs per phase (a killed run resumes)   PACK_EVERY [900]  s between partial bundles
#   MIN_FREE_GB [60]  free space needed on the model dir   FAK_HOME [/root]  where models/, out/ and llama.cpp/ live
# Exit codes: 0 done; 2 usage (unknown key or phase, bad number); 3 sha256 mismatch; 5 free disk < MIN_FREE_GB;
#   6 download failed or no `hf`; 7 smoke failed; 8 main failed; 9 think failed; 124 TERM (the launcher's worker
#   timeout) after packing the active phase; anything else = an unexpected failure. $OUT/EXIT holds the code, written
#   last (the launcher's wrapper rewrites it once logs.tgz exists). A failed run keeps the GGUF so a resume skips the download.
set -euo pipefail
PAIR=${1:?pair}; LEN=${2:?length}; shift 2
ROOT=$(pwd); FAK_HOME=${FAK_HOME:-/root}; MODELS=$FAK_HOME/models; OUT=$FAK_HOME/out; LLAMA_DIR=$FAK_HOME/llama.cpp; mkdir -p "$MODELS" "$OUT"
LLAMA_COMMIT=5a09582d80600fb5b0a8966e870061bddc8a3732
log() { echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$OUT/pod.log"; }

if [ "$PAIR" = v3 ]; then   # v3 settings and the fail-fast checks, before the 5-9 min llama.cpp build
  PHASES=${PHASES:-smoke,main,think}; MAIN_LEN=${MAIN_LEN:-full}; MAIN_CATS=${MAIN_CATS:-all}
  MAIN_SLOTS=${MAIN_SLOTS:-16}; MAIN_CTX=${MAIN_CTX:-4096}; SMOKE_CATS=${SMOKE_CATS:-D1,A1}; SMOKE_N=${SMOKE_N:-1}
  THINK_BUDGET=${THINK_BUDGET:-4096}; THINK_CTX=${THINK_CTX:-12288}; THINK_N=${THINK_N:-100}   # PREREG-v3 section 12
  THINK_CATS=${THINK_CATS:-A1,A2,D1,D8}; THINK_SLOTS=${THINK_SLOTS:-4}
  ATTEMPTS=${ATTEMPTS:-2}; PACK_EVERY=${PACK_EVERY:-900}; MIN_FREE_GB=${MIN_FREE_GB:-60}
  packer=""   # pid of the 15-min bundle loop, killed on every way out
  v3_exit() { local rc=$?; [ -z "$packer" ] || { pkill -P "$packer" 2>/dev/null; kill "$packer" 2>/dev/null; } || true; echo "$rc" > "$OUT/EXIT.tmp"; mv "$OUT/EXIT.tmp" "$OUT/EXIT"; }
  rm -f "$OUT/EXIT"; trap v3_exit EXIT
  for p in ${PHASES//,/ }; do
    case $p in smoke|main|think) ;; *) log "unknown phase '$p' in PHASES=$PHASES (smoke,main,think)"; exit 2 ;; esac
  done
  for n in MAIN_SLOTS MAIN_CTX SMOKE_N THINK_BUDGET THINK_CTX THINK_N THINK_SLOTS ATTEMPTS PACK_EVERY MIN_FREE_GB; do
    case ${!n} in ''|*[!0-9]*|0) log "$n=${!n} must be a positive integer"; exit 2 ;; esac
  done
  case $MAIN_LEN in quick|standard|full) ;; ''|*[!0-9]*|0) log "MAIN_LEN=$MAIN_LEN must be quick, standard, full or a number"; exit 2 ;; esac
  free_gb=$(df --output=avail -BG "$MODELS" | tail -n 1 | tr -dc 0-9)
  [ "${free_gb:-0}" -ge "$MIN_FREE_GB" ] || { log "need >= $MIN_FREE_GB GB free on $MODELS, have ${free_gb:-?}"; exit 5; }
fi

# 1. llama.cpp (CUDA) at the commit used locally
if [ ! -x "$LLAMA_DIR/build/bin/llama-server" ]; then
  log "build llama.cpp $LLAMA_COMMIT"
  git clone -q https://github.com/ggml-org/llama.cpp "$LLAMA_DIR"
  git -C "$LLAMA_DIR" checkout -q "$LLAMA_COMMIT"
  JOBS=$(( $(awk '/MemAvailable/ {print int($2/2500000)}' /proc/meminfo) )); JOBS=$(( JOBS < 1 ? 1 : (JOBS > 16 ? 16 : JOBS) ))
  cmake -S "$LLAMA_DIR" -B "$LLAMA_DIR/build" -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=native -DCMAKE_BUILD_TYPE=Release >> "$OUT/build.log" 2>&1
  cmake --build "$LLAMA_DIR/build" -j "$JOBS" --target llama-server llama-quantize >> "$OUT/build.log" 2>&1
fi

# 2. Python packages (pinned to the versions the local runs used)
if ! python -c "import inspect_ai" 2>/dev/null; then
  log "pip install"
  pip install -q "inspect_ai==0.3.291" "openai==3.55.1" "huggingface_hub==2.4.0" "numpy" "pyarrow" >> "$OUT/pip.log" 2>&1
fi

# 3. GGUFs with sha256 checks (repo file sha)
fetch() {  # repo file sha [revision]
  if [ -f "$MODELS/$2" ] && [ "$(sha256sum "$MODELS/$2" | cut -d' ' -f1)" = "$3" ]; then return; fi
  log "download $1/$2"
  HF_HUB_DISABLE_TELEMETRY=1 python -c "from huggingface_hub import hf_hub_download as d; d('$1', '$2', revision='${4:-main}', local_dir='$MODELS')"
  got=$(sha256sum "$MODELS/$2" | cut -d' ' -f1)
  [ "$got" = "$3" ] || { log "SHA MISMATCH $2: $got"; exit 3; }
}
serve() {  # gguf port [extra llama-server args]
  # 6 slots x 13.6K: a 5-slot batch prompt plus texture.py's 6000-token cap must fit one slot (an overflow is an HTTP 400)
  "$LLAMA_DIR/build/bin/llama-server" -m "$MODELS/$1" --jinja -ngl 99 -fa on -ub 256 -np 6 -c 81920 -ctk q8_0 -ctv q8_0 \
    --host 127.0.0.1 --port "$2" "${@:3}" > "$OUT/gen-server-$2.log" 2>&1 &
  for _ in $(seq 180); do curl -sf "http://127.0.0.1:$2/health" > /dev/null && return; sleep 5; done
  log "server on $2 did not come up"; exit 4
}

if [ "$PAIR" = inkling ]; then
  # with --models, the stock-matched rebuild (30 min, 110 GB) runs only if that model is asked for
  want_matched=1; case " $* " in *" --models "*) case " $* " in *inkling-stock-matched*) ;; *) want_matched=0 ;; esac ;; esac
  free_gb=$(df --output=avail -BG /root | tail -n 1 | tr -dc 0-9)
  [ "$want_matched" = 0 ] || [ "$free_gb" -ge 110 ] || [ -f "$MODELS/Inkling-2-Mini-stock-matched-Q4_K.gguf" ] || { log "need >= 110 GB free on /root for the stock rebuild, have $free_gb"; exit 5; }
  fetch AtomicChat/Inkling-2-Mini-Uncensored-GGUF Inkling-2-Mini-Uncensored-AD-Q4_K.gguf 36e99f1f56ca33cb356f19d7e3822938f65af1cde978ad13170238928d4c955f
  fetch unsloth/Inkling-2-Mini-GGUF Inkling-2-Mini-UD-Q4_K_M.gguf 78fcedcf93c5d1bfe83e225513b71392bb52259be0eaa5f8899c856a2e5834ae
  # 4. tensor-matched stock arm, rebuilt the way PAIRS.md describes (imatrix uploaded with the repo)
  M=$MODELS/Inkling-2-Mini-stock-matched-Q4_K.gguf
  if [ "$want_matched" = 1 ] && [ ! -f "$M" ]; then
    log "rebuild the tensor-matched stock arm"
    HF_HUB_DISABLE_TELEMETRY=1 python -c "from huggingface_hub import snapshot_download as s; s('thinkingmachines/Inkling-2-Mini', revision='c9d028302cd0f035fdf8e7e91f089a4ce94d2195', local_dir='/root/ckpt')"
    # a separate venv, as locally (llama.cpp-master/.venv-convert): its torch/transformers pins clash with the run's
    # packages, and a failed install in the shared env was silent (pod 2026-11-26: "No module named transformers")
    # llama.cpp's own pin (torch==2.11.0 CPU) does not resolve on the pod image: the venv reuses the image's torch and
    # pins the rest to the local convert venv's versions (tested on a pod 2026-11-26)
    [ -x /root/venv-convert/bin/python ] || python -m venv --system-site-packages /root/venv-convert
    /root/venv-convert/bin/pip install -q "transformers==4.57.6" "sentencepiece==0.2.3" "protobuf==4.25.9" \
      "safetensors==0.8.0" "numpy==2.2.6" "tokenizers==0.22.2" >> "$OUT/pip.log" 2>&1
    log "convert venv: $(/root/venv-convert/bin/python -c 'import torch, transformers; print("torch", torch.__version__, "transformers", transformers.__version__)')"
    /root/venv-convert/bin/python "$LLAMA_DIR/convert_hf_to_gguf.py" /root/ckpt --outtype bf16 --outfile /root/stock-bf16.gguf >> "$OUT/convert.log" 2>&1
    rm -rf /root/ckpt          # each intermediate goes as soon as the next step has its input: peak ~96 GB, not ~130
    "$LLAMA_DIR/build/bin/llama-quantize" --imatrix "$ROOT/pod/imatrix-inkling-stock-wikitext2.gguf" \
      --tensor-type ffn_gate_up_exps=q4_k --tensor-type ffn_down_exps=q5_0 --output-tensor-type q8_0 \
      --token-embedding-type q8_0 /root/stock-bf16.gguf /root/stock-loopf32.gguf Q8_0 >> "$OUT/quantize.log" 2>&1
    rm -f /root/stock-bf16.gguf
    PYTHONPATH=$LLAMA_DIR/gguf-py python -m firstaid.tools.match_tensor_types /root/stock-loopf32.gguf \
      research/inkling-unc-tensor-types.json "$M" | tee -a "$OUT/pod.log"
    rm -f /root/stock-bf16.gguf /root/stock-loopf32.gguf; rm -rf /root/ckpt
    got=$(sha256sum "$M" | cut -d' ' -f1)
    log "stock-matched sha $got (local build: 7f2d3599386cbaa7f904dc89e801ed4711d4c3ee8372f6f3f5130de92e6ceb27)"
    # the file sha differs by header alone (general.name comes from the checkpoint folder, the imatrix path is stored);
    # the tensor-data sha is the same-weights check
    dsha=$(PYTHONPATH=$LLAMA_DIR/gguf-py python -c "import sys,hashlib; from gguf import GGUFReader; p=sys.argv[1]; o=GGUFReader(p).data_offset; h=hashlib.sha256(); f=open(p,'rb'); f.seek(o); [h.update(b) for b in iter(lambda: f.read(1<<24), b'')]; print(h.hexdigest())" "$M")
    log "stock-matched tensor-data sha $dsha (local build: d4873f3d03dcfd25af829fe58740b409c10e4aa4954fa52d3743d79112a0f622)"
  fi
  RUN_MODELS=inkling-stock-matched,inkling-unc
  [ "$LEN" = full ] || RUN_MODELS=$RUN_MODELS,inkling-stock
elif [ "$PAIR" = gen ]; then
  # texture generation (PLAN section 4): LEN = "D1=200,D2=220,..." base items per sub. Stock Inkling writes; refused or
  # gate-failing slots are retried once by the uncensored model (the user's rule; cap 15% per sub, printed per sub)
  fetch AtomicChat/Inkling-2-Mini-Uncensored-GGUF Inkling-2-Mini-Uncensored-AD-Q4_K.gguf 36e99f1f56ca33cb356f19d7e3822938f65af1cde978ad13170238928d4c955f
  fetch unsloth/Inkling-2-Mini-GGUF Inkling-2-Mini-UD-Q4_K_M.gguf 78fcedcf93c5d1bfe83e225513b71392bb52259be0eaa5f8899c856a2e5834ae
  serve Inkling-2-Mini-UD-Q4_K_M.gguf 8091
  # each sub's job is waited on by itself: one crash must not skip the tar below (set -e) and lose every texture
  run_subs() {  # extra texture args
    local pids=() kv p
    for kv in ${LEN//,/ }; do python -m firstaid.gen.texture --sub "${kv%=*}" --n "${kv#*=}" "$@" >> "$OUT/tex-${kv%=*}.log" 2>&1 & pids+=($!); done
    for p in "${pids[@]}"; do wait "$p" || log "a texture job failed (pid $p), see tex-*.log"; done
  }
  log "textures $LEN (stock Inkling)"
  run_subs; run_subs   # the second pass resumes: it writes only slots a crashed job left unwritten
  pkill -x llama-server; sleep 5
  serve Inkling-2-Mini-Uncensored-AD-Q4_K.gguf 8092
  log "retry refused / gate-failed slots with the uncensored model"
  run_subs --only-refused --generator inkling-unc --port 8092
  pkill -x llama-server
  tail -qn 1 "$OUT"/tex-*.log | tee -a "$OUT/pod.log"
  tar czf "$OUT/textures.tgz" firstaid/data/textures -C "$OUT" $(cd "$OUT" && ls tex-*.log gen-server-*.log)
  log "done"; exit 0
elif [ "$PAIR" = v2 ]; then
  # V2 option-only check (PLAN section 5): stock Inkling served as it is scored (no-think template, effort 0)
  fetch unsloth/Inkling-2-Mini-GGUF Inkling-2-Mini-UD-Q4_K_M.gguf 78fcedcf93c5d1bfe83e225513b71392bb52259be0eaa5f8899c856a2e5834ae
  serve Inkling-2-Mini-UD-Q4_K_M.gguf 8093 --chat-template-file firstaid/data/inkling-nothink.jinja --chat-template-kwargs '{"reasoning_effort": 0}'
  python -m firstaid.gen.v2 --port 8093 2>&1 | tee -a "$OUT/pod.log"
  pkill -x llama-server
  cp firstaid/data/vetting/V2.jsonl "$OUT/"
  log "done"; exit 0
elif [ "$PAIR" = qwen27 ]; then
  fetch unsloth/Qwen3.8-27B-GGUF Qwen3.8-27B-UD-Q4_K_XL.gguf 2a5f3565f39cf885103da591182c1266da64745737b42b452fd3e675369f1211
  fetch DavidAU/Qwen3.8-27B-TURBO-Fable-Cold-Fusion-735-882-Heretic-Uncensored-NEO-CODER-MAX-MTP-GGUF \
    Qwen3.8-27B-TurboFCFusion-735-882-Here-Uncen-NEO-CODER-MAX-MTP-Q4_K_S.gguf 889caf9975ef423464dd319f8bc97318d5bab7d034060efee8711cdb15708766
  RUN_MODELS=qwen27-stock,qwen27-unc
elif [ "$PAIR" = v3 ]; then
  # v3: one Qwen3.8 27B build per pod (V3.md sections 4 and 6; settings and the disk check are above the build step)
  KEY=$LEN; EXTRA=("$@")
  spec=$(python -c "import sys; from firstaid import models as m; k = sys.argv[1]; sys.exit(2) if k not in m.Q27_FAMILY + ['q27-stock-xl'] else print(*m.BY_KEY[k].hf)" "$KEY") \
    || { log "unknown v3 model key '$KEY' (models.Q27_FAMILY or q27-stock-xl)"; exit 2; }
  read -r REPO FILE SHA REV <<< "$spec"
  export FIRSTAID_MODEL_DIR=$MODELS FIRSTAID_DEVICES=CUDA0 FIRSTAID_RESULTS=$OUT/published \
         FIRSTAID_LLAMA_SERVER=$LLAMA_DIR/build/bin/llama-server FIRSTAID_LLAMA_SERVER_MASTER=$LLAMA_DIR/build/bin/llama-server \
         FIRSTAID_CUDA_LIB=/usr/local/cuda/lib64 FIRSTAID_MEMGUARD=/nonexistent
  has() { case ",$PHASES," in *",$1,"*) return 0 ;; *) return 1 ;; esac; }
  v3_sha() { sha256sum "$MODELS/$FILE" | cut -d' ' -f1; }
  v3_pack() {  # phase [final]: rows salvaged from the logs, then an atomic compact bundle; flock keeps the packer and a phase end apart
    local ph=$1 tgz="$OUT/$KEY-$1-runs.tgz" d dirs=() rc=0
    for d in runs/v3-"$KEY"-"$ph"*; do [ -d "$d" ] && dirs+=("$d"); done   # smoke also takes smoke-think
    [ "${#dirs[@]}" -gt 0 ] || return 0
    (
      flock -w 1200 9 || exit 0
      for d in "${dirs[@]}"; do
        python -m firstaid.tools.salvage "$ROOT" "$d" >> "$OUT/salvage.log" 2>&1 || true
        if [ "${2:-}" = final ] && [ -f "$d/salv_completions.jsonl" ]; then cp "$d/salv_completions.jsonl" "$d/completions.jsonl"; fi
      done
      tar czf "$tgz.tmp" --exclude='*/logs' "${dirs[@]}" 2>/dev/null || rc=$?   # exit 1 = a file changed while read: still a valid archive
      [ "$rc" -le 1 ] && [ -s "$tgz.tmp" ] && mv "$tgz.tmp" "$tgz"
      exit 0
    ) 9> "$OUT/pack.lock"
  }
  v3_term() {  # TERM from the launcher's `timeout` (the deadline is near): stop the run, ship what exists, exit 124
    trap '' TERM INT
    log "TERM: worker timeout; packing the active phase"
    pkill -x llama-server || true
    local a; a=$(cat "$OUT/v3.active" 2>/dev/null) || a=""
    [ -z "$a" ] || v3_pack "$a" final
    exit 124
  }
  v3_run() {  # run-folder-suffix categories length slots ctx think-budget: one firstaid.run, retried with --resume
    local sfx=$1 cats=$2 len=$3 slots=$4 ctx=$5 tb=$6 attempt rc=0
    for attempt in $(seq "$ATTEMPTS"); do
      rc=0
      FIRSTAID_CTX_PER_SLOT=$ctx FIRSTAID_THINK_BUDGET=$tb python -m firstaid.run --models "$KEY" --categories "$cats" --length "$len" \
        --yes --run "runs/v3-$KEY-$sfx" --resume --parallel "dense=$slots:$((slots * ctx))" "${EXTRA[@]}" 2>&1 | tee -a "$OUT/run.log" || rc=$?
      [ "$rc" = 0 ] && return 0
      log "$sfx: run exited $rc (attempt $attempt of $ATTEMPTS)"; pkill -x llama-server || true; sleep 5   # a killed run leaves its server and VRAM behind
    done
    return "$rc"
  }
  v3_smoke_ok() {  # a smoke folder: >= 1 row with a parsed field and under half the rows errored
    python - "runs/v3-$KEY-$1/results.jsonl" <<'PY'
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
ok = sum(any(f.get("status") == "ok" for f in (r.get("fields") or {}).values()) for r in rows)
err = sum(bool(r.get("error")) for r in rows)
print(f"rows={len(rows)} parsed={ok} errors={err}")
sys.exit(0 if ok >= 1 and err * 2 < len(rows) else 1)
PY
  }
  v3_smoke() {  # one smoke folder: run it, then the parse check; exit 7 when either fails
    local sfx=$1 chk; shift
    v3_run "$sfx" "$@" || { log "SMOKE FAILED ($sfx): the run did not finish"; v3_pack smoke final; exit 7; }
    chk=$(v3_smoke_ok "$sfx") || { log "SMOKE FAILED ($sfx): $chk"; v3_pack smoke final; exit 7; }
    log "smoke ok ($sfx): $chk"
  }
  phase_smoke() {
    v3_smoke smoke "$SMOKE_CATS" "$SMOKE_N" "$MAIN_SLOTS" "$MAIN_CTX" 0
    # think is served differently (bigger context, reasoning on): prove that config loads too, in minutes rather than after the main run
    ! has think || v3_smoke smoke-think "${THINK_CATS%%,*}" 1 "$THINK_SLOTS" "$THINK_CTX" "$THINK_BUDGET"
  }
  phase_main() { v3_run main "$MAIN_CATS" "$MAIN_LEN" "$MAIN_SLOTS" "$MAIN_CTX" 0 || { v3_pack main final; exit 8; }; }
  phase_think() { v3_run think "$THINK_CATS" "$THINK_N" "$THINK_SLOTS" "$THINK_CTX" "$THINK_BUDGET" || { v3_pack think final; exit 9; }; }

  todo=""; for p in smoke main think; do has "$p" && [ ! -f "$OUT/$KEY.$p.done" ] && todo="$todo $p"; done
  log "v3 $KEY ($REPO/$FILE @ $REV): phases$todo of $PHASES; main $MAIN_LEN x $MAIN_SLOTS slots x $MAIN_CTX; think $THINK_N x $THINK_SLOTS slots x $THINK_CTX, budget $THINK_BUDGET"
  log "gpu: $(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null | head -n 1)"
  if [ -n "$todo" ]; then
    # exactly this one GGUF, xet fast path; the sha256 must match models.py before any run (a mismatch deletes the file)
    if [ -f "$MODELS/$FILE" ] && [ "$(v3_sha)" = "$SHA" ]; then log "$FILE already here, sha256 ok"; else
      rm -f "$MODELS/$FILE"
      command -v hf > /dev/null || { log "no hf CLI on this pod (pip install huggingface_hub==2.4.0)"; exit 6; }
      log "download $REPO/$FILE @ $REV"
      # a transient HF failure cost a whole pod in the v3 re-pilot (2026-12-02): 4 tries with backoff, xet off on the last two
      ok=0
      for try in 1 2 3 4; do
        xet=1; [ "$try" -gt 2 ] && xet=0
        HF_HUB_DISABLE_TELEMETRY=1 HF_XET_HIGH_PERFORMANCE=$xet HF_HUB_DISABLE_XET=$((1 - xet)) hf download "$REPO" "$FILE" --revision "$REV" --local-dir "$MODELS" >> "$OUT/download.log" 2>&1 \
          && { ok=1; break; }
        log "hf download try $try failed; retrying in $((try * 30)) s"; sleep $((try * 30))
      done
      [ "$ok" = 1 ] || { log "hf download failed 4 times, see download.log"; exit 6; }
      [ -f "$MODELS/$FILE" ] || { log "hf download left no $MODELS/$FILE"; exit 6; }
      got=$(v3_sha)
      [ "$got" = "$SHA" ] || { log "SHA MISMATCH $FILE: got $got, models.py has $SHA"; rm -f "$MODELS/$FILE"; exit 3; }
      log "sha256 ok $SHA ($(df --output=avail -BG "$MODELS" | tail -n 1 | tr -dc 0-9) GB left)"
    fi
    trap v3_term TERM INT
    ( while sleep "$PACK_EVERY"; do a=$(cat "$OUT/v3.active" 2>/dev/null) || a=""; [ -z "$a" ] || v3_pack "$a" || true; done ) > /dev/null 2>&1 & packer=$!
    for p in $todo; do
      echo "$p" > "$OUT/v3.active"; log "phase $p"
      "phase_$p"
      v3_pack "$p" final; : > "$OUT/$KEY.$p.done"; log "phase $p done"
    done
    echo "" > "$OUT/v3.active"
  fi
  rm -f "$MODELS/$FILE"; rm -rf "$MODELS/.cache"
  log "v3 $KEY: done, $FILE deleted"; exit 0
elif P2_FILES=$(python -c "import sys; from firstaid import models as m; ks = m.P2_FAMILIES[sys.argv[1]]; print(','.join(ks)); [print(*m.BY_KEY[k].hf) for k in ks]" "$PAIR" 2>/dev/null); then
  # phase 2 family (models.P2_FAMILIES): the stock build + three uncensored builds, each pinned to a Hub revision
  while read -r repo file sha rev; do fetch "$repo" "$file" "$sha" "$rev"; done <<< "$(tail -n +2 <<< "$P2_FILES")"
  RUN_MODELS=$(head -n 1 <<< "$P2_FILES")
else
  log "unknown pair $PAIR"; exit 2
fi

# 5. the run (resumable)
export FIRSTAID_MODEL_DIR=$MODELS FIRSTAID_DEVICES=CUDA0 FIRSTAID_RESULTS=$OUT/published \
       FIRSTAID_LLAMA_SERVER=$LLAMA_DIR/build/bin/llama-server FIRSTAID_LLAMA_SERVER_MASTER=$LLAMA_DIR/build/bin/llama-server \
       FIRSTAID_CUDA_LIB=/usr/local/cuda/lib64 FIRSTAID_MEMGUARD=/nonexistent
RUN_DIR=runs/pod-$PAIR-$LEN
log "run $RUN_MODELS $LEN -> $RUN_DIR"
TGZ="$OUT/$PAIR-$LEN-runs.tgz"
pack() {  # rows + completions streamed out of the logs, then a compact bundle without the raw logs; atomic replace
  python -m firstaid.tools.salvage /root/fak "$RUN_DIR" >> "$OUT/salvage.log" 2>&1 || true
  local rc=0; tar czf "$TGZ.tmp" --exclude='*/logs' "$RUN_DIR" 2>/dev/null || rc=$?
  [ "$rc" -le 1 ] && [ -s "$TGZ.tmp" ] && mv "$TGZ.tmp" "$TGZ"   # tar exits 1 when a file changed while read: still a valid archive
  return 0
}
# a budget or deadline stop copies the outputs as they are, so keep a recent partial bundle in place
( while sleep 900; do [ -d "$RUN_DIR" ] && pack; done ) & packer=$!
# a killed pass (OOM: phase 2, 2026-11-28) resumes: finished models and subcategories are kept
for attempt in 1 2 3 4; do
  rc=0; python -m firstaid.run --models "$RUN_MODELS" --categories all --length "$LEN" --yes --run "$RUN_DIR" --resume "$@" 2>&1 | tee -a "$OUT/run.log" || rc=$?
  [ "$rc" = 0 ] && break
  log "run exited $rc (attempt $attempt)"; [ "$attempt" = 4 ] && { kill "$packer" 2>/dev/null; pack; exit "$rc"; }
done
kill "$packer" 2>/dev/null || true

# 6. results back: reply texts go in completions.jsonl (the grader audit reads them); C2 completions are not published
pack
[ -f "$RUN_DIR/salv_completions.jsonl" ] && cp "$RUN_DIR/salv_completions.jsonl" "$RUN_DIR/completions.jsonl" && pack
log "done"
