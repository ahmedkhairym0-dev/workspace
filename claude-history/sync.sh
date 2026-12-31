#!/bin/bash
# Moves Claude Code skills and this project's sessions, memory and plans between PCs.
#
#   claude-history/sync.sh save      copy from ~/.claude into this folder
#   claude-history/sync.sh restore   copy from this folder into ~/.claude
#
# Restore never overwrites a local file, except a session that is longer in this folder.
# Sessions are listed by project path, so keep the project at the same path on each PC if possible.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
root=$(dirname "$here")
claude="$HOME/.claude"
project="$claude/projects/$(echo "$root" | sed 's/[^A-Za-z0-9]/-/g')"

# Sessions only grow, so the longer copy is the newer one.
copy_sessions() {
	local file target
	for file in "$1"/*.jsonl; do
		target="$2/$(basename "$file")"
		if [ ! -e "$target" ] || [ "$(stat -c %s "$file")" -gt "$(stat -c %s "$target")" ]; then
			cp -p "$file" "$target"
		fi
	done
}

case "${1:-}" in
save)
	mkdir -p "$here/skills" "$here/sessions" "$here/plans"
	# .trash is deleted skills, synced comes with the claude.ai account, hyperframes-docs is 129 MB of public docs
	rsync -a --exclude=/.trash --exclude=/synced --exclude=/hyperframes-docs --exclude=__pycache__ "$claude/skills/" "$here/skills/"
	copy_sessions "$project" "$here/sessions"
	rsync -a --exclude='/*.jsonl' "$project/" "$here/sessions/"
	rsync -a "$claude/plans/" "$here/plans/"
	;;
restore)
	mkdir -p "$claude/skills" "$claude/plans" "$project"
	rsync -a --ignore-existing "$here/skills/" "$claude/skills/"
	copy_sessions "$here/sessions" "$project"
	rsync -a --ignore-existing --exclude='/*.jsonl' "$here/sessions/" "$project/"
	rsync -a --ignore-existing "$here/plans/" "$claude/plans/"
	;;
*)
	echo "usage: $0 save|restore" >&2
	exit 1
	;;
esac
