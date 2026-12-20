import pytest

from mailproof.message import ParsedMessage
from mailproof.qa import assess_message


@pytest.mark.parametrize(
    "href",
    ["https://example.invalid:99999/path", "http://[broken-ipv6/path", "https://good.example/ok\nX-Header: injected"],
)
def test_malformed_link_destinations_become_findings(href):
    message = ParsedMessage(subject="Update", text="Plain", html=f'<a href="{href}">Open</a>')

    findings = assess_message(message)

    assert any(finding.code == "link_malformed" for finding in findings)
