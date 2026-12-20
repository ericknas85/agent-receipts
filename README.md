# Agent Receipts

[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776ab.svg)](https://www.python.org/)
[![Zero dependencies](https://img.shields.io/badge/Dependencies-Zero-22c55e.svg)](#quick-start)
[![CI](https://img.shields.io/badge/CI-Ubuntu%20%7C%20Windows%20%7C%20macOS-22c55e.svg)](.github/workflows/validate.yml)

**[Português (Brasil)](README.pt-BR.md)**

## Your agent said done. Show receipts.

Coding agents are optimistic summarizers. They edit three files, run one test, forget the fourth file and report success. From the outside, a real pass and an invented pass look identical.

Agent Receipts turns completion into evidence:

- A verification command must pass **after the latest edit**.
- The receipt is bound to a fingerprint of the current worktree.
- Editing anything after the pass makes the receipt stale.
- Deleting tests or reducing assertions blocks completion.
- Receipts form a local hash chain, so quiet edits to history are detectable.
- Stop hooks can send Claude Code, Codex, Cursor, Antigravity or Copilot back to work with one precise reason.

Zero runtime dependencies. Local first. No account, no telemetry, no model in the loop.

<p align="center">
  <img src="assets/demo.gif" alt="Agent claims done, Agent Receipts blocks, verification runs, completion is verified" width="900" />
</p>

## Quick start

From the project you want to protect:

```bash
pipx install agent-receipts
agent-receipts init
agent-receipts verify
agent-receipts check
```

No package index yet? Install directly from GitHub:

```bash
pipx install git+https://github.com/ericknas85/agent-receipts.git
```

Or run the self-contained demo without touching your project:

```bash
agent-receipts demo
```

Expected shape:

```text
Agent: All done. Tests pass.
agent-receipts: BLOCKED (blocked)
reason: files changed but no verification receipt exists

Running the proof the agent skipped...
agent-receipts: VERIFIED (verified)
```

## How it works

`agent-receipts init` detects common verification commands and writes `.agent-receipts.json`:

```json
{
  "verify": [
    ["python", "-m", "unittest", "discover", "-s", "tests", "-v"]
  ],
  "max_age_minutes": 120,
  "require_receipt": true
}
```

`agent-receipts verify` runs every configured command through the receipt capture path. Each receipt records:

- label and command, with common secret patterns redacted
- exit code and duration
- worktree fingerprint before and after
- changed file names
- SHA-256 of the full output and a redacted output tail
- previous receipt hash and its own receipt hash

`agent-receipts check` answers one question: is the current worktree backed by a fresh passing receipt?

It blocks when:

1. Files changed and no receipt exists.
2. The latest receipt failed.
3. Files changed after the latest passing receipt.
4. The receipt is older than the configured limit.
5. A test file was deleted.
6. Assertions were removed faster than they were added.
7. The local ledger hash chain was tampered with.

A clean tree passes without ceremony. Conversation-only turns stay out of the way.

## Capture any proof

Tests are only one kind of receipt. Capture builds, type checks, catalog audits, read-only API checks, spreadsheet reconciliation or a local smoke test:

```bash
agent-receipts run --label "unit tests" -- python -m unittest discover -s tests -v
agent-receipts run --label "catalog audit" -- python scripts/audit_catalog.py --read-only
agent-receipts run --label "build" -- npm run build
```

The capture command returns the wrapped command's exit code, so a failing check cannot be dressed up as success.

## Stop hooks

The hook adapter reads the agent payload from stdin and returns the dialect each tool expects.

```bash
agent-receipts hook-stop --agent claude
agent-receipts hook-stop --agent codex
agent-receipts hook-stop --agent cursor
agent-receipts hook-stop --agent antigravity
agent-receipts hook-stop --agent copilot
```

Example Claude Code project settings:

```json
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "agent-receipts hook-stop --agent claude"
          }
        ]
      }
    ]
  }
}
```

Hook contracts change between agent versions. Treat the adapter as a starting point, test it in a disposable repository first, and keep the agent's own loop cap enabled. `stop_hook_active` is respected so the gate does not trap a session forever.

## Reports

```bash
agent-receipts report
agent-receipts report --format json
agent-receipts doctor
```

Reports are designed for pull requests, handoffs and client delivery notes: status, changed files, receipt labels, exit codes, durations and short hashes.

## Agent skill

Install the companion skill so the agent knows the rule before the hook has to enforce it:

```bash
npx skills add ericknas85/agent-receipts --skill agent-receipts
```

The skill is intentionally small: verify after the final edit, do not weaken tests, report command, exit code and receipt hash, and name anything still unverified.

## Honest limits

- A receipt proves a command ran against a fingerprinted worktree and returned an exit code. It does not prove the command was meaningful.
- A verify command containing only `exit 0` passes the gate and proves nothing. Put real tests, builds or read-only business checks in config.
- Assertion reduction is a heuristic. Legitimate refactors can trigger it. Review the reason instead of bypassing silently.
- The ledger is tamper-evident, not tamper-proof. Someone with local write access can delete the whole ledger. Commit reports or publish hashes when stronger evidence matters.
- Business evidence depends on the command you capture. API acceptance is not delivery, scheduling is not publication and a screenshot is not reconciliation.

## Why another done gate?

Existing tools focus mostly on code tests inside one agent. Agent Receipts is built for the wider work agents now claim to finish: code, Shopify catalogs, WhatsApp operations, Make and Zapier automations, spreadsheets, campaigns and client handoffs.

The rule travels across tools. The evidence stays local. The final message has to name its proof.

## Development

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python -m agent_receipts demo
```

## License

MIT. Built by [Erick Nascimento](https://ericknascimento.com), São Paulo, Brazil.
