#!/usr/bin/env bash
#   check_heap.sh <namespace> <pod>:<expected heap MiB>...
#
# Reads -Xmx and -Xms off the running JVM's command line. heap-assert.yaml checks bootstrap.conf,
# which passes just as well when the JVM never reads that file. The image has no jcmd.
set -euo pipefail

NAMESPACE="$1"

TARGETS=("${@:2}")
if [ ${#TARGETS[@]} -eq 0 ]; then
  echo "[FAIL] no targets given, expected pod:heap_mib pairs after the namespace"
  exit 1
fi

for target in "${TARGETS[@]}"; do
  pod="${target%%:*}"
  expected="${target##*:}"

  # One argument per line, from `org.apache.nifi.NiFi`.
  # shellcheck disable=SC2016 # expanded by the shell in the container
  args=$(kubectl exec -n "$NAMESPACE" "$pod" -c nifi -- sh -c '
    for cmdline in /proc/[0-9]*/cmdline; do
      if tr "\0" "\n" < "$cmdline" | grep -qx org.apache.nifi.NiFi; then
        tr "\0" "\n" < "$cmdline"
      fi
    done')
  if [ -z "$args" ]; then
    echo "[FAIL] $pod: no process runs org.apache.nifi.NiFi"
    exit 1
  fi

  for flag in "-Xmx${expected}m" "-Xms${expected}m"; do
    if ! grep -qx -- "$flag" <<< "$args"; then
      echo "[FAIL] $pod: the NiFi JVM runs without $flag; its heap flags are: $(grep -- '^-Xm[sx]' <<< "$args" | paste -sd' ' -)"
      exit 1
    fi
  done

  echo "[OK] $pod: the NiFi JVM runs with -Xmx${expected}m -Xms${expected}m"
done
