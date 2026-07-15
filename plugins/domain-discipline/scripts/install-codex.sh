#!/usr/bin/env bash
# install-codex.sh — make this plugin's skills available to OpenAI Codex.
#
# Codex reads the open Agent-Skills standard (SKILL.md) from ~/.codex/skills/<name>.
# This symlinks each skill directory bundled in the plugin into that location, so the
# SAME SKILL.md files serve both Claude Code (via the plugin) and Codex. The domain-tools
# CLI is invoked as a bare command in both, so no per-tool wiring is needed beyond PATH.
#
# Idempotent: re-running refreshes the symlinks. Non-destructive to unrelated skills.
set -eu

SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
SKILLS_SRC="$SCRIPT_DIR/../skills"
CODEX_SKILLS="${HOME}/.codex/skills"

mkdir -p "$CODEX_SKILLS"

for skill in "$SKILLS_SRC"/*/; do
  [ -d "$skill" ] || continue
  name="$(basename "$skill")"
  target="$CODEX_SKILLS/$name"
  # Replace any existing link/dir for an idempotent refresh.
  rm -rf "$target"
  ln -s "$(readlink -f "$skill")" "$target"
  echo "[domain] linked skill '$name' -> $target"
done

if ! command -v domain-tools >/dev/null 2>&1; then
  echo "[domain] WARNING: 'domain-tools' is not on PATH. Install it with:" >&2
  echo "           uv tool install domain-discipline   # or: pip install domain-discipline" >&2
fi

echo "[domain] Codex skills installed under $CODEX_SKILLS"
echo "[domain] To put a repo under domain discipline, run the domain-onboard skill in it"
echo "         (adds .domain/ + the discipline block to AGENTS.md)."
