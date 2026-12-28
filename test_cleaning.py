"""Real labels from the data, with the answer a person would give.

    uv run pytest
"""
import pytest

from cleaning import application_kind, normalise_appeal, normalise_decision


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
