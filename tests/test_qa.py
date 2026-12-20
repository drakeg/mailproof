from mailproof.message import ParsedMessage
from mailproof.qa import AssessmentPolicy, assess_message


def test_assessment_reports_evidence_backed_content_findings():
    message = ParsedMessage(
        subject="",
        text="",
        html='''<html><body><h1>Hello {{ customer.first_name }}</h1>
        <img src="hero.jpg"><a href="javascript:bad()">Click</a></body></html>''',
    )
    policy = AssessmentPolicy(expected_footer_text="Demo RV", require_unsubscribe=True)

    findings = assess_message(message, policy)
    by_code = {finding.code: finding for finding in findings}

    assert {"missing_subject", "missing_plain_text", "unresolved_placeholder",
            "image_missing_alt", "link_malformed", "footer_missing",
            "unsubscribe_missing"} <= by_code.keys()
    assert "customer.first_name" in by_code["unresolved_placeholder"].evidence
    assert by_code["image_missing_alt"].severity == "error"
    assert by_code["link_malformed"].severity == "error"


def test_subject_placeholders_are_detected():
    message = ParsedMessage(subject="Hello {{ customer.name }}", text="Plain", html="<p>Hello</p>")

    finding = next(f for f in assess_message(message) if f.code == "unresolved_placeholder")
    assert finding.evidence == "customer.name"


def test_links_are_inspected_without_network_access():
    message = ParsedMessage(subject="Update", text="Plain", html='<a href="https://customer.example/path">Open</a>')
    findings = assess_message(message, AssessmentPolicy(expected_domains=("mailproof.example",)))

    warning = next(f for f in findings if f.code == "unexpected_link_domain")
    assert "customer.example" in warning.evidence
