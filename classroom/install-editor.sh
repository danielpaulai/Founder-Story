#!/usr/bin/env bash
# Install or update the classroom editor from its public GitHub marketplace.
set -euo pipefail

if ! command -v claude >/dev/null; then
  echo "Install Claude Code, sign in, and open a new terminal before running this installer." >&2
  exit 1
fi
interpreter=""
for candidate in python3.12 python3 python; do
  if command -v "$candidate" >/dev/null && "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
    interpreter="$candidate"
    break
  fi
done
if [[ -z "$interpreter" ]]; then
  echo "Install Python 3.10 or later using the prerequisites in Student installation.html." >&2
  exit 1
fi

catalog="danielpaulai/Founder-Story"
id="founder-story-editor@founder-story"
if [[ "$(claude plugin install --help)" == *"--marketplace "* ]]; then
  claude plugin install founder-story-editor --marketplace "$catalog" --scope user
else
  claude plugin marketplace add "$catalog" --scope user
  claude plugin install "$id" --scope user
fi
claude plugin marketplace update founder-story
claude plugin update "$id" --scope user
record="$(claude plugin list --json | "$interpreter" -c '
import json,sys
item = next((p for p in json.load(sys.stdin) if p.get("id") == "founder-story-editor@founder-story" and p.get("enabled") and p.get("scope") == "user"), None)
if not item or not item.get("installPath"):
    sys.exit("Open /plugin in Claude Code and enable the Founder Story Editor GitHub installation.")
print(item["version"])
print(item["installPath"])')"
version="$(head -n 1 <<<"$record")"
plugin="$(tail -n 1 <<<"$record")"
"$interpreter" "$plugin/skills/founder-story-editor/scripts/setup_renderer.py"
printf 'Founder Story Editor %s  |  enabled from GitHub\n' "$version"
echo "Renderer ready  |  Open Practice footage in Claude Code."
