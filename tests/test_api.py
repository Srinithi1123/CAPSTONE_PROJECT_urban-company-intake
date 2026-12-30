import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app

TEST_ENGINE = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=TEST_ENGINE)


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.drop_all(bind=TEST_ENGINE)
    Base.metadata.create_all(bind=TEST_ENGINE)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield
    app.dependency_overrides.clear()


client = TestClient(app)


def test_health():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_index_page_served():
    res = client.get("/")
    assert res.status_code == 200
    for el_id in [
        "customer-id", "pin-code", "message", "triage-btn", "save-btn",
        "loading", "error-box", "result-category", "result-priority",
        "result-reply", "requests-list",
    ]:
        assert f'id="{el_id}"' in res.text


def test_create_get_and_list_requests():
    r1 = client.post(
        "/requests",
        json={
            "customer_id": "C000101",
            "message": "AC not cooling at Dwarka",
            "pin_code": "110075",
            "created_at": "2026-03-01T10:00:00Z",
        },
    )
    assert r1.status_code == 201
    body1 = r1.json()
    assert body1["status"] == "open"
    assert body1["category"] is None
    assert body1["priority"] is None
    assert body1["draft_reply"] is None

    r2 = client.post(
        "/requests",
        json={
            "customer_id": "C000102",
            "message": "Kitchen tap leaking badly",
            "pin_code": "560034",
            "created_at": "2026-03-01T10:05:00Z",
        },
    )
    assert r2.status_code == 201

    get_res = client.get(f"/requests/{body1['id']}")
    assert get_res.status_code == 200
    assert get_res.json()["customer_id"] == "C000101"

    missing_res = client.get("/requests/99999")
    assert missing_res.status_code == 404
    assert missing_res.json() == {"detail": "request_not_found"}

    list_res = client.get("/requests?limit=10&offset=0")
    assert list_res.status_code == 200
    data = list_res.json()
    assert data["total"] == 2
    assert data["items"][0]["id"] == r2.json()["id"]


def test_duplicate_request_rejection():
    payload = {
        "customer_id": "C000201",
        "message": "  AC not cooling, kal shaam tak aa jao  ",
        "pin_code": "400001",
        "created_at": "2026-03-01T10:00:00Z",
    }
    res1 = client.post("/requests", json=payload)
    assert res1.status_code == 201

    # Repeat within window with different casing/spaces
    dup = client.post(
        "/requests",
        json={
            "customer_id": "C000201",
            "message": "ac   not cooling, kal shaam tak aa jao",
            "pin_code": "400001",
            "created_at": "2026-03-01T10:30:00Z",
        },
    )
    assert dup.status_code == 400
    assert dup.json() == {"detail": "duplicate_request"}

    # Outside window succeeds
    later = client.post(
        "/requests",
        json={
            "customer_id": "C000201",
            "message": "ac not cooling, kal shaam tak aa jao",
            "pin_code": "400001",
            "created_at": "2026-03-01T12:30:00Z",
        },
    )
    assert later.status_code == 201


def test_validation_errors_422():
    bad_pin = client.post(
        "/requests",
        json={"customer_id": "C1", "message": "Valid message here", "pin_code": "012345"},
    )
    assert bad_pin.status_code == 422

    short_msg = client.post(
        "/requests",
        json={"customer_id": "C1", "message": "hi", "pin_code": "560001"},
    )
    assert short_msg.status_code == 422


def test_update_and_status_transitions():
    created = client.post(
        "/requests",
        json={"customer_id": "C000301", "message": "MCB tripping again", "pin_code": "600020"},
    ).json()
    req_id = created["id"]

    u1 = client.put(
        f"/requests/{req_id}",
        json={
            "status": "in_progress",
            "category": "electrical",
            "priority": "urgent",
            "draft_reply": "We are treating your request as urgent.",
        },
    )
    assert u1.status_code == 200
    assert u1.json()["category"] == "electrical"

    # Omitting optional fields preserves existing values
    u2 = client.put(f"/requests/{req_id}", json={"status": "done"})
    assert u2.status_code == 200
    assert u2.json()["status"] == "done"
    assert u2.json()["category"] == "electrical"

    # done -> done is allowed
    u3 = client.put(f"/requests/{req_id}", json={"status": "done"})
    assert u3.status_code == 200

    # done -> open is rejected
    bad_transition = client.put(f"/requests/{req_id}", json={"status": "open"})
    assert bad_transition.status_code == 400
    assert bad_transition.json() == {"detail": "invalid_transition"}

    not_found = client.put("/requests/99999", json={"status": "done"})
    assert not_found.status_code == 404
    assert not_found.json() == {"detail": "request_not_found"}


def test_triage_fake_and_fail(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    ok = client.post(
        "/triage",
        json={"message": "AC not cooling, kal shaam tak aa jao"},
    )
    assert ok.status_code == 200
    data = ok.json()
    assert data["category"] == "ac_repair"
    assert data["priority"] == "normal"
    assert data["provider"] == "fake"
    assert 1 <= len(data["draft_reply"]) <= 300

    monkeypatch.setenv("LLM_PROVIDER", "fail")
    fail = client.post(
        "/triage",
        json={"message": "AC not cooling, kal shaam tak aa jao"},
    )
    assert fail.status_code == 500
    assert fail.json() == {"detail": "llm_error"}
