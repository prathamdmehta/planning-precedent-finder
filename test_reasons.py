from reasons import (council_reasons, design_changes, is_about, order_outcome, order_reasons, topics)

REPORT = """
3.0 Planning Authority Decision ............ 3
4.0 Planning History ............ 4
ABP-300001-20 Inspector’s Report Page 2 of 9
3.0 Planning Authority Decision
 Decision
3.1.1. The Council decided to refuse permission for two reasons:
1. The extension would overshadow the neighbouring house, given the
planning history within the area.
ABP-300001-20 Inspector’s Report Page 3 of 9
It would be contrary to Section
15.4.12 of the plan.
2. The entrance would endanger public safety by reason of a traffic hazard.
 Planning Authority Reports
3.2.1. Planning Reports
1. This is not a reason, and must be left out of the list.
4.0 Planning History
"""

ORDER = """
Planning Register Reference Number: 21/1193
Decision
REFUSE permission for the above proposed development in accordance
with the reasons and considerations set out below.
ABP-300001-20 An Bord Pleanála Page 1 of 2
Reasons and Considerations
1. The house would be served by a substandard percolation area and would be
contrary to the proper planning and sustainable development of the area.
2. The site is prone to flooding and the proposal would, therefore, be contrary to
the proper planning and sustainable development of the area.
John Murphy
Member of An Bord Pleanála
duly authorised to authenticate
"""


def test_council_reasons_stop_at_the_next_heading():
    first, second = council_reasons(REPORT)
    assert first == ("The extension would overshadow the neighbouring house, given the planning "
                     "history within the area. It would be contrary to Section 15.4.12 of the plan.")
    assert second == "The entrance would endanger public safety by reason of a traffic hazard."


def test_council_reason_written_as_a_sentence():
    text = ("3.0 Planning Authority Decision\nDecision\nThe authority decided to refuse permission "
            "because the fence would be an obtrusive feature in this rural area.\n"
            "Planning Authority Reports\n")
    assert council_reasons(text) == ["the fence would be an obtrusive feature in this rural area."]


def council(text):
    return council_reasons(f"3.0 Planning Authority Decision\nDecision\n{text}\nPlanning Authority Reports\n")


def test_council_reasons_in_other_layouts():
    # Bullets count as reasons when the report says how many there are.
    assert council("Permission was refused for 2 no. reasons, summarised as follows:\n"
                   "• No local need for a house here has been shown.\n"
                   "• The entrance would be a traffic hazard for other road users.") == [
        "No local need for a house here has been shown.",
        "The entrance would be a traffic hazard for other road users."]
    # Otherwise they are a list inside one reason.
    assert len(council("Permission was refused for the following reason: Having regard to\n"
                       "• the narrow road and\n• the poor sightlines\nit would be a hazard.")) == 1
    assert council("The council decided to refuse permission on the grounds that the "
                   "applicant had not shown an economic need.") == [
        "the applicant had not shown an economic need."]


def test_no_reasons_when_the_council_granted():
    assert council_reasons("3.0 Planning Authority Decision\nThe council decided to grant "
                           "permission subject to 12 conditions.\n") == []


def test_order_reasons_leave_out_the_signature():
    reasons = order_reasons(ORDER)
    assert len(reasons) == 2
    assert reasons[1].endswith("development of the area.")
    assert "Murphy" not in " ".join(reasons)


def test_no_guessing_when_the_order_has_no_ending():
    assert order_reasons("Reasons and Considerations\nThe page was cut off here") == []


def test_order_outcome():
    assert order_outcome(ORDER) == "refused"
    assert order_outcome("GRANT permission for the garage and\nREFUSE permission for the shed") == "split"
    assert order_outcome("the decision to refuse permission") is None


def test_papers_must_be_about_the_application():
    assert is_about("211193", ORDER)
    assert not is_about("211194", ORDER)


def test_topics():
    assert topics("would overlook the garden") == ["Overlooking or privacy"]
    assert topics("on land zoned B, Existing Residential, it would be overbearing") == ["Too big or too close"]
    assert topics("dwellings are not permitted in this zone") == ["Zoning"]
    assert topics("in the absence of a public footpath") == []


def test_design_changes_leave_out_routine_conditions():
    order = """
Conditions
1. The development shall be carried out in accordance with the plans.
Reason: In the interest of clarity.
2. The attic windows on the rear elevation shall be fitted with opaque glazing.
Reason: To minimise overlooking of adjoining residential property.
3. Trees that die shall be replaced, and the landscaping plan shall be amended to show them.
Dave Walsh
Member of An Bord Pleanála
"""
    assert design_changes(order) == [
        "The attic windows on the rear elevation shall be fitted with opaque glazing. "
        "Reason: To minimise overlooking of adjoining residential property."]
