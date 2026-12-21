from mailproof.message import parse_eml, parse_html


def test_parse_multipart_eml_extracts_subject_html_and_plain_text():
    raw = b"""From: offers@demo-rv.example\nTo: test@example.invalid\nSubject: Spring road trip\nMIME-Version: 1.0\nContent-Type: multipart/alternative; boundary=part\n\n--part\nContent-Type: text/plain; charset=utf-8\n\nExplore the new season.\n--part\nContent-Type: text/html; charset=utf-8\n\n<html><body><p>Explore the new season.</p></body></html>\n--part--\n"""

    message = parse_eml(raw)

    assert message.subject == "Spring road trip"
    assert "Explore the new season." in message.text
    assert "<p>Explore the new season.</p>" in message.html


def test_parse_html_draft_preserves_optional_subject_and_plain_text():
    message = parse_html("<p>Season starts soon.</p>", subject=" Spring offer ", text="Plain offer")

    assert message.subject == "Spring offer"
    assert message.html == "<p>Season starts soon.</p>"
    assert message.text == "Plain offer"


def test_parse_eml_rejects_empty_and_oversized_input():
    import pytest

    from mailproof.message import MessageParseError

    with pytest.raises(MessageParseError, match="empty"):
        parse_eml(b"")
    with pytest.raises(MessageParseError, match="size limit"):
        parse_eml(b"Subject: big\n\n" + b"x" * 11, max_bytes=10)


def test_parse_eml_rejects_actual_nul_bytes():
    import pytest

    from mailproof.message import MessageParseError

    with pytest.raises(MessageParseError, match="binary data"):
        parse_eml(b"Subject: test" + bytes([0]) + b"\n\nbody")


def test_parse_eml_rejects_unstructured_binary_garbage():
    import pytest

    from mailproof.message import MessageParseError

    with pytest.raises(MessageParseError, match="parseable"):
        parse_eml(bytes([0, 255, 0]))
