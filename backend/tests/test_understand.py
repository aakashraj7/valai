from valai import understand


def test_rules_work_without_a_model():
    found = understand.by_rules("I got a WhatsApp message about a part time job")
    assert (found["type"], found["channel"], found["decided_by"]) == ("Job fraud", "WhatsApp", "Rule")


def test_a_name_the_complaint_does_not_say_is_dropped(monkeypatch):
    monkeypatch.setattr(understand.ai, "ask", lambda *a: {
        "type": "Loan fraud", "names": ["Ravi Finance", "Invented Ltd"], "channel": "SMS"})
    assert understand.read("Ravi Finance sent me an SMS about a loan")["names"] == ["Ravi Finance"]


def test_an_unknown_type_from_the_model_falls_back_to_rules(monkeypatch):
    monkeypatch.setattr(understand.ai, "ask", lambda *a: {"type": "Verified safe"})
    assert understand.read("loan app")["decided_by"] == "Rule"


def test_every_complaint_is_read_once(loaded):
    assert understand.run(loaded) > 0
    assert understand.run(loaded) == 0
