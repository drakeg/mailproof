from mailproof.message import ParsedMessage
from mailproof.qa import AssessmentPolicy, assess_message


def test_plain_text_footer_and_unsubscribe_are_checked_from_text():
    message = ParsedMessage(
        subject="Appointment update",
        text="Manage preferences or unsubscribe. Summit Trail RV · 100 Example Road",
        html="",
    )

    codes = {finding.code for finding in assess_message(
        message,
        AssessmentPolicy(expected_footer_text="Summit Trail RV · 100 Example Road", require_unsubscribe=True),
    )}

    assert "footer_missing" not in codes
    assert "unsubscribe_missing" not in codes
