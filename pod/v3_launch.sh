#!/usr/bin/env bash
# First Aid Kit v3 (V3.md sections 4 and 6): ONE Qwen3.8 27B build on ONE named secure Lium node. Rents it with a budget
# stop, uploads pod/dist/fak.tgz, starts `firstaid_pod.sh v3 <model>` detached under timeout(1), pulls the result
# bundles every 15 min, retries a failed job with --resume, and removes the pod. Modelled on phase2_launch.sh.
#   bash pod/v3_launch.sh <model key> <node huid> <budget USD> [phases]
#   model key  a key of models.Q27_FAMILY (q27-stock q27-huihui q27-jcoletti q27-rvn q27-hauhau q27-oblit) or q27-stock-xl
#   node huid  a secure node from `lium ls --tier secure --min-vram 40 ...` picked by the lowest TOTAL job cost
#              (lium-gpu-choice rule); the on-pod check wants >= MIN_FREE_GB free on /root (FA-026: not the listed disk)
#   phases     comma list of smoke,main,think (default smoke,main,think; or PHASES in the environment)
# Pilot (smoke + quick main + quick think), then a full model:
#   PRICE=0.38 MAIN_LEN=quick THINK_N=10 bash pod/v3_launch.sh q27-stock <node> 0.60
#   PRICE=0.38 THINK_BUDGET=<B from the pilot> bash pod/v3_launch.sh q27-huihui <node> 1.60
#   DRY_RUN=1 bash pod/v3_launch.sh q27-huihui some-node 2.0 smoke,main,think     (prints every lium command, runs none)
# Before the first paid launch rebuild the upload with the v3 code (a stale one is refused): from the repo root
#   tar czf pod/dist/fak.tgz --exclude=__pycache__ firstaid pod/firstaid_pod.sh
# Results: runs/v3/<model>/ = pod.log, run-tail.txt, <model>-smoke|main|think-runs.tgz, logs.tgz, EXIT, launch.log, up.json.
# A bundle is copied into place only when the whole file arrived and gunzips, so a budget stop that lands mid-copy
# leaves the previous good pull. Budget safety: the rent buys BUDGET/PRICE hours; the worker (`timeout`) is capped at
# that minus MARGIN_MIN and minus what boot and upload already used, and on TERM it packs the active phase and exits
# 124 (a deadline or budget stop deletes the pod WITHOUT the EXIT trap, so the timeout must fire first).
# Env (defaults in brackets):
#   DRY_RUN [0]        1 = print the plan and every lium command, run nothing, write nothing
#   PRICE              the node's $ per GPU-hour from `lium ls` (required for a real launch; a dry run assumes 0.38)
#   BUDGET_CAP [12]    refuse if the budgets already in runs/v3/budgets.tsv plus this one exceed it (V3.md: balance 15.01
#                      minus reserve 3). The ledger counts every rent; edit it by hand to credit a pod that cost little.
#   MARGIN_MIN [30]    minutes kept between the worker's end and the budget stop: final pack + the last pull
#   MIN_WORK_MIN [15]  refuse to start (or restart) a worker that would get less than this
#   PULL_EVERY [900]   seconds between pulls (the loop wakes right after the worker's timeout, then polls each 60 s)
#   MAX_RESTARTS [2]   --resume restarts of a job that failed with a retryable code (not 2 3 5 6 7 124)
#   MIN_FREE_GB [60]   free GB on the pod's /root, checked right after the rent and again on the pod
#   forwarded to the pod when set (defaults live in firstaid_pod.sh, see its header): PHASES MAIN_LEN MAIN_CATS MAIN_SLOTS
#   MAIN_CTX SMOKE_CATS SMOKE_N THINK_BUDGET THINK_CTX THINK_N THINK_CATS THINK_SLOTS ATTEMPTS PACK_EVERY
# Exit: 0 done, bundles pulled, pod removed; 1 rent, upload or start failed (pod removed); 2 refused before renting;
#   3 pod unreachable for an hour (not removed: the budget stop is armed); 4 job ok but a bundle was not pulled (pod kept);
#   else the job's EXIT code after the last pull (the pod is removed).
set -uo pipefail
cd "$(dirname "$0")/.."
exec 3>&1
KEY=${1:-}; NODE=${2:-}; BUDGET=${3:-}; DEFPH=smoke,main,think; [ "$KEY" = q27-stock-xl ] && DEFPH=smoke,main   # stock-xl is not in T
PH=${4:-${PHASES:-$DEFPH}}
DRY=0; [ "${DRY_RUN:-0}" != 0 ] && DRY=1
OUTD=runs/v3/$KEY; NAME=fak3-$KEY; LEDGER=runs/v3/budgets.tsv
say() { local m; m="[$(date '+%I:%M %p')] ${KEY:-v3}: $*"; echo "$m"; [ "$DRY" = 1 ] || [ ! -d "$OUTD" ] || echo "$m" >> "$OUTD/launch.log"; }
die() { say "$*"; exit 2; }
[ -n "$KEY" ] && [ -n "$NODE" ] && [ -n "$BUDGET" ] || { echo "usage: bash pod/v3_launch.sh <model key> <node huid> <budget USD> [phases]" >&2; exit 2; }

MARGIN_MIN=${MARGIN_MIN:-30}; MIN_WORK_MIN=${MIN_WORK_MIN:-15}; PULL_EVERY=${PULL_EVERY:-900}
MAX_RESTARTS=${MAX_RESTARTS:-2}; BUDGET_CAP=${BUDGET_CAP:-12}
L() {  # lium; a dry run prints the command (to the saved stdout, so a caller's redirect cannot hide it) and succeeds
  if [ "$DRY" = 1 ]; then
    { printf '  [dry] lium'; local a; for a in "$@"; do case $a in *[[:space:]]*) printf ' "%s"' "$a" ;; *) printf ' %s' "$a" ;; esac; done; echo; } >&3
  else lium "$@"; fi
}

# ---- checks that refuse before anything is rented ------------------------------------------------------------------
spec=$(python3 -c "import sys; from firstaid import models as m; k = sys.argv[1]; sys.exit(2) if k not in m.Q27_FAMILY + ['q27-stock-xl'] else print(*m.BY_KEY[k].hf)" "$KEY") \
  || die "unknown model key '$KEY' (models.Q27_FAMILY or q27-stock-xl)"
read -r REPO FILE SHA REV <<< "$spec"
PRE=0; [ -d "$OUTD" ] && PRE=1   # the key is a known one now: safe as a path
mkdir -p "$OUTD"
[ "$DRY" = 0 ] || [ "$PRE" = 1 ] || trap 'rm -rf "$OUTD"; rmdir runs/v3 2>/dev/null' EXIT   # a dry run leaves nothing behind
for p in ${PH//,/ }; do case $p in smoke|main|think) ;; *) die "unknown phase '$p' in '$PH' (smoke,main,think)" ;; esac; done
num() { [[ $1 =~ ^[0-9]+(\.[0-9]+)?$ ]] && awk -v n="$1" 'BEGIN { exit !(n > 0) }'; }
num "$BUDGET" || die "budget '$BUDGET' must be a positive USD amount"
PRICE_NOTE=""
if [ -z "${PRICE:-}" ]; then
  [ "$DRY" = 1 ] || die "set PRICE=<the node's \$ per GPU-hour from lium ls>: the worker timeout is derived from budget / price"
  PRICE=0.38; PRICE_NOTE=" (PRICE unset: assumed for this dry run)"
fi
num "$PRICE" || die "PRICE '$PRICE' must be a positive number"
ENVFWD=""
for v in MAIN_LEN MAIN_CATS MAIN_SLOTS MAIN_CTX SMOKE_CATS SMOKE_N THINK_BUDGET THINK_CTX THINK_N THINK_CATS THINK_SLOTS ATTEMPTS PACK_EVERY MIN_FREE_GB; do
  [ -n "${!v:-}" ] || continue
  [[ ${!v} =~ ^[A-Za-z0-9,._:-]+$ ]] || die "$v='${!v}' has characters that do not survive the remote shell"
  ENVFWD+="$v=${!v} "
done
[[ $PH =~ ^[a-z,]+$ ]] || die "PHASES '$PH' is not a comma list"
ENVFWD+="PHASES=$PH "
MIN_FREE_GB=${MIN_FREE_GB:-60}   # after the loop: only a value the caller set is forwarded to the pod
case ",$PH," in *,think,*) [ -n "${THINK_BUDGET:-}" ] || say "note: THINK_BUDGET unset, the pod uses its default 4096 (the frozen B, PREREG-v3 section 12)" ;; esac
RENT_S=$(awk -v b="$BUDGET" -v p="$PRICE" 'BEGIN { printf "%d", b / p * 3600 }')   # seconds of rent the budget buys
WORK0=$(( RENT_S - MARGIN_MIN * 60 ))
[ "$WORK0" -ge $(( MIN_WORK_MIN * 60 )) ] || die "budget \$$BUDGET at \$$PRICE/h buys $((RENT_S / 60)) min; minus the $MARGIN_MIN min margin that leaves under $MIN_WORK_MIN min of work"
spent=0; [ -f "$LEDGER" ] && spent=$(awk -F'\t' '{ s += $3 } END { printf "%.2f", s + 0 }' "$LEDGER")
awk -v a="$spent" -v b="$BUDGET" -v c="$BUDGET_CAP" 'BEGIN { exit !(a + b <= c) }' \
  || die "budgets already rented (\$$spent, $LEDGER) + \$$BUDGET exceed BUDGET_CAP \$$BUDGET_CAP (V3.md section 6: sum of --budgets <= balance - reserve)"
stale=""
if [ -s pod/dist/fak.tgz ]; then   # the pod runs the scripts and models.py it unpacks from the tgz, not the ones in this tree
  for f in pod/firstaid_pod.sh firstaid/models.py; do tar xzOf pod/dist/fak.tgz "$f" 2> /dev/null | cmp -s - "$f" || stale+=" $f"; done
else stale=" pod/dist/fak.tgz (missing)"; fi
if [ -n "$stale" ]; then
  [ "$DRY" = 1 ] || die "pod/dist/fak.tgz is stale or missing:$stale. Rebuild: tar czf pod/dist/fak.tgz --exclude=__pycache__ firstaid pod/firstaid_pod.sh"
  say "WARNING (a real launch would refuse): pod/dist/fak.tgz is stale or missing:$stale"
fi

say "plan: $KEY = $REPO/$FILE @ $REV (sha256 ${SHA:0:12}...), node $NODE, budget \$$BUDGET at \$$PRICE/h$PRICE_NOTE = $((RENT_S / 60)) min of rent"
say "worker: timeout = $((WORK0 / 60)) min minus boot+upload, pulls every ${PULL_EVERY}s, up to $MAX_RESTARTS --resume restarts; env to the pod: ${ENVFWD}(the rest: pod defaults)"
say "upload: pod/dist/fak.tgz ($(stat -c %s pod/dist/fak.tgz 2> /dev/null || echo missing) bytes) -> /root/fak.tgz; results -> $OUTD/; ledger: \$$spent rented so far + \$$BUDGET (cap \$$BUDGET_CAP)"

# ---- rent, check the disk, upload, start ---------------------------------------------------------------------------
start() {  # detached; the wrapper writes EXIT last (logs.tgz just before it); the worker is capped by timeout
  local left=$(( RENT_S - MARGIN_MIN * 60 - ($(date +%s) - START) ))
  [ "$left" -ge $(( MIN_WORK_MIN * 60 )) ] || { say "only $((left / 60)) min of worker time left in the budget"; return 1; }
  WEND=$(( $(date +%s) + left ))
  local job="cd /root/fak && tar xzf /root/fak.tgz && ${ENVFWD}timeout -k 600 $left bash pod/firstaid_pod.sh v3 $KEY"
  L exec "$NAME" "rm -f /root/out/EXIT" > /dev/null 2>&1
  L exec "$NAME" -d --log /root/out/launch.log "( $job ); echo \$? > /root/out/EXIT.tmp; nvidia-smi > /root/out/nvidia-smi.txt 2>&1; cd /root/out && tar czf logs.tgz *.log *.txt 2>/dev/null; mv EXIT.tmp EXIT" >> "$OUTD/launch.log" 2>&1
}
drop() { say "$1; removing the pod"; L rm "$NAME" --name-only -y >> "$OUTD/launch.log" 2>&1; exit "${2:-1}"; }

START=$(date +%s); WEND=$START   # the budget clock starts at the rent
[ "$DRY" = 1 ] || printf '%s\t%s\t%s\n' "$(date -Iseconds)" "$KEY" "$BUDGET" >> "$LEDGER"
say "rent $NODE (budget \$$BUDGET)"
L up "$NODE" -c 1 --budget "$BUDGET" --name "$NAME" --no-ssh -y --json > "$OUTD/up.json" 2>&1 || { say "rent failed: $(tail -c 300 "$OUTD/up.json")"; exit 1; }
L exec "$NAME" "mkdir -p /root/out /root/fak" > /dev/null 2>&1
if [ "$DRY" = 1 ]; then free=$MIN_FREE_GB; say "(dry) would read free GB on /root and need >= $MIN_FREE_GB"
else free=$(L exec "$NAME" "df -BG --output=avail /root | tail -n 1" 2> /dev/null | tail -n 1 | tr -dc 0-9); fi
[ "${free:-0}" -ge "$MIN_FREE_GB" ] || drop "only ${free:-?} GB free on /root (need $MIN_FREE_GB)"
L scp "$NAME" pod/dist/fak.tgz /root/fak.tgz >> "$OUTD/launch.log" 2>&1 || drop "upload failed"
start || drop "start failed"
[ "$DRY" = 1 ] || say "started"

pull() {  # into .in first: the last good copy is replaced only by a file that arrived whole
  local inc="$OUTD/.in" f
  rm -rf "$inc"; mkdir -p "$inc"
  L scp "$NAME" /root/out/pod.log "$inc/" -d > /dev/null 2>&1 && [ -s "$inc/pod.log" ] && mv -f "$inc/pod.log" "$OUTD/pod.log"
  L exec "$NAME" "tail -n 5 /root/out/run.log 2>/dev/null; tail -n 3 /root/out/launch.log" > "$inc/run-tail.txt" 2>&1 && mv -f "$inc/run-tail.txt" "$OUTD/run-tail.txt"
  for f in "$KEY-smoke-runs.tgz" "$KEY-main-runs.tgz" "$KEY-think-runs.tgz" logs.tgz EXIT; do
    L scp "$NAME" "/root/out/$f" "$inc/" -d > /dev/null 2>&1 || continue
    [ -s "$inc/$f" ] || continue
    case $f in *.tgz) gzip -t "$inc/$f" 2> /dev/null || continue ;; esac
    mv -f "$inc/$f" "$OUTD/$f"
  done
  rm -rf "$inc"
}
restart_prep() {  # a SIGKILLed run leaves its llama-server (port + VRAM) and the old script's packer loop behind (bracket patterns: pkill must not match this command's own text)
  L exec "$NAME" "pkill -x llama-server; pkill -f 'firstaid_pod[.]sh'; pkill -f 'firstaid[.]tools[.]salvage'; sleep 5; true" > /dev/null 2>&1
}

if [ "$DRY" = 1 ]; then
  say "(dry) then every ${PULL_EVERY}s, and every 60 s once the worker's timeout has passed, one pull:"
  pull
  say "(dry) by the job's EXIT code: 0 -> pull again, check every selected bundle is here, remove the pod; 2 3 5 6 7 124 -> pull, remove the pod; anything else -> up to $MAX_RESTARTS restarts (needs $MIN_WORK_MIN+ min of budget left), then pull and remove"
  restart_prep; start
  drop "(dry) end of the job" 0
fi

# ---- pull loop -----------------------------------------------------------------------------------------------------
gone=0; restarts=0
while :; do
  left=$(( WEND - $(date +%s) )); w=$PULL_EVERY
  if [ "$left" -le 0 ]; then w=60; elif [ "$left" -lt "$w" ]; then w=$(( left + 30 )); fi   # wake right after the worker's own timeout
  sleep "$w"
  if ! L exec "$NAME" true > /dev/null 2>&1; then
    [ "$gone" -gt 0 ] || gone=$(date +%s)
    say "pod unreachable for $(( ($(date +%s) - gone) / 60 )) min"
    [ $(( $(date +%s) - gone )) -ge 3600 ] && { say "pod gone (budget stop?) or the network is down; last pulls kept, pod not removed by me (check lium ps)"; exit 3; }
    continue
  fi
  gone=0; rm -f "$OUTD/EXIT"; pull
  [ -f "$OUTD/EXIT" ] || continue
  sleep 20; pull   # logs.tgz is written just before the wrapper's EXIT: the first pull can miss it
  rc=$(tr -dc 0-9 < "$OUTD/EXIT"); rc=${rc:-1}
  if [ "$rc" = 0 ]; then
    for try in 1 2 3 4 5; do   # the pod goes only when every selected bundle is here
      missing=""   # the local copy must match the pod's final bundle byte count (a pilot or 15-min partial is not enough)
      for p in ${PH//,/ }; do
        rs=$(L exec "$NAME" "stat -c %s /root/out/$KEY-$p-runs.tgz 2>/dev/null" 2>/dev/null | grep -E '^[0-9]+$' | tail -n 1)
        ls=$(stat -c %s "$OUTD/$KEY-$p-runs.tgz" 2>/dev/null)
        [ -n "$rs" ] && [ "$rs" = "$ls" ] || missing+=" $p"
      done
      [ -z "$missing" ] && break
      say "job ok but no bundle for:$missing (pull $try of 5)"; sleep 30; pull
    done
    [ -z "$missing" ] || { say "job ok, bundles missing:$missing; pod KEPT (budget stop armed): pull /root/out/$KEY-<phase>-runs.tgz by hand, then lium rm $NAME --name-only -y"; exit 4; }
    drop "job exit 0, bundles pulled" 0
  fi
  cp "$OUTD/logs.tgz" "$OUTD/logs-fail$restarts.tgz" 2> /dev/null
  case $rc in 2|3|5|6|7|124) drop "job exit $rc (not retryable: config, sha, disk, download, smoke or time stop); last bundles pulled" "$rc" ;; esac
  [ "$restarts" -lt "$MAX_RESTARTS" ] || drop "job exit $rc after $restarts restarts" "$rc"
  restarts=$((restarts + 1)); say "job exit $rc: restart $restarts of $MAX_RESTARTS with the current bundle (--resume)"
  restart_prep
  start || drop "job exit $rc and no budget left for a restart" "$rc"
done
