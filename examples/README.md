# Hook examples

Hook contracts change between agent versions. Copy the example for your tool, test it in a disposable repository, and keep the agent loop cap enabled.

- `claude-code-settings.json`: merge into project `.claude/settings.json`.
- `codex-hooks.json`: merge into `.codex/hooks.json`.
- `cursor-hooks.json`: merge into `.cursor/hooks.json`.
- `antigravity-hooks.json`: merge into `.agents/hooks.json`.

The adapter respects `stop_hook_active` when the payload provides it, so a blocked turn does not trap the session forever.
