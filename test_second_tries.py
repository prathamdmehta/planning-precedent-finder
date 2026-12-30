from second_tries import same_project

HOUSE = "two storey dwelling house, domestic garage and wastewater treatment system"


def test_smaller_version_of_the_same_house():
    later = "storey and a half dwelling house, domestic garage and wastewater treatment system"
    assert same_project(HOUSE, later, "Oldtown, Naas", "Oldtown, Naas, Co. Kildare")


def test_different_work_at_the_same_address():
    assert not same_project(HOUSE, "retention of advertising sign", "Oldtown, Naas", "Oldtown, Naas")


def test_same_work_at_a_different_address():
    assert not same_project(HOUSE, HOUSE, "Oldtown, Naas", "Main Street, Kilcock")


def test_sharing_only_everyday_planning_words_is_not_enough():
    assert not same_project("permission for proposed development and associated site works",
                            "permission for all new works on the existing site", "Naas", "Naas")
