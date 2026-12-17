#!/usr/bin/env bash
# Read the heap flags off the running NiFi JVM's command line.
#
# heap-assert.yaml checks that the operator wrote them into bootstrap.conf. That passes just as well
# when the JVM never reads that file. The image has no jcmd, so the command line is as close to the
# JVM as a shell gets.
#
# Runs on the host: only the read has to happen inside the pod, so there is nothing to copy in.
set -euo pipefail

NAMESPACE="$1"

# pod:expected_heap_mib pairs, passed in by the scenario from `consts.rolegroups`.
TARGETS=("${@:2}")
if [ ${#TARGETS[@]} -eq 0 ]; then
  echo "[FAIL] no targets given, expected pod:heap_mib pairs after the namespace"
  exit 1
fi

for target in "${TARGETS[@]}"; do
  pod="${target%%:*}"
  expected="${target##*:}"

  # One argument per line, from the process whose main class is NiFi's.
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
