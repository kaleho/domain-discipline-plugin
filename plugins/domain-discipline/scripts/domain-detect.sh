#!/usr/bin/env bash
# domain-detect.sh — SessionStart hook.
# Emits a one-line reminder (to stdout, which Claude Code adds to session context)
# when the current project is under domain discipline (has a .domain/ directory)
# and is not opted out. Stays silent everywhere else. Never runs domain tooling
# itself; it only reminds — the behavioral requirement lives in the user CLAUDE.md
# "Domain Knowledge Discipline" directive.
#
# Opt-in is by directory presence: .domain/ exists -> active (inverse of nojira,
# which nags repos that LACK .nojira/). Opt-out escape hatches mirror nojira:
# a .domain-skip file at the root, or the root path in ~/.claude/domain-skip-paths.

root="$(git rev-parse --show-toplevel 2>/dev/null || true)"
[ -n "$root" ] || root="$PWD"                       # non-git project -> use cwd
[ -d "$root/.domain" ] || exit 0                     # not under domain discipline -> silent
[ -e "$root/.domain-skip" ] && exit 0                # per-repo opt-out -> silent

skip_list="${DOMAIN_SKIP_PATHS:-$HOME/.claude/domain-skip-paths}"
if [ -f "$skip_list" ] && grep -Fxq "$root" "$skip_list"; then exit 0; fi  # global opt-out

cat <<EOF
[domain] This project ($root) is under domain discipline (.domain/ present). Per the user's
global directive, before planning any NEW capability, feature, endpoint, or entity run the
Pre-Build Duplication Check: (1) domain-tools query
--project-root "$root" --keywords "<terms>" [--entity <Entity>], AND (2) grep the codebase for
an existing implementation — surface any overlap BEFORE proposing a plan. Rule-consistency is
not license to build a duplicate. Silence this notice with a .domain-skip file at the project
root, or by adding this path to ~/.claude/domain-skip-paths.
EOF
