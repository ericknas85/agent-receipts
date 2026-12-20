from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import __version__
from .core import (
    CONFIG_NAME,
    STATE_DIR,
    capture_command,
    check,
    default_config,
    git_root,
    hook_response,
    load_config,
    read_ledger,
)


def print_verdict(verdict, as_json: bool = False) -> None:
    if as_json:
        print(json.dumps(verdict.to_dict(), indent=2))
        return
    icon = "VERIFIED" if verdict.ok else "BLOCKED"
    print(f"agent-receipts: {icon} ({verdict.status})")
    print(f"changed files: {len(verdict.changed_files)}")
    for path in verdict.changed_files:
        print(f"  - {path}")
    if verdict.latest_receipt:
        receipt = verdict.latest_receipt
        print(
            f"latest receipt: {receipt.get('label')} exit={receipt.get('exit_code')} "
            f"hash={str(receipt.get('receipt_hash'))[:12]}"
        )
    for reason in verdict.reasons:
        print(f"reason: {reason}")


def detect_verify(root: Path) -> list[list[str]]:
    candidates: list[list[str]] = []
    if (root / "package.json").exists():
        try:
            package = json.loads((root / "package.json").read_text(encoding="utf-8"))
            scripts = package.get("scripts", {})
            for name in ("test", "typecheck", "lint", "build"):
                if name in scripts:
                    candidates.append(["npm", "run", name])
        except Exception:
            pass
    if (root / "pyproject.toml").exists() or (root / "tests").exists():
        candidates.append([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"])
    if (root / "go.mod").exists():
        candidates.append(["go", "test", "./..."])
    if (root / "Cargo.toml").exists():
        candidates.append(["cargo", "test"])
    return candidates


def command_init(args: argparse.Namespace) -> int:
    root = git_root(Path(args.path))
    config_path = root / CONFIG_NAME
    if config_path.exists() and not args.force:
        print(f"{CONFIG_NAME} already exists. Use --force to replace it.")
        return 1
    config = default_config()
    config["verify"] = detect_verify(root)
    config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    gitignore = root / ".gitignore"
    line = f"{STATE_DIR}/"
    existing = gitignore.read_text(encoding="utf-8") if gitignore.exists() else ""
    if line not in existing.splitlines():
        gitignore.write_text(existing.rstrip() + ("\n" if existing else "") + line + "\n", encoding="utf-8")
    print(f"Created {CONFIG_NAME}")
    if config["verify"]:
        print("Detected verification commands:")
        for command in config["verify"]:
            print("  " + " ".join(command))
    else:
        print("No verification command detected. Add one to the verify list.")
    print("Next: agent-receipts verify")
    return 0


def command_run(args: argparse.Namespace) -> int:
    root = git_root(Path(args.path))
    command = args.command
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        print("Missing command. Example: agent-receipts run --label tests -- python -m unittest", file=sys.stderr)
        return 2
    receipt = capture_command(root, args.label, command, timeout=args.timeout)
    print(receipt["output_tail"], end="" if receipt["output_tail"].endswith("\n") else "\n")
    status = "PASS" if receipt["passed"] else "FAIL"
    print(f"agent-receipts: {status} receipt={receipt['receipt_hash'][:12]} exit={receipt['exit_code']}")
    return int(receipt["exit_code"])


def command_verify(args: argparse.Namespace) -> int:
    root = git_root(Path(args.path))
    config = load_config(root)
    commands = config.get("verify", [])
    if not commands:
        print("No verify commands configured. Run agent-receipts init or edit .agent-receipts.json.", file=sys.stderr)
        return 2
    for index, command in enumerate(commands, start=1):
        label = " ".join(command)
        print(f"[{index}/{len(commands)}] {label}")
        receipt = capture_command(root, label, [str(part) for part in command], timeout=args.timeout)
        if receipt["output_tail"]:
            print(receipt["output_tail"], end="" if receipt["output_tail"].endswith("\n") else "\n")
        if not receipt["passed"]:
            print(f"agent-receipts: FAIL receipt={receipt['receipt_hash'][:12]}")
            return int(receipt["exit_code"] or 1)
    verdict = check(root)
    print_verdict(verdict, args.json)
    return 0 if verdict.ok else 2


def command_check(args: argparse.Namespace) -> int:
    root = git_root(Path(args.path))
    verdict = check(root)
    print_verdict(verdict, args.json)
    return 0 if verdict.ok else 2


def command_hook(args: argparse.Namespace) -> int:
    payload: dict = {}
    if not sys.stdin.isatty():
        raw = sys.stdin.read()
        if raw.strip():
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                payload = {}
    if payload.get("stop_hook_active"):
        print("{}")
        return 0
    cwd = payload.get("cwd") or args.path
    root = git_root(Path(str(cwd)))
    verdict = check(root)
    code, output = hook_response(args.agent, verdict)
    stream = sys.stderr if code == 2 else sys.stdout
    print(output, file=stream)
    return code


def command_report(args: argparse.Namespace) -> int:
    root = git_root(Path(args.path))
    rows = read_ledger(root)
    verdict = check(root)
    if args.format == "json":
        print(json.dumps({"verdict": verdict.to_dict(), "receipts": rows}, indent=2))
        return 0
    print("# Agent Receipts report")
    print()
    print(f"Status: **{'VERIFIED' if verdict.ok else 'BLOCKED'}**")
    print(f"Changed files: {len(verdict.changed_files)}")
    print()
    print("| Receipt | Label | Exit | Duration | Hash |")
    print("|---:|---|---:|---:|---|")
    for index, row in enumerate(rows, start=1):
        print(
            f"| {index} | {row.get('label')} | {row.get('exit_code')} | "
            f"{row.get('duration_seconds')}s | `{str(row.get('receipt_hash'))[:12]}` |"
        )
    if verdict.reasons:
        print()
        print("## Blocking reasons")
        for reason in verdict.reasons:
            print(f"- {reason}")
    return 0


def command_doctor(args: argparse.Namespace) -> int:
    root = git_root(Path(args.path))
    print(f"agent-receipts {__version__}")
    print(f"root: {root}")
    print(f"python: {sys.version.split()[0]}")
    print(f"git: {shutil.which('git') or 'missing'}")
    print(f"config: {'found' if (root / CONFIG_NAME).exists() else 'missing'}")
    config = load_config(root)
    print(f"verify commands: {len(config.get('verify', []))}")
    print(f"receipts: {len(read_ledger(root))}")
    return 0


def command_demo(args: argparse.Namespace) -> int:
    with tempfile.TemporaryDirectory(prefix="agent-receipts-demo-") as temp:
        root = Path(temp)
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        subprocess.run(["git", "config", "user.email", "demo@example.com"], cwd=root, check=True)
        subprocess.run(["git", "config", "user.name", "Demo"], cwd=root, check=True)
        (root / "app.py").write_text("def total(items):\n    return sum(items)\n", encoding="utf-8")
        (root / "test_app.py").write_text(
            "import unittest\nfrom app import total\n\nclass TestTotal(unittest.TestCase):\n    def test_total(self):\n        self.assertEqual(total([1, 2]), 3)\n",
            encoding="utf-8",
        )
        subprocess.run(["git", "add", "."], cwd=root, check=True)
        subprocess.run(["git", "commit", "-qm", "demo"], cwd=root, check=True)
        (root / "app.py").write_text("def total(items):\n    return sum(items) + 0\n", encoding="utf-8")
        print("Agent: All done. Tests pass.")
        verdict = check(root)
        print_verdict(verdict)
        print()
        print("Running the proof the agent skipped...")
        receipt = capture_command(
            root, "unit tests", [sys.executable, "-m", "unittest", "-v"]
        )
        print(receipt["output_tail"])
        verdict = check(root)
        print_verdict(verdict)
        return 0 if verdict.ok else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-receipts",
        description="Your agent said done. Show receipts.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command_name", required=True)

    init = sub.add_parser("init", help="detect verification commands and create config")
    init.add_argument("--path", default=".")
    init.add_argument("--force", action="store_true")
    init.set_defaults(func=command_init)

    run = sub.add_parser("run", help="run a command and record a tamper-evident receipt")
    run.add_argument("--path", default=".")
    run.add_argument("--label", default="verification")
    run.add_argument("--timeout", type=int, default=1800)
    run.add_argument("command", nargs=argparse.REMAINDER)
    run.set_defaults(func=command_run)

    verify = sub.add_parser("verify", help="run every configured verification command")
    verify.add_argument("--path", default=".")
    verify.add_argument("--timeout", type=int, default=1800)
    verify.add_argument("--json", action="store_true")
    verify.set_defaults(func=command_verify)

    check_parser = sub.add_parser("check", help="check whether completion is backed by fresh proof")
    check_parser.add_argument("--path", default=".")
    check_parser.add_argument("--json", action="store_true")
    check_parser.set_defaults(func=command_check)

    hook = sub.add_parser("hook-stop", help="Stop hook adapter for coding agents")
    hook.add_argument("--path", default=".")
    hook.add_argument(
        "--agent",
        choices=["claude", "codex", "cursor", "antigravity", "copilot", "generic"],
        default="generic",
    )
    hook.set_defaults(func=command_hook)

    report = sub.add_parser("report", help="print a Markdown or JSON receipt report")
    report.add_argument("--path", default=".")
    report.add_argument("--format", choices=["markdown", "json"], default="markdown")
    report.set_defaults(func=command_report)

    doctor = sub.add_parser("doctor", help="inspect local setup")
    doctor.add_argument("--path", default=".")
    doctor.set_defaults(func=command_doctor)

    demo = sub.add_parser("demo", help="run a self-contained false-done demo")
    demo.set_defaults(func=command_demo)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
