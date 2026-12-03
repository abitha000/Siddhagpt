import pytest

from app.core.tanglish import detect_language, phonetic_variants


@pytest.mark.parametrize(
    "query,expected",
    [
        ("karu sithaivu", "tanglish"),
        ("karu sidhaivu", "tanglish"),
        ("karu chithaivu", "tanglish"),
        ("vatha noi", "tanglish"),
        ("pitha noi", "tanglish"),
        ("kabha noi", "tanglish"),
        ("moolam", "tanglish"),
        ("sinaippai neer katti", "tanglish"),
        ("udal soodu", "tanglish"),
        ("thalai vali", "tanglish"),
        ("nenju vali", "tanglish"),
        ("vayiru vali", "tanglish"),
        ("neerizhivu", "tanglish"),
        ("கரு சிதைவு", "ta"),
        ("வாதம் பித்தம் கபம்", "ta"),
        ("What is peptic ulcer?", "en"),
        ("மகளிர் மருத்துவம் about pelvis", "mixed"),
    ],
)
def test_language_detection(query: str, expected: str) -> None:
    assert detect_language(query) == expected


def test_phonetic_variants_handle_tanglish_spellings() -> None:
    variants = phonetic_variants("chithaivu")
    assert "sithaivu" in variants
    variants2 = phonetic_variants("sidhaivu")
    assert "sithaivu" in variants2
    variants3 = phonetic_variants("soodu")
    assert "sudu" in variants3
