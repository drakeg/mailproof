from __future__ import annotations

import json
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from .message import ParsedMessage

_PLACEHOLDER = re.compile(r"\{\{\s*([\w.-]+)\s*\}\}|\$\{\s*([\w.-]+)\s*\}|\[\[\s*([\w.-]+)\s*\]\]")


@dataclass(frozen=True, slots=True)
class AssessmentPolicy:
    expected_footer_text: str | None = None
    require_unsubscribe: bool = False
    expected_domains: tuple[str, ...] = ()
    known_placeholders: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Finding:
    code: str
    severity: str
    message: str
    evidence: str
    suggestion: str


class _EmailHTML(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        self.tags.append((tag.lower(), values))

    def handle_data(self, data: str) -> None:
        self.text.append(data)


def _valid_link(href: str):
    if any(ord(char) < 0x20 or ord(char) == 0x7F or char.isspace() for char in href):
        return None
    try:
        parsed = urlsplit(href)
        port = parsed.port
    except ValueError:
        return None
    if parsed.scheme not in {"http", "https", "mailto", "tel"}:
        return None
    if parsed.scheme in {"http", "https"}:
        if not parsed.hostname or parsed.username is not None or parsed.password is not None or port == 0:
            return None
        try:
            parsed.hostname.encode("idna")
        except UnicodeError:
            return None
    elif not parsed.path.strip() or (parsed.scheme == "mailto" and "@" not in parsed.path):
        return None
    return parsed


def _finding(code: str, severity: str, message: str, evidence: str, suggestion: str) -> Finding:
    return Finding(code, severity, message, evidence, suggestion)


def _compatibility_findings(html: str) -> list[Finding]:
    css = html.lower()
    if not re.search(r"(?:^|[;{\s])display\s*:\s*flex\b", css):
        return []
    path = Path(__file__).parent / "data" / "caniemail-css-display-flex.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    feature = data["feature"]
    statuses = "; ".join(f"{row['client']}: {row['support']}" for row in feature["known_limits"])
    return [
        _finding(
            "email_client_compatibility_review",
            "review",
            "The detected CSS feature has mixed support in the referenced email-client dataset.",
            f"{feature['title']} — {statuses}. Source data last tested {feature['last_test_date']}; see {data['source_url']}.",
            "Confirm the campaign against the email clients and versions your recipients use; consider a table-based fallback.",
        )
    ]


def assess_message(message: ParsedMessage, policy: AssessmentPolicy | None = None) -> list[Finding]:
    policy = policy or AssessmentPolicy()
    findings: list[Finding] = []
    if not message.subject:
        findings.append(_finding("missing_subject", "error", "The message has no subject line.", "Subject header is empty.", "Add the intended subject before sending."))
    if not message.text.strip():
        findings.append(_finding("missing_plain_text", "warning", "The message has no plain-text alternative.", "No text/plain body part was found.", "Provide a concise plain-text alternative."))

    html = message.html or ""
    for match in _PLACEHOLDER.finditer(message.subject + "\n" + html + "\n" + message.text):
        name = next(group for group in match.groups() if group is not None)
        if not policy.known_placeholders or name in policy.known_placeholders:
            findings.append(_finding("unresolved_placeholder", "error", "A personalization placeholder remains unresolved.", name, "Supply a value through the campaign's approved personalization workflow; MailProof does not invent values."))

    if not html.strip():
        plain_text = message.text.casefold()
        if policy.expected_footer_text and policy.expected_footer_text.casefold() not in plain_text:
            findings.append(_finding("footer_missing", "warning", "The expected footer text is missing.", policy.expected_footer_text, "Add the configured footer content."))
        if policy.require_unsubscribe and "unsubscribe" not in plain_text:
            findings.append(_finding("unsubscribe_missing", "warning", "No unsubscribe element was found.", "No unsubscribe phrase was detected in the plain-text alternative.", "Add the campaign's expected unsubscribe element if applicable."))
        return findings

    parser = _EmailHTML()
    try:
        parser.feed(html)
        parser.close()
    except Exception as exc:
        findings.append(_finding("html_parse_error", "error", "The HTML could not be parsed completely.", str(exc), "Correct malformed HTML and rerun the assessment."))
    tags = parser.tags
    html_tag = next((attrs for tag, attrs in tags if tag == "html"), None)
    if html_tag is not None:
        lang = (html_tag.get("lang") or "").strip()
        if not lang or not re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*", lang):
            findings.append(_finding("html_lang_invalid", "warning", "The HTML document has a missing or invalid language attribute.", f"lang={lang!r}", "Set a valid BCP 47 language tag, such as lang=\"en\"."))

    links: list[str] = []
    for tag, attrs in tags:
        if tag == "img":
            if attrs.get("alt") is None:
                findings.append(_finding("image_missing_alt", "error", "An image has no alternative-text attribute.", f"img src={attrs.get('src')!r}", "Add meaningful alt text, or alt=\"\" for decorative imagery."))
            if not attrs.get("src"):
                findings.append(_finding("image_missing_src", "error", "An image has no source attribute.", "<img> has an empty or missing src.", "Provide a valid image source."))
        if tag == "a":
            href = (attrs.get("href") or "").strip()
            if not href:
                findings.append(_finding("link_missing_destination", "error", "A link has no destination.", "<a> has an empty or missing href.", "Provide the intended destination."))
            else:
                links.append(href)
                if _PLACEHOLDER.search(href):
                    findings.append(_finding("link_unresolved_placeholder", "error", "A link destination contains an unresolved placeholder.", href, "Resolve the destination without activating or visiting the link."))
                else:
                    parsed = _valid_link(href)
                    if parsed is None:
                        findings.append(_finding("link_malformed", "error", "A link destination is malformed or uses an unsafe scheme.", href, "Use a valid http, https, mailto, or tel destination; MailProof will not visit it."))
                    elif parsed.scheme in {"http", "https"} and policy.expected_domains:
                        host = (parsed.hostname or "").lower().rstrip(".")
                        expected = tuple(domain.lower().lstrip(".").rstrip(".") for domain in policy.expected_domains)
                        if not any(host == domain or host.endswith("." + domain) for domain in expected):
                            findings.append(_finding("unexpected_link_domain", "warning", "A link uses a domain outside the configured allowlist.", host, "Confirm that this destination is expected. MailProof does not request the URL."))

    visible_text = " ".join(parser.text).casefold() + " " + message.text.casefold()
    if policy.expected_footer_text and policy.expected_footer_text.casefold() not in visible_text:
        findings.append(_finding("footer_missing", "warning", "The expected footer text is missing.", policy.expected_footer_text, "Add the configured footer content."))
    if policy.require_unsubscribe:
        unsubscribe = any("unsubscribe" in href.casefold() for href in links) or "unsubscribe" in visible_text
        if not unsubscribe:
            findings.append(_finding("unsubscribe_missing", "warning", "No unsubscribe element was found.", "No HTML link or plain-text unsubscribe phrase was detected.", "Add the campaign's expected unsubscribe element if applicable."))

    findings.extend(_compatibility_findings(html))
    return findings
