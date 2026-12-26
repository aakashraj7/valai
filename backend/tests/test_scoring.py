from valai.scoring import calculate


def sign(points, found):
    return {"points": points, "found": found}


def test_unchecked_signs_are_left_out():
    result = calculate([sign(10, True), sign(10, False), sign(5, None)])
    assert (result["percent"], result["confidence"]) == (50, 80)


def test_two_serious_signs_raise_a_low_percentage_to_high():
    result = calculate([sign(10, True), sign(10, True)] + [sign(10, False)] * 9)
    assert result["percent"] < 20 and result["level"] == "High"


def test_nothing_checked_gives_no_score():
    assert calculate([sign(10, None)])["percent"] is None
