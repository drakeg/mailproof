from __future__ import annotations

from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
from typing import Final

DEFAULT_MAX_BYTES: Final[int] = 2 * 1024 * 1024


class MessageParseError(ValueError):
    """Raised when a source message cannot safely be processed."""


@dataclass(frozen=True, slots=True)
class ParsedMessage:
    subject: str
    text: str
    html: str
    sender: str = ""
    recipient: str = ""


def parse_html(
    html: str,
    *,
    subject: str = "",
    text: str = "",
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> ParsedMessage:
    if len(html.encode("utf-8")) + len(text.encode("utf-8")) > max_bytes:
        raise MessageParseError(f"HTML draft exceeds size limit of {max_bytes} bytes")
    return ParsedMessage(subject=subject.strip(), text=text.strip(), html=html)


def parse_eml(raw: bytes, *, max_bytes: int = DEFAULT_MAX_BYTES) -> ParsedMessage:
    if not raw:
        raise MessageParseError("EML input is empty")
    if bytes([0]) in raw:
        raise MessageParseError("EML contains binary data and is not a parseable message")
    if len(raw) > max_bytes:
        raise MessageParseError(f"EML exceeds size limit of {max_bytes} bytes")

    try:
        message = BytesParser(policy=policy.default).parsebytes(raw)
        text_parts: list[str] = []
        html_parts: list[str] = []
        parts = message.walk() if message.is_multipart() else (message,)
        for part in parts:
            if part.get_content_disposition() == "attachment":
                continue
            content_type = part.get_content_type()
            if content_type not in {"text/plain", "text/html"}:
                continue
            try:
                content = part.get_content()
            except (LookupError, UnicodeError, TypeError):
                payload = part.get_payload(decode=True)
                if payload is None:
                    continue
                content = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
            if not isinstance(content, str):
                continue
            if content_type == "text/plain":
                text_parts.append(content)
            else:
                html_parts.append(content)
    except Exception as exc:
        raise MessageParseError(f"Could not parse EML: {exc}") from exc

    if not message.keys() and not text_parts and not html_parts:
        raise MessageParseError("EML does not contain a parseable message")
    return ParsedMessage(
        subject=str(message.get("subject", "") or "").strip(),
        text="\n\n".join(text_parts).strip(),
        html="\n\n".join(html_parts).strip(),
        sender=str(message.get("from", "") or "").strip(),
        recipient=str(message.get("to", "") or "").strip(),
    )
