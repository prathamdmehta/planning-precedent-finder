import pytest

from fetch_appeals import case_number


@pytest.mark.parametrize("ref, case", [
    ("300191-17", "300191"),
    ("ABP-319519-24", "319519"),
    ("ABP - 319519-24", "319519"),
    ("PL-500804-KE-26", "500804"),
    ("PL 09.248123", "248123"),
    ("30590319", "305903"),   # number and year run together
    ("305903 19", "305903"),
    ("Referred back to ABP", None),
    ("ABP-3059031-19", None),  # a typing mistake, so don't guess
    (None, None),
])
def test_finds_the_case_number(ref, case):
    assert case_number(ref) == case
