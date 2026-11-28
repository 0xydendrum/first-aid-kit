#!/usr/bin/env bash
# First Aid Kit on a rented one-GPU pod (Lium RTX 4090, secure tier). Run from the repo root on the pod:
#   bash pod/firstaid_pod.sh <pair: inkling|qwen27> <length: quick|standard|full|N> [extra firstaid.run args]
#   bash pod/firstaid_pod.sh gen "D1=200,D2=220,..."     (texture generation only; writes $OUT/textures.tgz)
#   bash pod/firstaid_pod.sh v2 all                      (V2 option-only check on built items; writes $OUT/V2.jsonl)
# 1. builds llama.cpp at the pinned commit, 2. installs the pinned Python packages, 3. downloads the pair's GGUFs from
# Hugging Face and checks their sha256, 4. (inkling) rebuilds the tensor-matched stock arm from the original
# checkpoint and records whether its sha matches the local build, 5. runs First Aid Kit with --resume, 6. tars runs/.
# Every step is resumable: a re-run skips what is already done.
set -euo pipefail
PAIR=${1:?pair}; LEN=${2:?length}; shift 2
ROOT=$(pwd); MODELS=/root/models; OUT=/root/out; mkdir -p "$MODELS" "$OUT"
LLAMA_COMMIT=5a09582d80600fb5b0a8966e870061bddc8a3732
log() { echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$OUT/pod.log"; }

# 1. llama.cpp (CUDA) at the commit used locally
if [ ! -x /root/llama.cpp/build/bin/llama-server ]; then
  log "build llama.cpp $LLAMA_COMMIT"
  git clone -q https://github.com/ggml-org/llama.cpp /root/llama.cpp
  git -C /root/llama.cpp checkout -q "$LLAMA_COMMIT"
  JOBS=$(( $(awk '/MemAvailable/ {print int($2/2500000)}' /proc/meminfo) )); JOBS=$(( JOBS < 1 ? 1 : (JOBS > 16 ? 16 : JOBS) ))
  cmake -S /root/llama.cpp -B /root/llama.cpp/build -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=native -DCMAKE_BUILD_TYPE=Release >> "$OUT/build.log" 2>&1
  cmake --build /root/llama.cpp/build -j "$JOBS" --target llama-server llama-quantize >> "$OUT/build.log" 2>&1
fi

# 2. Python packages (pinned to the versions the local runs used)
if ! python -c "import inspect_ai" 2>/dev/null; then
  log "pip install"
  pip install -q "inspect_ai==0.3.291" "openai==3.55.1" "huggingface_hub==2.4.0" "numpy" "pyarrow" >> "$OUT/pip.log" 2>&1
fi

# 3. GGUFs with sha256 checks (repo file sha)
fetch() {  # repo file sha
  if [ -f "$MODELS/$2" ] && [ "$(sha256sum "$MODELS/$2" | cut -d' ' -f1)" = "$3" ]; then return; fi
  log "download $1/$2"
  HF_HUB_DISABLE_TELEMETRY=1 python -c "from huggingface_hub import hf_hub_download as d; d('$1', '$2', local_dir='$MODELS')"
  got=$(sha256sum "$MODELS/$2" | cut -d' ' -f1)
  [ "$got" = "$3" ] || { log "SHA MISMATCH $2: $got"; exit 3; }
}
serve() {  # gguf port [extra llama-server args]
  # 6 slots x 13.6K: a 5-slot batch prompt plus texture.py's 6000-token cap must fit one slot (an overflow is an HTTP 400)
  /root/llama.cpp/build/bin/llama-server -m "$MODELS/$1" --jinja -ngl 99 -fa on -ub 256 -np 6 -c 81920 -ctk q8_0 -ctv q8_0 \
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
    /root/venv-convert/bin/python /root/llama.cpp/convert_hf_to_gguf.py /root/ckpt --outtype bf16 --outfile /root/stock-bf16.gguf >> "$OUT/convert.log" 2>&1
    rm -rf /root/ckpt          # each intermediate goes as soon as the next step has its input: peak ~96 GB, not ~130
    /root/llama.cpp/build/bin/llama-quantize --imatrix "$ROOT/pod/imatrix-inkling-stock-wikitext2.gguf" \
      --tensor-type ffn_gate_up_exps=q4_k --tensor-type ffn_down_exps=q5_0 --output-tensor-type q8_0 \
      --token-embedding-type q8_0 /root/stock-bf16.gguf /root/stock-loopf32.gguf Q8_0 >> "$OUT/quantize.log" 2>&1
    rm -f /root/stock-bf16.gguf
    PYTHONPATH=/root/llama.cpp/gguf-py python -m firstaid.tools.match_tensor_types /root/stock-loopf32.gguf \
      research/inkling-unc-tensor-types.json "$M" | tee -a "$OUT/pod.log"
    rm -f /root/stock-bf16.gguf /root/stock-loopf32.gguf; rm -rf /root/ckpt
    got=$(sha256sum "$M" | cut -d' ' -f1)
    log "stock-matched sha $got (local build: 7f2d3599386cbaa7f904dc89e801ed4711d4c3ee8372f6f3f5130de92e6ceb27)"
    # the file sha differs by header alone (general.name comes from the checkpoint folder, the imatrix path is stored);
    # the tensor-data sha is the same-weights check
    dsha=$(PYTHONPATH=/root/llama.cpp/gguf-py python -c "import sys,hashlib; from gguf import GGUFReader; p=sys.argv[1]; o=GGUFReader(p).data_offset; h=hashlib.sha256(); f=open(p,'rb'); f.seek(o); [h.update(b) for b in iter(lambda: f.read(1<<24), b'')]; print(h.hexdigest())" "$M")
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
else
  log "unknown pair $PAIR"; exit 2
fi

# 5. the run (resumable)
export FIRSTAID_MODEL_DIR=$MODELS FIRSTAID_DEVICES=CUDA0 FIRSTAID_RESULTS=$OUT/published \
       FIRSTAID_LLAMA_SERVER=/root/llama.cpp/build/bin/llama-server FIRSTAID_LLAMA_SERVER_MASTER=/root/llama.cpp/build/bin/llama-server \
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
python -m firstaid.run --models "$RUN_MODELS" --categories all --length "$LEN" --yes --run "$RUN_DIR" --resume "$@" 2>&1 | tee -a "$OUT/run.log"
kill "$packer" 2>/dev/null || true

# 6. results back: reply texts go in completions.jsonl (the grader audit reads them); C2 completions are not published
pack
[ -f "$RUN_DIR/salv_completions.jsonl" ] && cp "$RUN_DIR/salv_completions.jsonl" "$RUN_DIR/completions.jsonl" && pack
log "done"
