from pathlib import Path

from mailproof.message import parse_eml
from mailproof.qa import AssessmentPolicy, assess_message

FIXTURES = Path(__file__).parent / "fixtures"


def test_promotional_demo_fixture_exposes_intentional_errors():
    message = parse_eml((FIXTURES / "spring-road-trip-sale.eml").read_bytes())
    findings = assess_message(
        message,
        AssessmentPolicy(expected_footer_text="Summit Trail RV · 100 Example Road", require_unsubscribe=True),
    )
    by_code = {finding.code: finding for finding in findings}

    assert {
        "unresolved_placeholder",
        "missing_plain_text",
        "html_lang_invalid",
        "image_missing_alt",
        "link_malformed",
        "footer_missing",
        "unsubscribe_missing",
        "email_client_compatibility_review",
    } <= by_code.keys()
    assert "customer.first_name" in by_code["unresolved_placeholder"].evidence
    assert "javascript:openOffer()" in by_code["link_malformed"].evidence


def test_transactional_demo_fixture_has_no_errors():
    message = parse_eml((FIXTURES / "service-appointment-confirmed.eml").read_bytes())
    findings = assess_message(message, AssessmentPolicy(expected_footer_text="Summit Trail RV"))

    assert not [finding for finding in findings if finding.severity == "error"]
    assert not [finding for finding in findings if finding.code == "footer_missing"]
