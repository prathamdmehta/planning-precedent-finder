"""Real labels from the data, with the answer a person would give.

    uv run pytest
"""
import pytest

from cleaning import (application_kind, normalise_appeal, normalise_decision,
                      remove_names)


@pytest.mark.parametrize("raw, expected", [
    ("CONDITIONAL", "granted"),
    ("GRANT PERMISSION   ", "granted"),
    ("GRANT RETENTION PERMISSIO", "granted"),  # cut off in the source
    ("Grant Perm. & Grant Perm. conq. to O.P.", "granted"),
    ("OUTLINE PERMISSION GRANTED", "granted"),
    ("GRANT WITH SOCIAL HOUSING CONDITION", "granted"),
    ("Approved By An Bord Pleanala", "granted"),
    ("REFUSED", "refused"),
    ("REFUSE APPROVAL", "refused"),
    ("DECLARE APPLICATION REFUSED (8 WKS)", "refused"),
    ("REFUSE PERMISSION & REFUSE RETENTION", "refused"),
    ("SPLIT DECISION(PERMISSION", "split"),
    ("GRANT PERMISSION & REFUSE RETENTION", "split"),
    ("GRNT AND REF PER.,GRANT AND REF. RETENT", "split"),
    ("GRANT PER. REFU. PERM. GRAT. RETENTION", "split"),
    ("Grant Ret Refuse Ret Refuse Perm", "split"),
    ("WITHDRAWN ARTICLE 33 (NO", "withdrawn"),
    ("APPLICATION WITHDRAWN ON APPEAL", "withdrawn"),
    ("INVALID - SITE NOTICE", "invalid"),
    ("APPLICATION DECLARED INVA", "invalid"),
    ("GRANT TIME EXT (3 months) AI", "none"),  # more time to reply, not a grant
    ("REFUSE 3 MONTH EXTENSION", "none"),
    ("REQUEST AI EXT OF TIME", "none"),
    ("CLARIFICATION OF ADDITION", "none"),
    ("SEEK CLARIFICATION OF ADDITIONAL INFO.", "none"),
    ("N/A", "none"),
    (None, "none"),
    ("REFERRED TO AN COIMISIÚN PLEANÁLA FOR DETERMINATION", "other"),
    ("DECISION QUASHED BY HIGH COURT", "other"),
])
def test_decision(raw, expected):
    assert normalise_decision(raw) == expected


@pytest.mark.parametrize("raw, expected", [
    ("CONDITIONAL", "granted"),
    ("UNCONDITIONAL", "granted"),
    ("Granted (Conditional)", "granted"),
    ("MODIFIED", "granted"),
    ("ATTACH CON ,AMEND CON & REMOVE CONS", "granted"),
    ("REFUSED", "refused"),
    ("REFUSE RETENTION PERMISSION", "refused"),
    ("Refuse Perm. & Grant Perm. for Retention", "split"),
    ("Grant Perm for Retn & Ref Perm for Retn", "split"),
    ("WITHDRAWN", "stands"),
    ("THE APPEAL HAS BEEN WITHDRAWN", "stands"),
    ("WITHDRAWAL OF APPLICATION ON APPEAL", "withdrawn"),
    ("REFUSE LEAVE TO APPEAL", "stands"),
    ("Grant Leave to Appeal", "stands"),
    ("DISMISSED", "stands"),
    ("QUASHED BY HIGH COURT", "unclear"),
])
def test_appeal(raw, expected):
    assert normalise_appeal(raw) == expected


@pytest.mark.parametrize("app_type, decision, expected", [
    ("PERMISSION", "CONDITIONAL", "permission"),
    ("Permission for Retention", "GRANT PERMISSION FOR RETENTION", "permission"),
    ("Permission (SDZ)", "GRANT PERMISSION", "permission"),
    (None, "GRANT PERMISSION", "permission"),
    ("EXTENSION OF DURATION", "CONDITIONAL", "more_time"),
    ("Permission", "GRANT FURTHER EXT. OF DURATION OF PERM.", "more_time"),
    ("Section 5", "DECLARED EXEMPT", "other"),
    ("Dec Under Section 5", None, "other"),
    ("Compliance with Conditions", "APPROVE", "other"),
    ("Certificate of Exemption - Part V", "GRANT CERTIFICATE OF EXEMPTION", "other"),
    ("Outdoor Event Licence", "GRANT OUTDOOR EVENT LICENCE", "other"),
    ("Application Under Part 8", "PART 8 APPROVED BY COUNCIL", "other"),
])
def test_kind(app_type, decision, expected):
    assert application_kind(app_type, decision) == expected


# Invented names, in the shapes the real descriptions use.
@pytest.mark.parametrize("raw, expected", [
    ("We, Ann and Tom Byrne, intend to apply for permission for an extension",
     "The applicant intend to apply for permission for an extension"),
    ("I, ANN BYRNE, INTEND TO APPLY FOR AN EXTENSION", "The applicant INTEND TO APPLY FOR AN EXTENSION"),
    ("PROTECTED STRUCTURE: We Byrne Foods Ltd are applying for permission",
     "PROTECTED STRUCTURE: The applicant are applying for permission"),
    ("Tom Byrne and Ann Daly intend to apply for permission", "The applicant intend to apply for permission"),
    ("Byrne Homes Ltd. intends to apply for permission", "The applicant intends to apply for permission"),
    ("Permission is sought by Mr. Tom Byrne for an extension", "Permission is sought by the applicant for an extension"),
    ("Permission sought by Ann & Tom Byrne to construct a shed", "Permission sought by the applicant to construct a shed"),
    ("a house, on behalf of Ann Byrne. A garage", "a house, on behalf of the applicant. A garage"),
    ("land owned by Mr. and Mrs. Tom Byrne beside the road", "land owned by the applicant beside the road"),
    ("Call Tom on 087 1234567 or tom@example.com", "Call Tom on [phone removed] or [email removed]"),
])
def test_names_are_removed(raw, expected):
    assert remove_names(raw) == expected


@pytest.mark.parametrize("text", [
    "Single storey extension to rear of existing house",
    "New shopfront sign at Mr Price, Main Street",
    "We intend to apply for permission for an extension",
    "(i) demolition of shed; (ii) two storey extension, which are to be built in phases",
    "Planning permission is sought for a dormer window",
    "We are also seeking permission for a tank. We propose changes to the roof",
    "Notice for a mural on a gable wall. Byrne Press intends to apply for permission",
    "Permission granted by Dublin City Council under reference 1234/20",
])
def test_ordinary_text_is_untouched(text):
    assert remove_names(text) == text
