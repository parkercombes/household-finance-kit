# CLAUDE.md

@AGENTS.md

Treat Tiller workbooks as read-only. `hooks/tiller_guard.py` is the Claude Code PreToolUse hook that blocks writes to them, and `src/hfk/templates/tiller_guard` is the copy installed into private instances.
