from valai.extract import extract


def test_finds_indicators_in_mixed_language_text():
    text = ("வேலை என்று hxxp://xyz-jobs[.]test/apply la 499 kattinen. "
            "upi abc@okaxis, number +91 90000-11223, mail a.b@example.com, "
            "t.me/demo_channel, account 123456789012 IFSC HDFC0001234")
    found = set(extract(text))
    assert {("domain", "xyz-jobs.test"), ("upi", "abc@okaxis"),
            ("phone", "+919000011223"), ("email", "a.b@example.com"),
            ("telegram", "demo_channel"), ("account", "123456789012"),
            ("ifsc", "HDFC0001234")} <= found


def test_phone_formats_become_one_value():
    assert extract("09000011223 and 90000 11223") == [("phone", "+919000011223")]


def test_amounts_are_not_read_as_phones():
    assert extract("I lost Rs 45000 on 26-12-2026") == []
