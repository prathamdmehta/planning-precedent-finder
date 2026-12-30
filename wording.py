"""People and councils often use different words for the same work.

Kildare's applications say "knock" 9 times and "demolition" or "demolish" about
1,900 times. So a search is also tried in the council's words, and each case keeps
its better score. Keep this list short: a loose pair would bring in unrelated cases.
"""
import re

COUNCIL_WORDS = [
    (r"granny (flat|annexe?)", "family flat"),
    (r"family flat", "granny flat"),
    (r"wid(er|en|ening)( my| the| a)? driveway", "widen vehicular entrance"),
    (r"driveway", "vehicular entrance"),
    (r"knock(ing)?( down)?", "demolish"),
    (r"split(ting)?(?!-)", "subdivide"),
    (r"shop signs?", "shopfront signage"),
    (r"take-?away", "take away"),
]
PATTERN = re.compile(
    "|".join(rf"\b(?P<w{i}>{words})\b" for i, (words, _) in enumerate(COUNCIL_WORDS)),
    re.IGNORECASE)


def wordings(text):
    """The search as typed, then in the council's words if they differ."""
    def swap(match):
        return next(council for i, (_, council) in enumerate(COUNCIL_WORDS)
                    if match[f"w{i}"])

    other = PATTERN.sub(swap, text)
    return [text] if other == text else [text, other]
