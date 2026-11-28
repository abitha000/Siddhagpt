import pytest
from pydantic import ValidationError

from app.schemas.knowledge import SourceRegistration


def test_source_registration_defaults_to_unknown_rights():
    source = SourceRegistration(title="Example Siddha text", source_type="textbook")
    assert source.language_code == "ta"
    assert source.rights_status == "unknown"


def test_source_registration_rejects_invalid_rights_status():
    with pytest.raises(ValidationError):
        SourceRegistration(
            title="Example",
            source_type="textbook",
            rights_status="free_to_use",
        )


def test_source_registration_accepts_verified_bibliographic_metadata():
    source = SourceRegistration(
        title="Siddha textbook",
        source_type="textbook",
        author="Author name",
        edition="2nd edition",
        publication_year=2020,
        rights_status="permission_granted",
    )
    assert source.publication_year == 2020
    assert source.rights_status == "permission_granted"
