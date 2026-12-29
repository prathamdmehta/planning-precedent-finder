"""Turns each council's own wording into a few shared labels.

Councils write the same decision in many ways ("GRANT PERMISSION", "CONDITIONAL",
"GRNT AND REF PER.,GRANT AND REF. RETENT"). These rules were written from the real
labels used by Kildare and the four Dublin councils. See test_cleaning.py.
"""
import re

GRANT = re.compile(r"\b(GRANT\w*|GRNT|GRAT|(UN)?CONDITIONAL|APPROVED?)\b")
REFUSE = re.compile(r"\b(REFUS\w*|REFU|REF|REJECTED)\b")  # not REFERRED
# Steps along the way, not decisions.
PENDING = re.compile(r"\bTIME EXT|EXT(ENSION)? OF TIME|MONTH EXTENSION|REQUEST|CLARIFICATION"
                     r"|(ADDITIONAL|FURTHER) INFORMATION|REVISED DRAWINGS")

MORE_TIME = re.compile(r"\bEXT\w*\.? (OF )?DUR")
NOT_PERMISSION = re.compile(
    r"EXEMPT|COMPLIANCE|\bCERT|LICENCE|QUARRY|NAMING|LOCAL AREA PLAN|SUB-ARTICLE"
    r"|PRE-APPLICATION|\bPAC\b|\bS(ECTION )?(5|10|179 ?A)\b|\bPART (5|7|8|10|V|X|VLLL|VIII)\b"
    r"|ALTERATION REQUEST|NOTICE OF MATERIAL ALTERATION")


def application_kind(app_type, decision):
    """permission: someone asked to build, change or keep something.
    more_time: they asked for longer to use a permission they already have.
    other: certificates, licences, council paperwork and so on."""
    text = f"{app_type or ''} | {decision or ''}".upper()
    if MORE_TIME.search(text):
        return "more_time"
    return "other" if NOT_PERMISSION.search(text) else "permission"


def normalise_decision(raw):
    """granted, refused, split (part of each), withdrawn, invalid, none or other."""
    text = (raw or "").strip().upper()
    if text in {"", "N/A", "NA"}:
        return "none"
    if "WITHDRAW" in text or text.endswith(" WD"):
        return "withdrawn"
    if "INVA" in text:  # some are cut short in the source
        return "invalid"
    if PENDING.search(text):
        return "none"
    granted, refused = GRANT.search(text), REFUSE.search(text)
    if "SPLIT" in text or (granted and refused):
        return "split"
    if granted:
        return "granted"
    if refused:
        return "refused"
    return "other"  # look at these by hand rather than guessing


def normalise_appeal(raw):
    """What the appeal did: granted, refused, split, withdrawn (the whole
    application), stands (the council's decision still counts) or unclear."""
    text = (raw or "").strip().upper()
    if "WITHDRAW" in text:
        return "withdrawn" if "APPLICATION" in text else "stands"
    if (text in {"", "N/A"} or "LEAVE TO AP" in text or "EXEMPT" in text or "DISMISS" in text
            or "INVALID" in text or "NOT CONSIDERED" in text or "37(5)" in text):
        return "stands"
    if re.search(r"\b(ATTACH|AMEND|REMOVE)\b", text) or text == "MODIFIED":
        return "granted"  # only the conditions of a grant were changed
    decision = normalise_decision(text)
    return decision if decision in {"granted", "refused", "split"} else "unclear"


# Some descriptions name the applicant. They are public records, but nobody needs
# a stranger's name to compare building work, so it is taken out before storing.
TITLE = r"(?:Mr|Mrs|Ms|Miss|Dr)\b\.?"
APPLYING = (r"(?:do )?(?:hereby |also )?(?:intend|wish|seek|appl(?:y|ies|ied)|request|propose"
            r"|(?:am|are|is) (?:hereby )?(?:applying|seeking|making))\w*\b")
NOT_A_NAME = r"(?:are|am|have|had|will|would|also|were|was|now|note|currently|presently|do|can)\b"
# "sought by <name> to construct", "on behalf of <name>, for"
UNTIL = (rf"(?!the applicant)(?:{TITLE}\s*(?:(?:and|&)\s*)?)*[^,.;:()]{{2,80}}?"
         r"(?=\s+(?:to|for|at|on|in|of|who|under|which)\b|\s*[,.;:()]|\s*$)")
NAMES = [
    # "We, <name>, intend to apply"
    (re.compile(rf"(^|[.:;'‘“\"\-–]\s*)(I|We)\b,?\s+(?!{APPLYING}|{NOT_A_NAME})[^;:]{{2,120}}?,?\s+(?={APPLYING})",
                re.I), r"\1The applicant "),
    # "<name> intends to apply", at the very start
    (re.compile(r"^(?!.{0,90}\b(?:permission|retention|development|structure|applicant)\b.{0,60}\bto apply)"
                r"(?:[^;:().]|\b(?:Mr|Mrs|Ms|Dr|Ltd|Co|[A-Z])\.){3,90}?,?\s+(?=(?:hereby )?(?:intends?|wish(?:es)?)\s+to\s+(?:apply|seek))",
                re.I), "The applicant "),
    (re.compile(rf"\b((?:sought|applied for|application) by)\s+{UNTIL}", re.I), r"\1 the applicant"),
    (re.compile(rf"\bon behalf(?: of)?\s+{UNTIL}", re.I), "on behalf of the applicant"),
    # "Mr. and Mrs. John Smith". One word after the title is left: "Mr Price" is a shop.
    (re.compile(r"\b(?:Mr|Mrs|Ms|Miss)\b\.?\s*(?:(?:and|&)\s*(?:Mr|Mrs|Ms|Miss)\b\.?\s*)?"
                r"[A-ZÁÉÍÓÚ][\w'’.\-]*(?:\s+(?:(?:and|&)\s+)?[A-ZÁÉÍÓÚ][\w'’\-]+)+"), "the applicant"),
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]*\w"), "[email removed]"),
    (re.compile(r"\b08\d[ -]?\d{3}[ -]?\d{4}\b"), "[phone removed]"),
]


def remove_names(text):
    for pattern, replacement in NAMES:
        text = pattern.sub(replacement, text)
    return text
