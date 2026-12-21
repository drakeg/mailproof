from __future__ import annotations

import http.client
import ipaddress
import json
import os
import smtplib
import socket
from email.message import EmailMessage
from urllib.parse import urlencode, urlsplit

MAX_API_RESPONSE_BYTES = 2 * 1024 * 1024


class MailpitError(RuntimeError):
    """Raised when isolated Mailpit capture cannot be used."""


def _configured_mailpit_network() -> ipaddress.IPv4Network | ipaddress.IPv6Network | None:
    raw = os.environ.get("MAILPROOF_MAILPIT_CIDR", "").strip()
    if not raw:
        return None
    try:
        network = ipaddress.ip_network(raw, strict=True)
    except ValueError as exc:
        raise MailpitError("MAILPROOF_MAILPIT_CIDR must be a valid private capture subnet") from exc
    minimum_prefix = 24 if network.version == 4 else 64
    if not network.is_private or network.prefixlen < minimum_prefix:
        raise MailpitError("MAILPROOF_MAILPIT_CIDR must be a narrow private subnet (IPv4 /24+ or IPv6 /64+)")
    return network


def _resolve_mailpit_address(host: str, port: int) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    normalized = host.strip().lower().rstrip(".").strip("[]")
    try:
        literal = ipaddress.ip_address(normalized)
    except ValueError:
        literal = None

    if literal is not None:
        addresses = {literal}
        loopback_only = True
    else:
        if normalized not in {"localhost", "mailpit"} and not normalized.endswith(".localhost"):
            raise MailpitError("Mailpit access is restricted to loopback or the Docker 'mailpit' service")
        loopback_only = normalized != "mailpit"
        try:
            records = socket.getaddrinfo(normalized, port, type=socket.SOCK_STREAM)
            addresses = {ipaddress.ip_address(str(record[4][0]).split("%", 1)[0]) for record in records}
        except (OSError, ValueError) as exc:
            raise MailpitError(f"Could not resolve local Mailpit host: {exc}") from exc

    if not addresses:
        raise MailpitError("Mailpit host did not resolve to an address")
    if loopback_only:
        if any(not address.is_loopback for address in addresses):
            raise MailpitError("Loopback Mailpit names must resolve only to loopback addresses")
    else:
        network = _configured_mailpit_network()
        if network is None or any(address not in network for address in addresses):
            raise MailpitError("Mailpit DNS resolved outside the trusted capture network")
    return sorted(addresses, key=lambda address: (address.version, int(address)))[0]


def _valid_port(port: int, timeout: float) -> None:
    if not (1 <= port <= 65535) or not (0 < timeout <= 15):
        raise MailpitError("Mailpit port or timeout is outside the allowed range")


def send_test_message(
    message: EmailMessage | bytes,
    *,
    host: str = "mailpit",
    port: int = 1025,
    timeout: float = 5.0,
) -> None:
    _valid_port(port, timeout)
    raw = message.as_bytes() if isinstance(message, EmailMessage) else message
    if not raw or len(raw) > 2 * 1024 * 1024:
        raise MailpitError("Test message must be non-empty and no larger than 2 MiB")
    address = _resolve_mailpit_address(host, port)
    smtp = smtplib.SMTP(timeout=timeout)
    try:
        code, greeting = smtp.connect(str(address), port)
        if code != 220 or b"mailpit" not in greeting.lower():
            raise MailpitError("SMTP endpoint did not identify itself as Mailpit")
        smtp.ehlo_or_helo_if_needed()
        smtp.sendmail("mailproof-test@localhost", ["capture@mailproof.invalid"], raw)
    except MailpitError:
        raise
    except (OSError, smtplib.SMTPException) as exc:
        raise MailpitError(f"Could not capture test message in local Mailpit: {exc}") from exc
    finally:
        smtp.close()


def list_captured_messages(
    base_url: str = "http://mailpit:8025",
    *,
    limit: int = 25,
    timeout: float = 5.0,
) -> list[dict[str, object]]:
    try:
        parsed = urlsplit(base_url)
        port = parsed.port or 80
    except ValueError as exc:
        raise MailpitError("Mailpit API URL is malformed") from exc
    if (
        parsed.scheme != "http"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
    ):
        raise MailpitError("Mailpit API access is restricted to an HTTP local endpoint")
    _valid_port(port, timeout)
    if not (1 <= limit <= 100):
        raise MailpitError("Mailpit API limit is outside the allowed range")

    address = _resolve_mailpit_address(parsed.hostname, port)
    host_header = parsed.hostname
    if port != 80:
        host_header = f"{host_header}:{port}"
    path = f"/api/v1/messages?{urlencode({'start': 0, 'limit': limit})}"
    connection = http.client.HTTPConnection(str(address), port, timeout=timeout)
    try:
        connection.request("GET", path, headers={"Accept": "application/json", "Host": host_header})
        response = connection.getresponse()
        payload = response.read(MAX_API_RESPONSE_BYTES + 1)
        if response.status != 200:
            raise MailpitError(f"Could not inspect local Mailpit: HTTP {response.status}")
        if len(payload) > MAX_API_RESPONSE_BYTES:
            raise MailpitError("Mailpit API response exceeds the 2 MiB size limit")
        data = json.loads(payload)
    except MailpitError:
        raise
    except (OSError, http.client.HTTPException, json.JSONDecodeError, ValueError) as exc:
        raise MailpitError(f"Could not inspect local Mailpit messages: {exc}") from exc
    finally:
        connection.close()
    if not isinstance(data, dict) or not isinstance(data.get("messages"), list) or not isinstance(data.get("total"), int):
        raise MailpitError("Mailpit returned an unexpected message-list response")
    return [message for message in data["messages"] if isinstance(message, dict)]
