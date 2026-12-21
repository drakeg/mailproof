import os
import time
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

from mailproof.mailpit import MailpitError, list_captured_messages, send_test_message


def test_mailpit_rejects_nonlocal_capture_hosts():
    with pytest.raises(MailpitError, match="restricted"):
        send_test_message(b"Subject: no\n\nbody", host="smtp.example.com")
    with pytest.raises(MailpitError, match="restricted"):
        list_captured_messages("http://smtp.example.com:8025")


def test_smtp_rejects_non_mailpit_local_service(monkeypatch):
    class FakeSMTP:
        sent = False

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def connect(self, _host, _port):
            return 220, b"other local SMTP server"

        def sendmail(self, *_args):
            self.sent = True

        def close(self):
            pass

    fake = FakeSMTP()
    monkeypatch.setattr("mailproof.mailpit.smtplib.SMTP", lambda *_args, **_kwargs: fake)

    with pytest.raises(MailpitError, match="identify itself as Mailpit"):
        send_test_message(b"Subject: local only\\n\\nbody", host="127.0.0.1", port=2525)
    assert not fake.sent


def test_mailpit_hostname_rejects_dns_outside_trusted_network(monkeypatch):
    import socket

    monkeypatch.setenv("MAILPROOF_MAILPIT_CIDR", "172.30.250.0/24")
    monkeypatch.setattr(
        "mailproof.mailpit.socket.getaddrinfo",
        lambda *_args, **_kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("203.0.113.25", 1025))],
    )
    with pytest.raises(MailpitError, match="trusted capture network"):
        send_test_message(b"Subject: local only\\n\\nbody", host="mailpit")


def test_mailpit_hostname_accepts_only_configured_private_subnet(monkeypatch):
    import socket

    from mailproof.mailpit import _resolve_mailpit_address

    monkeypatch.setenv("MAILPROOF_MAILPIT_CIDR", "172.30.250.0/24")
    monkeypatch.setattr(
        "mailproof.mailpit.socket.getaddrinfo",
        lambda *_args, **_kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("172.30.250.2", 1025))],
    )

    assert str(_resolve_mailpit_address("mailpit", 1025)) == "172.30.250.2"


def test_mailpit_api_does_not_follow_redirects():
    class RedirectServer(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/api/v1/messages"):
                self.send_response(302)
                self.send_header("Location", "/redirect-target")
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"messages":[]}')

        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), RedirectServer)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with pytest.raises(MailpitError, match="inspect local Mailpit"):
            list_captured_messages(f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=1)


@pytest.mark.integration
def test_local_mailpit_captures_generated_message():
    api = os.getenv("MAILPIT_TEST_API")
    smtp_host = os.getenv("MAILPIT_TEST_SMTP_HOST")
    if not api or not smtp_host:
        pytest.skip("set MAILPIT_TEST_API and MAILPIT_TEST_SMTP_HOST to run Mailpit integration")

    message = EmailMessage()
    message["From"] = "qa@mailproof.test"
    message["To"] = "capture@mailproof.invalid"
    message["Subject"] = "MailProof local capture verification"
    message.set_content("This test stays in the local Mailpit capture service.")
    send_test_message(message, host=smtp_host, port=int(os.getenv("MAILPIT_TEST_SMTP_PORT", "1025")))

    deadline = time.monotonic() + 5
    captured = []
    while time.monotonic() < deadline:
        captured = list_captured_messages(api)
        if any("MailProof local capture verification" in str(item) for item in captured):
            break
        time.sleep(0.2)
    assert any("MailProof local capture verification" in str(item) for item in captured)
