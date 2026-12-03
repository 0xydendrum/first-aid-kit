#!/usr/bin/env bash
# Phase 2: one family on ONE named secure node (lium job run has no tier flag and spot 3090s sit at the secure price,
# so the node is picked by name from `lium ls --tier secure`). Rents it with a budget stop, uploads pod/dist/fak.tgz,
# starts quick (smoke) then full detached, pulls logs + result bundles every 15 min, removes the pod when the job
# writes /root/out/EXIT with 0. A failed job gets the current bundle and a --resume restart of the full run (3 times
# at most) before the pod goes. A budget stop deletes the pod without a copy: the last 15-min pull is what survives.
#   bash pod/phase2_launch.sh <family> <node huid> <budget USD>
#   ATTACH=1 bash pod/phase2_launch.sh <family>               watch a pod fak2-<family> that is already running
#   SEED=runs.tgz bash pod/phase2_launch.sh <family> <node> <budget>   new pod continuing a run: SEED (a pulled
#        <family>-full-runs.tgz) is unpacked into the repo first and the quick run is skipped
# Results: runs/phase2/<family>/ (pod.log, run-tail.txt, <family>-quick-runs.tgz, <family>-full-runs.tgz, logs.tgz)
set -uo pipefail
FAM=${1:?family}; NODE=${2:-}; BUDGET=${3:-}
cd "$(dirname "$0")/.."
OUTD=runs/phase2/$FAM; NAME=fak2-$FAM; mkdir -p "$OUTD"
say() { echo "[$(date '+%I:%M %p')] $FAM: $*" | tee -a "$OUTD/launch.log"; }
[ -s pod/dist/fak.tgz ] || { say "no pod/dist/fak.tgz"; exit 1; }
P="--parallel dense=16:65536"
FULL="cd /root/fak && tar xzf /root/fak.tgz && bash pod/firstaid_pod.sh $FAM full $P"
start() {  # job: detached, EXIT written last (logs.tgz just before it)
  lium exec "$NAME" "rm -f /root/out/EXIT" > /dev/null 2>&1
  lium exec "$NAME" -d --log /root/out/launch.log "( $1 ); echo \$? > /root/out/EXIT.tmp; nvidia-smi > /root/out/nvidia-smi.txt 2>&1; cd /root/out && tar czf logs.tgz *.log *.txt 2>/dev/null; mv EXIT.tmp EXIT" >> "$OUTD/launch.log" 2>&1
}

if [ -z "${ATTACH:-}" ]; then
  [ -n "$NODE" ] && [ -n "$BUDGET" ] || { say "need <node> <budget>"; exit 1; }
  say "rent $NODE (budget \$$BUDGET)"
  lium up "$NODE" -c 1 --budget "$BUDGET" --name "$NAME" --no-ssh -y --json > "$OUTD/up.json" 2>&1 || { say "rent failed: $(tail -c 300 "$OUTD/up.json")"; exit 1; }
  lium exec "$NAME" "mkdir -p /root/out /root/fak" > /dev/null 2>&1
  # the node's listed disk is not the pod's: one 3090 pod got a 30 GB /root (2026-11-28); 4 GGUFs + build need ~40 GB
  free=$(lium exec "$NAME" "df -BG --output=avail /root | tail -n 1" 2>/dev/null | tail -n 1 | tr -dc 0-9)
  [ "${free:-0}" -ge 45 ] || { say "only ${free:-?} GB free on /root; removing the pod"; lium rm "$NAME" --name-only -y; exit 1; }
  lium scp "$NAME" pod/dist/fak.tgz /root/fak.tgz >> "$OUTD/launch.log" 2>&1 || { say "upload failed"; lium rm "$NAME" --name-only -y; exit 1; }
  if [ -n "${SEED:-}" ]; then
    lium scp "$NAME" "$SEED" /root/seed.tgz >> "$OUTD/launch.log" 2>&1 || { say "seed upload failed"; lium rm "$NAME" --name-only -y; exit 1; }
    JOB="cd /root/fak && tar xzf /root/fak.tgz && tar xzf /root/seed.tgz && bash pod/firstaid_pod.sh $FAM full $P"
  else
    JOB="cd /root/fak && tar xzf /root/fak.tgz && bash pod/firstaid_pod.sh $FAM quick $P && bash pod/firstaid_pod.sh $FAM full $P"
  fi
  start "$JOB" || { say "start failed"; lium rm "$NAME" --name-only -y; exit 1; }
  say "started${SEED:+ (seeded from $SEED)}"
else
  say "attached to the running pod"
fi

pull() {
  lium scp "$NAME" /root/out/pod.log "$OUTD/" -d > /dev/null 2>&1
  lium exec "$NAME" "tail -n 5 /root/out/run.log 2>/dev/null; tail -n 3 /root/out/launch.log" > "$OUTD/run-tail.txt" 2>&1
  for f in "$FAM-quick-runs.tgz" "$FAM-full-runs.tgz" logs.tgz EXIT; do lium scp "$NAME" "/root/out/$f" "$OUTD/" -d > /dev/null 2>&1; done
}
miss=0; restarts=0
while :; do
  sleep 900
  if ! lium exec "$NAME" true > /dev/null 2>&1; then
    miss=$((miss + 1)); say "pod unreachable ($miss)"; [ "$miss" -ge 4 ] && { say "pod gone (budget stop?); last pull kept"; exit 3; }
    continue
  fi
  miss=0; rm -f "$OUTD/EXIT"; pull
  [ -f "$OUTD/EXIT" ] || continue
  pull   # logs.tgz is written just before EXIT, so the first pull can miss it
  rc=$(cat "$OUTD/EXIT")
  [ "$rc" = 0 ] && break
  cp "$OUTD/logs.tgz" "$OUTD/logs-fail$restarts.tgz" 2>/dev/null
  [ "$restarts" -ge 3 ] && { say "job exit $rc after $restarts restarts; keeping the pod for a look (budget stop still armed)"; exit 4; }
  restarts=$((restarts + 1)); say "job exit $rc: restart $restarts with the current bundle (--resume)"
  # a SIGKILLed run leaves its llama-server (port + VRAM) and the old script's 15-min packer loop behind
  # (bracket patterns: pkill must not match this command's own text)
  lium exec "$NAME" "pkill -x llama-server; pkill -f 'firstaid_pod[.]sh'; pkill -f 'firstaid[.]tools[.]salvage'; sleep 5; true" > /dev/null 2>&1
  lium scp "$NAME" pod/dist/fak.tgz /root/fak.tgz >> "$OUTD/launch.log" 2>&1; start "$FULL"
done
say "job exit 0; removing the pod"
lium rm "$NAME" --name-only -y >> "$OUTD/launch.log" 2>&1
