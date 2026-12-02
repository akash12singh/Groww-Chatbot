"""P5 — PII guard tests."""

from app.query.pii import scan


def test_pan_is_found_and_redacted() -> None:
    result = scan("My PAN is ABCDE1234F")
    assert result.found
    assert "pan" in result.types
    assert "ABCDE1234F" not in result.redacted
    assert "[PAN_REDACTED]" in result.redacted


def test_clean_question_is_not_flagged() -> None:
    result = scan("What is the exit load for HDFC Flexi Cap?")
    assert not result.found
    assert result.types == []
    assert result.redacted == "What is the exit load for HDFC Flexi Cap?"


def test_email_is_found() -> None:
    assert scan("mail me at a@b.com").found


def test_phone_is_found() -> None:
    result = scan("Call me on 9876543210")
    assert result.found
    assert "phone" in result.types


def test_aadhaar_is_found() -> None:
    result = scan("Aadhaar 2345 6789 0123")
    assert result.found
    assert "aadhaar" in result.types


def test_account_number_is_found() -> None:
    result = scan("My account number is 123456789012")
    assert result.found
    assert "account" in result.types
    assert "123456789012" not in result.redacted


def test_otp_is_found() -> None:
    result = scan("OTP is 123456")
    assert result.found
    assert "otp" in result.types
