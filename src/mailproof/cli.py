from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from .mailpit import MailpitError, list_captured_messages, send_test_message
from .message import MessageParseError, parse_eml, parse_html
from .preview import PreviewError, Viewport, render_previews
from .qa import AssessmentPolicy, Finding, assess_message

RENDERING_METHOD = "Chromium browser rendering; not email-client emulation"
LIMITATIONS = [
    "Browser rendering does not reproduce Outlook, Gmail, Apple Mail, or other email clients exactly.",
    "Link destinations are inspected structurally only; no links are visited or activated.",
    "Checks do not establish legal compliance, deliverability, or inbox placement.",
]


def _parse_viewport(value: str) -> Viewport:
    match = re.fullmatch(r"([A-Za-z][A-Za-z0-9-]*):(\d+)x(\d+)", value)
    if not match:
        raise argparse.ArgumentTypeError("viewport must be NAME:WIDTHxHEIGHT, such as mobile:390x844")
    return Viewport(match.group(1), int(match.group(2)), int(match.group(3)))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mailproof", description="Local email campaign QA and isolated browser previews")
    parser.add_argument("--version", action="version", version="MailProof 0.1.0")
    subparsers = parser.add_subparsers(dest="command", required=True)

    assess = subparsers.add_parser("assess", help="Assess an EML message or an HTML draft")
    source = assess.add_mutually_exclusive_group(required=True)
    source.add_argument("--eml", type=Path, help="Path to an .eml message")
    source.add_argument("--html", type=Path, help="Path to an HTML draft")
    assess.add_argument("--text-file", type=Path, help="Optional plain-text alternative for --html")
    assess.add_argument("--subject", default="", help="Optional subject line for --html")
    assess.add_argument("--expected-footer", help="Expected footer text for this assessment")
    assess.add_argument("--require-unsubscribe", action="store_true", help="Require an unsubscribe element")
    assess.add_argument("--allow-domain", action="append", default=[], help="Expected link domain (repeatable)")
    assess.add_argument("--known-placeholder", action="append", default=[], help="Placeholder key expected for this campaign")
    assess.add_argument("--preview-dir", type=Path, help="Generate desktop/mobile browser screenshots here")
    assess.add_argument("--viewport", action="append", type=_parse_viewport, help="Browser viewport NAME:WIDTHxHEIGHT (repeatable)")
    assess.add_argument("--json", action="store_true", help="Print machine-readable JSON")

    preview = subparsers.add_parser("preview", help="Render isolated Chromium browser screenshots")
    preview.add_argument("--html", type=Path, required=True)
    preview.add_argument("--output-dir", type=Path, required=True)
    preview.add_argument("--viewport", action="append", type=_parse_viewport, help="Browser viewport NAME:WIDTHxHEIGHT (repeatable)")
    preview.add_argument("--json", action="store_true")

    send = subparsers.add_parser("mailpit-send", help="Capture an EML in a local Mailpit service only")
    send.add_argument("--eml", type=Path, required=True)
    send.add_argument("--host", default="mailpit")
    send.add_argument("--port", type=int, default=1025)

    inspect = subparsers.add_parser("mailpit-list", help="List messages from local Mailpit API")
    inspect.add_argument("--api", default="http://mailpit:8025")
    inspect.add_argument("--limit", type=int, default=25)
    return parser


def _read_bytes_limited(path: Path, max_bytes: int = 2 * 1024 * 1024) -> bytes:
    with path.open("rb") as source:
        raw = source.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise MessageParseError(f"Input exceeds size limit of {max_bytes} bytes")
    return raw


def _finding_json(finding: Finding) -> dict[str, str]:
    return {
        "code": finding.code,
        "severity": finding.severity,
        "message": finding.message,
        "evidence": finding.evidence,
        "suggestion": finding.suggestion,
    }


def _preview_json(previews) -> dict[str, dict[str, object]]:
    return {
        name: {
            "screenshot": str(preview.screenshot),
            "viewport": {"width": preview.width, "height": preview.height},
            "horizontal_overflow": preview.horizontal_overflow,
            "blocked_assets": list(preview.blocked_assets),
            "missing_images": preview.missing_images,
            "script_execution_enabled": preview.script_execution_enabled,
            "script_ran": preview.script_ran,
        }
        for name, preview in previews.items()
    }


def _render(
    html: str,
    output_dir: Path,
    viewports: Sequence[Viewport] | None = None,
) -> tuple[dict[str, dict[str, object]], list[Finding]]:
    previews = render_previews(html, output_dir, viewports=tuple(viewports)) if viewports else render_previews(html, output_dir)
    findings: list[Finding] = []
    for name, preview in previews.items():
        if preview.horizontal_overflow:
            findings.append(Finding(
                "horizontal_overflow", "warning", f"The email content overflows the {name} browser viewport.",
                f"Document width exceeds viewport width {preview.width}px.",
                "Adjust fixed-width elements and rerun the browser preview.",
            ))
        if preview.blocked_assets or preview.missing_images:
            details = ", ".join(preview.blocked_assets) or "One or more images failed to load."
            findings.append(Finding(
                "asset_blocked_or_missing", "review", f"The {name} browser preview has blocked or missing assets.", details,
                "Confirm that assets are intended and test them in an explicitly controlled environment. External resources are not fetched by MailProof.",
            ))
    return _preview_json(previews), findings


def _assessment(args: argparse.Namespace) -> int:
    if args.eml:
        if args.subject or args.text_file:
            raise MessageParseError("--subject and --text-file are only valid with --html")
        message = parse_eml(_read_bytes_limited(args.eml))
    else:
        html = _read_bytes_limited(args.html).decode("utf-8")
        text = _read_bytes_limited(args.text_file).decode("utf-8") if args.text_file else ""
        message = parse_html(html, subject=args.subject, text=text)

    policy = AssessmentPolicy(
        expected_footer_text=args.expected_footer,
        require_unsubscribe=args.require_unsubscribe,
        expected_domains=tuple(args.allow_domain),
        known_placeholders=tuple(args.known_placeholder),
    )
    findings = assess_message(message, policy)
    previews: dict[str, dict[str, object]] = {}
    if args.preview_dir:
        if not message.html:
            raise PreviewError("Browser preview requires HTML content")
        previews, preview_findings = _render(message.html, args.preview_dir, args.viewport)
        findings.extend(preview_findings)

    result = {
        "campaign": args.eml.stem if args.eml else args.html.stem,
        "assessed_at": datetime.now(timezone.utc).isoformat(),
        "subject": message.subject,
        "rendering_method": RENDERING_METHOD if previews else None,
        "previews": previews,
        "findings": [_finding_json(finding) for finding in findings],
        "limitations": LIMITATIONS,
    }
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"Campaign: {result['campaign']}\nSubject: {message.subject or '(missing)'}")
        for finding in findings:
            print(f"[{finding.severity.upper()}] {finding.code}: {finding.message}\n  Evidence: {finding.evidence}\n  Suggestion: {finding.suggestion}")
        if previews:
            print(f"\n{RENDERING_METHOD}")
            for name, preview in previews.items():
                print(f"{name}: {preview['screenshot']}")
    return 1 if any(finding.severity == "error" for finding in findings) else 0


def _preview_command(args: argparse.Namespace) -> int:
    html = _read_bytes_limited(args.html).decode("utf-8")
    previews, findings = _render(html, args.output_dir, args.viewport)
    result = {"rendering_method": RENDERING_METHOD, "previews": previews, "findings": [_finding_json(item) for item in findings], "limitations": LIMITATIONS}
    print(json.dumps(result, indent=2) if args.json else f"{RENDERING_METHOD}\n" + "\n".join(f"{name}: {item['screenshot']}" for name, item in previews.items()))
    return 1 if any(item.severity == "error" for item in findings) else 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "assess":
            return _assessment(args)
        if args.command == "preview":
            return _preview_command(args)
        if args.command == "mailpit-send":
            send_test_message(_read_bytes_limited(args.eml), host=args.host, port=args.port)
            print("Captured locally in Mailpit; no SMTP relay is configured by MailProof.")
            return 0
        if args.command == "mailpit-list":
            print(json.dumps({"messages": list_captured_messages(args.api, limit=args.limit)}, indent=2))
            return 0
    except (OSError, MessageParseError, PreviewError, MailpitError, UnicodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
