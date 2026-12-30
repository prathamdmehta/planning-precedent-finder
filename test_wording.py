import pytest

from wording import wordings


@pytest.mark.parametrize("typed, council", [
    ("granny flat", "family flat"),
    ("Granny annexe at the back", "family flat at the back"),
    ("family flat", "granny flat"),  # swapped once, not back again
    ("wider driveway", "widen vehicular entrance"),
    ("gravel driveway", "gravel vehicular entrance"),
    ("knock down house and rebuild", "demolish house and rebuild"),
    ("split house into apartments", "subdivide house into apartments"),
    ("new shop sign", "new shopfront signage"),
    ("takeaway", "take away"),
])
def test_also_searches_in_the_councils_words(typed, council):
    assert wordings(typed) == [typed, council]


@pytest.mark.parametrize("typed", ["attic conversion", "door knocker", "split-level house", "flat roof"])
def test_leaves_other_searches_alone(typed):
    assert wordings(typed) == [typed]
