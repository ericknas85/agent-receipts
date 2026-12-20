from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

CONFIG_NAME = ".agent-receipts.json"
STATE_DIR = ".agent-receipts"
LEDGER_NAME = "ledger.jsonl"
TEST_PATTERNS = (
    re.compile(r"(^|/)(test|tests|spec|specs|__tests__)(/|$)", re.I),
    re.compile(r"(^|/)[^/]*(_test|test_|\.test\.|\.spec\.)[^/]*$", re.I),
)
ASSERTION_RE = re.compile(r"\b(assert\w*|expect\w*|should|must|verify|check)\b", re.I)
SECRET_RE = re.compile(
    r"(?i)(api[_-]?key|token|secret|password|authorization)\s*[:=]\s*[^\s,;]+"
)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()


def redact(text: str) -> str:
    return SECRET_RE.sub(r"\1=[redacted]", text)


def run_git(root: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=root, text=True, capture_output=True, check=False
    )


def git_root(start: Path) -> Path:
    result = run_git(start, ["rev-parse", "--show-toplevel"])
    if result.returncode == 0 and result.stdout.strip():
        return Path(result.stdout.strip())
    return start.resolve()


def changed_files(root: Path) -> list[str]:
    result = run_git(root, ["status", "--porcelain=v1", "-z", "--untracked-files=all"])
    if result.returncode != 0:
        return []
    files: list[str] = []
    entries = result.stdout.split("\0")
    index = 0
    while index < len(entries):
        entry = entries[index]
        index += 1
        if len(entry) < 4:
            continue
        status, path = entry[:2], entry[3:]
        if "R" in status or "C" in status:
            if index < len(entries):
                index += 1
        ignored = (
            path.startswith(f"{STATE_DIR}/")
            or path == CONFIG_NAME
            or "__pycache__/" in path
            or path.endswith((".pyc", ".pyo"))
        )
        if path and not ignored:
            files.append(path)
    return sorted(set(files))


def worktree_fingerprint(root: Path) -> str:
    """Fingerprint HEAD plus every changed file's path and content hash."""
    head = run_git(root, ["rev-parse", "HEAD"])
    parts = [head.stdout.strip() if head.returncode == 0 else "no-head"]
    diff = run_git(root, ["diff", "--binary", "HEAD", "--", ".", f":(exclude){STATE_DIR}"])
    parts.append(sha256_text(diff.stdout))
    for relative in changed_files(root):
        path = root / relative
        if path.is_file():
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
        elif path.exists():
            digest = "non-file"
        else:
            digest = "deleted"
        parts.append(f"{relative}:{digest}")
    return sha256_text("\n".join(parts))


def load_config(root: Path) -> dict[str, Any]:
    path = root / CONFIG_NAME
    if not path.exists():
        return {"verify": [], "max_age_minutes": 120, "require_receipt": True}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{CONFIG_NAME} must contain a JSON object")
    data.setdefault("verify", [])
    data.setdefault("max_age_minutes", 120)
    data.setdefault("require_receipt", True)
    return data


def ledger_path(root: Path) -> Path:
    return root / STATE_DIR / LEDGER_NAME


def read_ledger(root: Path) -> list[dict[str, Any]]:
    path = ledger_path(root)
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def verify_ledger_chain(rows: list[dict[str, Any]]) -> tuple[bool, str]:
    previous = "genesis"
    for number, row in enumerate(rows, start=1):
        if row.get("previous_hash") != previous:
            return False, f"ledger chain broken at receipt {number}"
        payload = {key: value for key, value in row.items() if key != "receipt_hash"}
        expected = sha256_text(json.dumps(payload, sort_keys=True, separators=(",", ":")))
        if row.get("receipt_hash") != expected:
            return False, f"receipt {number} hash mismatch"
        previous = expected
    return True, "ledger chain valid"


def append_receipt(root: Path, receipt: dict[str, Any]) -> dict[str, Any]:
    rows = read_ledger(root)
    receipt = dict(receipt)
    receipt["previous_hash"] = rows[-1]["receipt_hash"] if rows else "genesis"
    receipt["receipt_hash"] = sha256_text(
        json.dumps(receipt, sort_keys=True, separators=(",", ":"))
    )
    path = ledger_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(receipt, sort_keys=True) + "\n")
    return receipt


def capture_command(
    root: Path, label: str, command: list[str], timeout: int = 1800
) -> dict[str, Any]:
    before = worktree_fingerprint(root)
    started = time.time()
    try:
        result = subprocess.run(
            command,
            cwd=root,
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
        output = (result.stdout or "") + (result.stderr or "")
        exit_code = result.returncode
    except subprocess.TimeoutExpired as error:
        output = ((error.stdout or "") if isinstance(error.stdout, str) else "") + (
            (error.stderr or "") if isinstance(error.stderr, str) else ""
        )
        output += f"\nTimed out after {timeout} seconds."
        exit_code = 124
    duration = round(time.time() - started, 3)
    after = worktree_fingerprint(root)
    receipt = {
        "version": 1,
        "label": label,
        "command": [redact(part) for part in command],
        "exit_code": exit_code,
        "passed": exit_code == 0,
        "started_at": int(started),
        "duration_seconds": duration,
        "fingerprint_before": before,
        "fingerprint_after": after,
        "changed_files": changed_files(root),
        "output_sha256": sha256_text(output),
        "output_tail": redact(output[-2000:]),
    }
    return append_receipt(root, receipt)


def is_test_file(path: str) -> bool:
    return any(pattern.search(path) for pattern in TEST_PATTERNS)


def test_weakening(root: Path) -> list[str]:
    findings: list[str] = []
    diff = run_git(root, ["diff", "--unified=0", "HEAD", "--"])
    if diff.returncode != 0:
        return findings
    current_file = ""
    removed_assertions = 0
    added_assertions = 0
    for line in diff.stdout.splitlines():
        if line.startswith("+++ b/"):
            if current_file and is_test_file(current_file) and removed_assertions > added_assertions:
                findings.append(
                    f"{current_file}: assertions reduced from {removed_assertions} removed to {added_assertions} added"
                )
            current_file = line[6:]
            removed_assertions = 0
            added_assertions = 0
        elif current_file and is_test_file(current_file):
            if line.startswith("-") and not line.startswith("---") and ASSERTION_RE.search(line):
                removed_assertions += 1
            elif line.startswith("+") and not line.startswith("+++") and ASSERTION_RE.search(line):
                added_assertions += 1
    if current_file and is_test_file(current_file) and removed_assertions > added_assertions:
        findings.append(
            f"{current_file}: assertions reduced from {removed_assertions} removed to {added_assertions} added"
        )
    deleted = run_git(root, ["diff", "--name-status", "HEAD", "--"])
    for line in deleted.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2 and parts[0].startswith("D") and is_test_file(parts[-1]):
            findings.append(f"{parts[-1]}: test file deleted")
    return sorted(set(findings))


@dataclass
class Verdict:
    ok: bool
    status: str
    reasons: list[str]
    changed_files: list[str]
    fingerprint: str
    latest_receipt: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def check(root: Path, now: int | None = None) -> Verdict:
    now = int(time.time()) if now is None else now
    config = load_config(root)
    files = changed_files(root)
    fingerprint = worktree_fingerprint(root)
    reasons: list[str] = []

    rows = read_ledger(root)
    chain_ok, chain_reason = verify_ledger_chain(rows)
    if rows and not chain_ok:
        reasons.append(chain_reason)

    weakening = test_weakening(root)
    reasons.extend(weakening)

    latest = rows[-1] if rows else None
    if not files:
        return Verdict(not reasons, "clean" if not reasons else "blocked", reasons, files, fingerprint, latest)

    if config.get("require_receipt", True):
        if latest is None:
            reasons.append("files changed but no verification receipt exists")
        elif not latest.get("passed"):
            reasons.append(
                f"latest receipt failed with exit code {latest.get('exit_code')}: {latest.get('label')}"
            )
        elif latest.get("fingerprint_after") != fingerprint:
            reasons.append("files changed after the latest passing receipt")
        else:
            max_age = int(config.get("max_age_minutes", 120)) * 60
            age = now - int(latest.get("started_at", 0))
            if age > max_age:
                reasons.append(f"latest passing receipt is stale ({age // 60} minutes old)")

    return Verdict(not reasons, "verified" if not reasons else "blocked", reasons, files, fingerprint, latest)


def hook_response(agent: str, verdict: Verdict) -> tuple[int, str]:
    if verdict.ok:
        if agent == "antigravity":
            return 0, json.dumps({"decision": "allow"})
        return 0, "{}"
    reason = (
        "Agent Receipts blocked completion: "
        + "; ".join(verdict.reasons)
        + ". Run the project verification through agent-receipts run, fix failures, then finish again."
    )
    if agent == "cursor":
        return 0, json.dumps({"followup_message": reason})
    if agent == "antigravity":
        return 0, json.dumps({"decision": "deny", "reason": reason})
    if agent in {"claude", "codex", "copilot"}:
        return 0, json.dumps({"decision": "block", "reason": reason})
    return 2, reason


def default_config() -> dict[str, Any]:
    return {
        "verify": [],
        "max_age_minutes": 120,
        "require_receipt": True,
    }
