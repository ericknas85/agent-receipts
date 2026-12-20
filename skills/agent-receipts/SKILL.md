---
name: agent-receipts
description: Require fresh verification receipts before an AI agent claims work is done. Use after code, automation, catalog, campaign or operations changes, before final delivery, handoff, commit, publish or schedule.
---

# Agent Receipts

Your agent said done. Show receipts.

## Rule

Do not claim completion from memory, intent or a test run that happened before the latest edit.

## Workflow

1. Run `agent-receipts doctor` in the project root.
2. If config is missing, run `agent-receipts init` and review detected verification commands.
3. After the final edit, run `agent-receipts verify`.
4. If verification fails, fix the cause and run it again. Do not weaken or delete tests to pass.
5. Run `agent-receipts check` before the final message.
6. Report the exact command, exit code and receipt hash. If proof is missing, say what remains unverified.

## Business operations

For Shopify, WhatsApp, Make, Zapier or spreadsheet work, capture a read-only evidence command through `agent-receipts run --label "catalog audit" -- <command>`. A screenshot, intention or API acceptance alone is not proof of the final business state.
