from valai import history, why


def test_old_complaint_is_found_by_phone(loaded):
    with loaded.connect() as db:
        numbers = [c["number"] for c in history.complaints_for(db, "phone", "+919000011223")]
    assert "TN-2026-0107" in numbers and "TN-2026-1001" in numbers


def test_statuses_and_lookalikes(loaded):
    with loaded.connect() as db:
        assert history.domain_status(db, "sbi-kyc-update.test") == "Blacklisted"
        assert history.domain_status(db, "careerhub-jobs.test") == "New"
        found = [x["domain"] for x in history.lookalikes(db, "careerhub-job.test")]
    assert "careerhub-jobs.test" in found


def test_editing_the_trail_is_detected(store):
    with store.connect() as db:
        ids = [why.record(db, "x.test", f"step {n}", "because") for n in range(5)]
        assert why.verify_chain(db) is None
        db.execute("UPDATE actions SET reason='altered' WHERE id=?", (ids[2],))
        assert why.verify_chain(db) == ids[2]
