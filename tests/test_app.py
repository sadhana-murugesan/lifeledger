import os, uuid
from datetime import date
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
import pytest
from fastapi.testclient import TestClient
from app.db import Base, engine
from app.main import app
from app.money import next_renewal, yearly_cost

@pytest.fixture(autouse=True)
def fresh():
    Base.metadata.drop_all(engine); Base.metadata.create_all(engine)

def client(name="alice"):
    c = TestClient(app, headers={"X-App": "1"})
    creds = {"username": name, "password": uuid.uuid4().hex}
    assert c.post("/api/register", json=creds).status_code == 200
    assert c.post("/api/login", json=creds).status_code == 200
    return c

def tx(**kw):
    return dict(title="Lunch", amount=9000, date="2026-12-05", kind="expense", category="Food") | kw

def data(c): return c.get("/api/data?month=2026-12").json()

def test_startup_and_login_required():
    c = TestClient(app)
    assert c.get("/").status_code == 200 and c.get("/api/data").status_code == 401

def test_transactions_totals_budget_and_isolation():
    a, b = client(), client("bruce")
    a.post("/api/transactions", json=tx(kind="income", amount=20000, category="Salary"))
    i = a.post("/api/transactions", json=tx()).json()["id"]
    a.post("/api/budgets", json={"month": "2026-12", "category": "Food", "limit": 10000})
    d = data(a)
    assert d["summary"]["balance"] == 11000 and d["budgets"][0]["percent"] == 90
    assert b.delete(f"/api/transactions/{i}").status_code == 404 and data(b)["transactions"] == []
    assert a.put(f"/api/transactions/{i}", json=tx(amount=5000)).status_code == 200
    assert data(a)["summary"]["expense"] == 5000
    assert a.delete(f"/api/transactions/{i}").status_code == 200
    assert a.post("/api/transactions", json=tx(amount=-1)).status_code == 422

def test_renewals_and_subscription():
    assert next_renewal(date(2026, 1, 31), "monthly", date(2026, 2, 1)) == date(2026, 2, 28)
    assert next_renewal(date(2026, 1, 31), "monthly", date(2026, 3, 1)) == date(2026, 3, 31)
    assert yearly_cost(100, "weekly") == 5200
    c = client()
    s = c.post("/api/subscriptions", json=dict(name="Music", amount=100, frequency="monthly", start_date="2026-01-10", category="Bills")).json()
    assert c.post(f"/api/subscriptions/{s['id']}/pay").json()["next_date"] > s["next_date"]

def test_goal():
    c = client()
    g = c.post("/api/goals", json={"name": "Laptop", "target": 1000, "target_date": "2027-06-01"}).json()["id"]
    url = f"/api/goals/{g}/contribute"
    c.post(url, json={"amount": 1000})
    assert data(c)["goals"][0]["complete"]
    assert c.post(url, json={"amount": -2000}).status_code == 422

def test_csv_validation_and_duplicates():
    c = client()
    body = {"text": open("sample.csv").read(), "mapping": {k: k for k in ["date", "title", "amount", "kind", "category", "method"]}, "commit": True}
    r = c.post("/api/import", json=body).json()
    assert len(r["valid"]) == 2 and len(r["rejected"]) == 2
    assert c.post("/api/import", json=body).json()["valid"] == []
    assert "Sample salary" in c.get("/api/export").text
