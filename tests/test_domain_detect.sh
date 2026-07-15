#!/usr/bin/env bash
# Tests for domain-detect.sh — exercises every branch.
# Inverse trigger vs nojira: domain is opt-in, so the notice fires when .domain/
# is PRESENT (repo is under domain discipline) and stays silent otherwise.
set -u

SCRIPT="$(cd "$(dirname "$0")" && pwd)/../plugins/domain-discipline/scripts/domain-detect.sh"
pass=0
fail=0
fail_msgs=""

assert_empty() { # desc, output
  if [ -z "$2" ]; then
    pass=$((pass + 1))
  else
    fail=$((fail + 1))
    fail_msgs="$fail_msgs
[FAIL] $1: expected empty output, got: $2"
  fi
}

assert_contains() { # desc, output, needle
  case "$2" in
    *"$3"*) pass=$((pass + 1)) ;;
    *)
      fail=$((fail + 1))
      fail_msgs="$fail_msgs
[FAIL] $1: expected output to contain '$3', got: $2"
      ;;
  esac
}

# 1) No .domain/ (git repo) -> silent.
d=$(mktemp -d)
(cd "$d" && git init -q)
out=$(cd "$d" && "$SCRIPT")
assert_empty "git repo without .domain is silent" "$out"
rm -rf "$d"

# 2) No .domain/ (non-git dir) -> silent.
d=$(mktemp -d)
out=$(cd "$d" && "$SCRIPT")
assert_empty "non-git dir without .domain is silent" "$out"
rm -rf "$d"

# 3) .domain/ present (git repo) -> emits domain notice.
d=$(mktemp -d)
(cd "$d" && git init -q && mkdir .domain)
out=$(cd "$d" && "$SCRIPT")
assert_contains "present .domain emits notice" "$out" "[domain]"
rm -rf "$d"

# 4) .domain/ present (non-git dir) -> emits notice (works outside git via cwd fallback).
d=$(mktemp -d)
(cd "$d" && mkdir .domain)
out=$(cd "$d" && "$SCRIPT")
assert_contains "non-git .domain emits notice" "$out" "[domain]"
rm -rf "$d"

# 5) .domain/ + .domain-skip sentinel -> silent.
d=$(mktemp -d)
(cd "$d" && git init -q && mkdir .domain && touch .domain-skip)
out=$(cd "$d" && "$SCRIPT")
assert_empty ".domain-skip sentinel is silent" "$out"
rm -rf "$d"

# 6) .domain/ + repo root listed in skip-paths file -> silent.
d=$(mktemp -d)
(cd "$d" && git init -q && mkdir .domain)
root=$(cd "$d" && git rev-parse --show-toplevel)
sl=$(mktemp)
printf '%s\n' "$root" >"$sl"
out=$(cd "$d" && DOMAIN_SKIP_PATHS="$sl" "$SCRIPT")
assert_empty "path in skip-list is silent" "$out"
rm -rf "$d"
rm -f "$sl"

printf 'PASS=%d FAIL=%d\n' "$pass" "$fail"
if [ "$fail" -ne 0 ]; then
  printf '%b\n' "$fail_msgs"
  exit 1
fi
