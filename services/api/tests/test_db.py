from app.db import _safe_error


def test_safe_error_redacts_database_url_password():
    message = _safe_error(
        Exception("could not connect to postgresql://alice:supersecret@db.example.com:5432/siddhagpt")
    )
    assert "supersecret" not in message
    assert message == (
        "could not connect to postgresql://alice:[REDACTED]@db.example.com:5432/siddhagpt"
    )


def test_safe_error_redacts_password_key_value():
    message = _safe_error(Exception("password=supersecret failed"))
    assert "supersecret" not in message
    assert message == "password=[REDACTED] failed"


def test_safe_error_keeps_letters_r_and_n():
    assert _safe_error(Exception("connection refused")) == "connection refused"


def test_safe_error_replaces_newlines_with_spaces():
    assert _safe_error(Exception("line one\nline two")) == "line one line two"
