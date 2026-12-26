from valai.linking import compare


def test_two_strong_clues_link():
    clues = {("upi", "a@okaxis"), ("phone", "+919000011223")}
    assert compare((clues, ""), (clues, ""))["linked"]


def test_one_clue_is_only_a_lead():
    clues = {("phone", "+919000011223")}
    assert not compare((clues, ""), (clues, ""))["linked"]


def test_upi_made_from_the_phone_counts_once():
    clues = {("upi", "9000011223@ybl"), ("phone", "+919000011223")}
    assert not compare((clues, ""), (clues, ""))["linked"]


def test_matching_wording_alone_never_links():
    assert not compare((set(), "same page"), (set(), "same page"))["linked"]
