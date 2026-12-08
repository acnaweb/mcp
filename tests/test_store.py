import pytest
from app import store
from app.contracts import NewRequest

@pytest.fixture(autouse=True)
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", str(tmp_path / "lab.db"))
    store.init_db()


def request(dataset="open_sales", principal="ana@example.org", key="test-001"):
    payload = NewRequest(principal=principal, dataset_id=dataset,
                         justification="Acesso para elaboracao de relatorio")
    row, created = store.create_request(payload, key)
    return row, created


def test_idempotency():
    first, created = request()
    second, created_again = request()
    assert created and not created_again and first["id"] == second["id"]


def test_automatic_flow_and_grant_idempotency():
    row, _ = request()
    assert store.set_status(row["id"], "RUNNING", ("RECEIVED",))
    grant1 = store.grant_access(row["id"])
    grant2 = store.grant_access(row["id"])
    assert grant1["granted"] and grant2["already_exists"]
    assert len(store.get_grants(row["id"])) == 1
    assert store.set_status(row["id"], "COMPLETED", ("RUNNING",))


def test_restricted_requires_human_approval():
    row, _ = request(dataset="restricted_finance")
    store.set_status(row["id"], "RUNNING", ("RECEIVED",))
    with pytest.raises(ValueError, match="aprovação humana"):
        store.grant_access(row["id"])
    store.set_status(row["id"], "WAITING_APPROVAL", ("RUNNING",))
    assert store.record_decision(row["id"], "approve", "gestor1")
    assert not store.record_decision(row["id"], "reject", "gestor2")
    assert store.grant_access(row["id"])["granted"]


def test_confidential_never_granted():
    row, _ = request(dataset="confidential_hr")
    store.set_status(row["id"], "RUNNING", ("RECEIVED",))
    with pytest.raises(ValueError, match="não autorizada"):
        store.grant_access(row["id"])


def test_status_transition_not_allowed():
    row, _ = request()
    assert not store.set_status(row["id"], "COMPLETED", ("WAITING_APPROVAL",))
    assert store.get_request(row["id"])["status"] == "RECEIVED"
