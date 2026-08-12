import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select
import asyncio
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
from esnafos_backend.models import UserAccount, Business

from esnafos_backend.main import app
from esnafos_backend.database import get_session
from sqlmodel import create_engine, SQLModel

@pytest.fixture(autouse=True)
def setup_test_db(tmp_path):
    db_path = tmp_path / "test-esnafos.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    test_engine = create_engine(db_url, connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(test_engine)
    
    yield test_engine
    
    test_engine.dispose()

@pytest.fixture
def client(setup_test_db, monkeypatch):
    test_engine = setup_test_db
    def get_test_session():
        with Session(test_engine) as session:
            yield session
    
    app.dependency_overrides[get_session] = get_test_session
    
    import esnafos_backend.main
    # Mock migrate_database to prevent lifespan from failing
    monkeypatch.setattr(esnafos_backend.main, "migrate_database", lambda: None)
    # Mock engine in main so lifespan uses the test engine
    monkeypatch.setattr(esnafos_backend.main, "engine", test_engine)
    
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()

@pytest.fixture
def db_session(setup_test_db):
    with Session(setup_test_db) as session:
        yield session
from esnafos_backend.teklifos.models import Customer, ServiceRequest, AssignmentHistory, NotificationOutbox

import uuid

@pytest.fixture
def business_app(client, db_session):
    from esnafos_backend.models import RegistrationAttempt
    from sqlmodel import delete
    db_session.exec(delete(RegistrationAttempt))
    db_session.commit()
    # Setup business
    b1_email = f"b1_{uuid.uuid4().hex[:8]}@example.com"
    b2_email = f"b2_{uuid.uuid4().hex[:8]}@example.com"
    res = client.post("/api/v1/auth/register", json={
        "email": b1_email,
        "password": "password123",
        "display_name": "Test Business 1",
        "registration_type": "business",
        "business_name": "Business One",
        "business_sector": "IT",
        "business_city": "Istanbul",
        "phone_number": f"+905551{uuid.uuid4().int % 1000000:06d}"
    }, headers={"X-Forwarded-For": f"1.1.1.{uuid.uuid4().int % 255}", "X-Device-ID": uuid.uuid4().hex})
    assert res.status_code == 201, res.json()
    token = res.json()["access_token"]
    
    # Setup second business
    res2 = client.post("/api/v1/auth/register", json={
        "email": b2_email,
        "password": "password123",
        "display_name": "Test Business 2",
        "registration_type": "business",
        "business_name": "Business Two",
        "business_sector": "IT",
        "business_city": "Ankara",
        "phone_number": f"+905552{uuid.uuid4().int % 1000000:06d}"
    }, headers={"X-Forwarded-For": f"1.1.2.{uuid.uuid4().int % 255}", "X-Device-ID": uuid.uuid4().hex})
    assert res2.status_code == 201, res2.json()
    token2 = res2.json()["access_token"]
    
    # Refresh to active
    b1_id = res.json()["account"]["workspaces"][0]["id"]
    b2_id = res2.json()["account"]["workspaces"][0]["id"]
    from sqlalchemy import text
    db_session.execute(
        text("UPDATE business_subscriptions SET status = 'active'")
    )
    db_session.commit()
    
    return {"b1": {"token": token, "id": b1_id}, "b2": {"token": token2, "id": b2_id}}

@pytest.fixture
def customer_app(client, db_session):
    from esnafos_backend.models import RegistrationAttempt
    from sqlmodel import delete
    db_session.exec(delete(RegistrationAttempt))
    db_session.commit()
    c_email = f"c_{uuid.uuid4().hex[:8]}@example.com"
    c_phone = f"+90555{uuid.uuid4().int % 10000000:07d}"
    res = client.post("/api/v1/auth/register", json={
        "email": c_email,
        "password": "password123",
        "display_name": "Customer User",
        "registration_type": "customer",
        "phone_number": c_phone
    }, headers={"X-Forwarded-For": f"1.1.4.{uuid.uuid4().int % 255}", "X-Device-ID": uuid.uuid4().hex})
    assert res.status_code == 201, res.json()
    return {"token": res.json()["access_token"], "id": res.json()["account"]["id"], "email": c_email, "phone": c_phone}

def test_customer_registration_and_login(client, customer_app):
    # Login
    res = client.post("/api/v1/auth/login", json={
        "email": customer_app["email"],
        "password": "password123"
    })
    assert res.status_code == 200
    
    # Profile
    res = client.get("/api/v1/customer/profile", headers={"Authorization": f"Bearer {customer_app['token']}"})
    assert res.status_code == 200
    assert res.json()["full_name"] == "Customer User"

def test_customer_request_isolation(client, customer_app, business_app):
    # Create request
    headers = {"Authorization": f"Bearer {customer_app['token']}", "Idempotency-Key": "test1"}
    req_data = {
        "device_type": "SMARTPHONE",
        "fault_category": "SCREEN_DAMAGE",
        "customer_description": "Ekranım kırıldı",
        "device_operational": True,
        "data_loss_risk": False,
        "liquid_contact": False,
        "battery_swelling": False,
        "overheating": False,
        "burning_smell": False,
        "electrical_hazard": False,
        "assignment_mode": "DIRECT",
        "requested_business_id": business_app["b1"]["id"]
    }
    res = client.post("/api/v1/customer/service-requests", json=req_data, headers=headers)
    assert res.status_code == 201
    req_id = res.json()["id"]
    
    # List
    res = client.get("/api/v1/customer/service-requests", headers=headers)
    assert len(res.json()) == 1
    
    # Another customer shouldn't see it
    res2 = client.post("/api/v1/auth/register", json={
        "email": f"other_{uuid.uuid4().hex[:8]}@example.com",
        "password": "password123",
        "display_name": "Other",
        "registration_type": "customer",
        "phone_number": f"+905553{uuid.uuid4().int % 1000000:06d}"
    }, headers={"X-Forwarded-For": f"1.1.3.{uuid.uuid4().int % 255}", "X-Device-ID": uuid.uuid4().hex})
    assert res2.status_code == 201, res2.json()
    token2 = res2.json()["access_token"]
    res3 = client.get(f"/api/v1/customer/service-requests/{req_id}", headers={"Authorization": f"Bearer {token2}"})
    assert res3.status_code == 404

def test_pool_flow_and_privacy(client, db_session, customer_app, business_app):
    # Customer creates pool request
    headers = {"Authorization": f"Bearer {customer_app['token']}", "Idempotency-Key": "testpool"}
    req_data = {
        "device_type": "SMARTPHONE",
        "brand": "Apple",
        "model": "iPhone 13",
        "fault_category": "SCREEN_DAMAGE",
        "customer_description": "Ekran kırık telefon çalışıyor",
        "device_operational": True,
        "data_loss_risk": False,
        "liquid_contact": False,
        "battery_swelling": False,
        "overheating": False,
        "burning_smell": False,
        "electrical_hazard": False,
        "assignment_mode": "POOL"
    }
    res = client.post("/api/v1/customer/service-requests", json=req_data, headers=headers)
    assert res.status_code == 201
    req_id = res.json()["id"]
    
    # Business views pool
    b1_headers = {"Authorization": f"Bearer {business_app['b1']['token']}"}
    res = client.get("/api/v1/pool", headers=b1_headers)
    assert res.status_code == 200
    pool_data = res.json()
    assert any(r["id"] == req_id for r in pool_data)
    
    # Check that privacy is respected
    our_req = next(r for r in pool_data if r["id"] == req_id)
    assert "phone" not in our_req
    assert "customer_description" not in our_req
    assert our_req["short_description"] == "Ekran kırık telefon çalışıyor"
    
    # Business claims atomic
    res = client.post(f"/api/v1/pool/{req_id}/claim", headers={**b1_headers, "Idempotency-Key": "claim1_0123456789"})
    assert res.status_code == 200
    
    # Check updated request is gone from pool
    res2 = client.get("/api/v1/pool", headers=b1_headers)
    assert res2.status_code == 200
    assert not any(r["id"] == req_id for r in res2.json())
    b2_headers = {"Authorization": f"Bearer {business_app['b2']['token']}", "Idempotency-Key": "claim2_0123456789"}
    res = client.post(f"/api/v1/pool/{req_id}/claim", headers=b2_headers)
    assert res.status_code == 409
    
    # Verify assignment history
    histories = db_session.exec(select(AssignmentHistory).where(AssignmentHistory.service_request_id == uuid.UUID(req_id))).all()
    assert len(histories) == 2
    assert histories[1].action == "CLAIMED"
    assert str(histories[1].new_business_id) == business_app["b1"]["id"]
    
    # Check notification
    outboxes = db_session.exec(select(NotificationOutbox)).all()
    events = [o.event_type for o in outboxes]
    assert "REQUEST_CREATED_IN_POOL" in events
    assert "REQUEST_CLAIMED" in events

def test_atomic_concurrent_claim(client, db_session, customer_app, business_app):
    # Customer creates pool request
    headers = {"Authorization": f"Bearer {customer_app['token']}", "Idempotency-Key": "testpool2"}
    req_data = {
        "device_type": "SMARTPHONE",
        "fault_category": "SCREEN_DAMAGE",
        "customer_description": "Ekran kırık",
        "device_operational": True,
        "data_loss_risk": False,
        "liquid_contact": False,
        "battery_swelling": False,
        "overheating": False,
        "burning_smell": False,
        "electrical_hazard": False,
        "assignment_mode": "POOL"
    }
    res = client.post("/api/v1/customer/service-requests", json=req_data, headers=headers)
    req_id = res.json()["id"]

    b1_headers = {"Authorization": f"Bearer {business_app['b1']['token']}", "Idempotency-Key": "claim1_0123456789"}
    b2_headers = {"Authorization": f"Bearer {business_app['b2']['token']}", "Idempotency-Key": "claim2_0123456789"}
    
    def claim_req(h):
        return client.post(f"/api/v1/pool/{req_id}/claim", headers=h)

    # Race
    with ThreadPoolExecutor(max_workers=2) as executor:
        f1 = executor.submit(claim_req, b1_headers)
        f2 = executor.submit(claim_req, b2_headers)
        r1 = f1.result()
        r2 = f2.result()
        
    status_codes = [r1.status_code, r2.status_code]
    assert 200 in status_codes
    assert 409 in status_codes
