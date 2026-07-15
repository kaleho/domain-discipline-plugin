#!/usr/bin/env bash
# Tests for install-codex.sh — symlinks the plugin's skills into ~/.codex/skills
# so Codex (which reads the open Agent-Skills standard) picks up the same SKILL.md files.
set -u

SCRIPT="$(cd "$(dirname "$0")" && pwd)/../plugins/domain-discipline/scripts/install-codex.sh"
pass=0
fail=0
msgs=""
ok()  { pass=$((pass + 1)); }
bad() { fail=$((fail + 1)); msgs="$msgs
[FAIL] $1"; }

# 1) Fresh temp HOME -> both skills symlinked under ~/.codex/skills.
H=$(mktemp -d)
HOME="$H" bash "$SCRIPT" >/dev/null 2>&1
[ -L "$H/.codex/skills/domain" ]          && ok || bad "domain skill not symlinked"
[ -L "$H/.codex/skills/domain-onboard" ]  && ok || bad "domain-onboard skill not symlinked"
# Symlink resolves to a real skill dir (contains SKILL.md).
[ -f "$H/.codex/skills/domain/SKILL.md" ] && ok || bad "domain symlink target missing SKILL.md"

# 2) Idempotent re-run: exits 0 and links still valid.
if HOME="$H" bash "$SCRIPT" >/dev/null 2>&1; then ok; else bad "re-run exited nonzero"; fi
[ -L "$H/.codex/skills/domain" ]          && ok || bad "domain skill lost after re-run"
rm -rf "$H"

printf 'PASS=%d FAIL=%d\n' "$pass" "$fail"
if [ "$fail" -ne 0 ]; then printf '%b\n' "$msgs"; exit 1; fi
