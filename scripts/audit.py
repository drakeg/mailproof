#!/usr/bin/env python3
"""Read-only, machine-readable audit of repository documentation and exceptions."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REQUIRED = ("README.md", "AGENTS.md", "CONTRIBUTING.md", "SPRINTS.md", "BACKLOG.md", "RELEASES.md", "SECURITY.md")
POLICY_FILE = ".madmallard-standards.json"


def policy(root: Path) -> tuple[set[str], list[str]]:
    """Return declared documentation exemptions and policy errors.

    Exemptions cannot suppress an invalid policy. Invalid configuration is never
    treated as silently permitting a missing required document.
    """
    path = root / POLICY_FILE
    if not path.exists():
        return set(), []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return set(), [f"{POLICY_FILE}: unable to read valid JSON ({type(exc).__name__})"]
    if not isinstance(data, dict):
        return set(), [f"{POLICY_FILE}: expected a JSON object"]
    unexpected = sorted(set(data) - {"version", "ignore_missing", "reason"})
    errors = [f"{POLICY_FILE}: unsupported key {key}" for key in unexpected]
    if type(data.get("version")) is not int or data["version"] != 1:
        errors.append(f"{POLICY_FILE}: version must be 1")
    ignored = data.get("ignore_missing", [])
    if not isinstance(ignored, list) or any(not isinstance(x, str) for x in ignored):
        errors.append(f"{POLICY_FILE}: ignore_missing must be an array of filenames")
        ignored = []
    unknown = sorted(set(ignored) - set(REQUIRED))
    if unknown:
        errors.append(f"{POLICY_FILE}: unsupported exemptions: {', '.join(unknown)}")
    if len(ignored) != len(set(ignored)):
        errors.append(f"{POLICY_FILE}: duplicate exemptions")
    if ignored and (not isinstance(data.get("reason"), str) or not data["reason"].strip()):
        errors.append(f"{POLICY_FILE}: nonempty reason required for exemptions")
    if errors:
        return set(), errors
    return set(ignored), []


def audit(root: Path) -> dict:
    exempt, errors = policy(root)
    missing = [name for name in REQUIRED if not (root / name).is_file()]
    ignored = [name for name in missing if name in exempt]
    violations = [name for name in missing if name not in exempt]
    return {
        "repository": str(root),
        "status": "fail" if violations or errors else "pass",
        "missing": violations,
        "exceptions": ignored,
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", action="append", default=[], help="Local path; repeat for several repositories")
    parser.add_argument("--check", action="store_true", help="Exit nonzero on violations or invalid policies")
    parser.add_argument("--format", choices=("json", "text"), default="json")
    args = parser.parse_args()
    reports = [audit(Path(p).expanduser().resolve()) for p in args.repo or ["."]]
    if args.format == "json":
        print(json.dumps(reports, indent=2))
    else:
        for report in reports:
            print(f"{report['repository']}: {report['status']}")
            if report["missing"]:
                print("  Missing: " + ", ".join(report["missing"]))
            if report["exceptions"]:
                print("  Exempted: " + ", ".join(report["exceptions"]))
            for error in report["errors"]:
                print("  ERROR: " + error)
    return int(args.check and any(report["status"] == "fail" for report in reports))


if __name__ == "__main__":
    raise SystemExit(main())