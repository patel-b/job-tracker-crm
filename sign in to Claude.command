#!/bin/bash
# One-time setup for Quick Log (Mac & Linux): signs Claude Code in with your Claude subscription.
cd "$(dirname "$0")" || exit 1
PY=".venv/bin/python"; [ -x "$PY" ] || PY="$(command -v python3)"
CLAUDE="$("$PY" -c 'import quick_update as q; print(q.find_claude() or "")' 2>/dev/null)"
if [ -z "$CLAUDE" ]; then
  echo "Claude Code isn't installed yet. See 'Set up Quick Log' in the README, then run this again."
  read -r -p "Press Enter to close."; exit 1
fi
unset ANTHROPIC_API_KEY ANTHROPIC_AUTH_TOKEN
echo
echo "  Signing Claude Code in with your Claude subscription (one time only)."
echo "  1. Pick a colour theme (Enter is fine)."
echo "  2. When asked how to log in, choose your Claude account (subscription)."
echo "  3. Approve it in the browser window that opens."
echo "  4. When you see the Claude prompt, type  /exit  and press Enter."
echo
"$CLAUDE" /login
echo; echo "Checking..."
(cd "${TMPDIR:-/tmp}" && "$CLAUDE" -p "Reply with just: ok" --model haiku 2>&1 | head -3)
read -r -p "Done. Press Enter to close."
