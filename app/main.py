import csv, hashlib, io, os, secrets
from datetime import date, datetime, timedelta
from pathlib import Path
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from .db import *
from .money import *
from .schemas import *

app = FastAPI(title="LifeLedger")
ph = PasswordHasher()
digest = lambda t: hashlib.sha256(t.encode()).hexdigest()

def get_db():
    with Session() as db: yield db

@app.middleware("http")
async def csrf(request: Request, call_next):
    if request.method not in ("GET", "HEAD") and request.headers.get("x-app") != "1":
        return JSONResponse({"detail": "Missing app header"}, 403)
    return await call_next(request)

def me(request: Request, db=Depends(get_db)):
    s = db.get(Login, digest(request.cookies.get("ledger", "")))
    if not s or s.expires < datetime.now(): raise HTTPException(401, "Please log in")
    return s.user_id

def signin(db, uid, response):
    token = secrets.token_urlsafe(32)
    db.add(Login(token=digest(token), user_id=uid, expires=datetime.now() + timedelta(days=7)))
    db.commit()
    response.set_cookie("ledger", token, httponly=True, samesite="strict", secure=os.getenv("COOKIE_SECURE") == "true")
    return {}

@app.post("/api/register")
def register(c: Creds, response: Response, db=Depends(get_db)):
    u = User(username=c.username, password=ph.hash(c.password))
    db.add(u)
    try: db.flush()
    except IntegrityError: raise HTTPException(409, "Username taken")
    db.add_all(Category(user_id=u.id, name=n) for n in ["Food", "Rent", "Travel", "Bills", "Shopping", "Health", "Salary", "Entertainment", "Other"])
    return signin(db, u.id, response)

@app.post("/api/login")
def login(c: Creds, response: Response, db=Depends(get_db)):
    u = db.scalar(select(User).where(User.username == c.username))
    try:
        if not u: raise VerificationError
        ph.verify(u.password, c.password)
    except VerificationError: raise HTTPException(401, "Wrong username or password")
    return signin(db, u.id, response)

@app.post("/api/logout")
def logout(request: Request, response: Response, db=Depends(get_db)):
    db.execute(delete(Login).where(Login.token == digest(request.cookies.get("ledger", ""))))
    db.commit()
    response.delete_cookie("ledger")
    return {}

def row(x): return {c.name: getattr(x, c.name) for c in x.__table__.columns if c.name != "user_id"}
def all_of(db, model, uid): return db.scalars(select(model).where(model.user_id == uid).order_by(model.id.desc())).all()
def mine(db, model, id, uid):
    x = db.get(model, id)
    if not x or x.user_id != uid: raise HTTPException(404, "Not found")
    return x
def event(db, uid, sub, note):
    db.add(SubscriptionEvent(user_id=uid, name=sub.name, note=note, date=date.today()))

def crud(path, model, schema):
    def save(body, uid, db, x):
        values = body.model_dump()
        names = [c.name for c in all_of(db, Category, uid)]
        if "category" in values and values["category"] not in names:
            raise HTTPException(422, "Unknown category. Add it in Settings first.")
        if model is Subscription:
            values["next_date"] = values["next_date"] or next_renewal(body.start_date, body.frequency, date.today())
            if values["next_date"] < body.start_date: raise HTTPException(422, "Next renewal is before the start date")
        if model is Budget and any(b.month == body.month and b.category == body.category and b.id != x.id for b in all_of(db, Budget, uid)):
            raise HTTPException(409, "That budget already exists")
        if model is Category:
            if x.id: raise HTTPException(405, "Categories cannot be renamed")
            if body.name in names: raise HTTPException(409, "Category already exists")
        for k, v in values.items(): setattr(x, k, v)
        db.add(x)
        if model is Subscription: event(db, uid, x, f"Saved as {x.status}")
        db.commit()
        return row(x)
    def create(body: schema, uid=Depends(me), db=Depends(get_db)):
        return save(body, uid, db, model(user_id=uid))
    def update(id: int, body: schema, uid=Depends(me), db=Depends(get_db)):
        return save(body, uid, db, mine(db, model, id, uid))
    def remove(id: int, uid=Depends(me), db=Depends(get_db)):
        x = mine(db, model, id, uid)
        if model is Goal: db.execute(delete(Contribution).where(Contribution.goal_id == id))
        if model is Subscription: event(db, uid, x, "Deleted")
        db.delete(x); db.commit()
        return {}
    app.post(f"/api/{path}")(create)
    app.put(f"/api/{path}/{{id}}")(update)
    app.delete(f"/api/{path}/{{id}}")(remove)

for args in [("categories", Category, CategoryIn), ("transactions", Transaction, TransactionIn), ("subscriptions", Subscription, SubscriptionIn),
             ("budgets", Budget, BudgetIn), ("goals", Goal, GoalIn), ("reminders", Reminder, ReminderIn)]:
    crud(*args)

@app.post("/api/goals/{id}/contribute")
def contribute(id: int, body: Contribute, uid=Depends(me), db=Depends(get_db)):
    mine(db, Goal, id, uid)
    saved = sum(c.amount for c in all_of(db, Contribution, uid) if c.goal_id == id)
    if body.amount == 0 or saved + body.amount < 0: raise HTTPException(422, "Invalid contribution")
    db.add(Contribution(user_id=uid, goal_id=id, amount=body.amount, date=date.today())); db.commit()
    return {"saved": saved + body.amount}

@app.post("/api/subscriptions/{id}/pay")
def pay(id: int, uid=Depends(me), db=Depends(get_db)):
    s = mine(db, Subscription, id, uid)
    if s.status != "active": raise HTTPException(422, "Subscription is not active")
    db.add(Transaction(user_id=uid, title=s.name, description="Subscription payment", amount=s.amount, date=date.today(), kind="expense", category=s.category, method="Other"))
    event(db, uid, s, f"Paid renewal due {s.next_date}")
    s.next_date = next_renewal(s.start_date, s.frequency, s.next_date + timedelta(days=1))
    db.commit()
    return row(s)

@app.get("/api/data")
def data(month: str = "", uid=Depends(me), db=Depends(get_db)):
    today = date.today()
    month = month or f"{today:%Y-%m}"
    models = dict(categories=Category, transactions=Transaction, subscriptions=Subscription, events=SubscriptionEvent, budgets=Budget, goals=Goal, reminders=Reminder)
    out = {k: [row(x) for x in all_of(db, m, uid)] for k, m in models.items()}
    tx = out["transactions"]
    total = lambda kind, m="": sum(t["amount"] for t in tx if t["kind"] == kind and f"{t['date']:%Y-%m}".startswith(m))
    spent = {}
    for t in tx:
        if t["kind"] == "expense" and f"{t['date']:%Y-%m}" == month: spent[t["category"]] = spent.get(t["category"], 0) + t["amount"]
    for b in out["budgets"]:
        used = sum(t["amount"] for t in tx if t["kind"] == "expense" and t["category"] == b["category"] and f"{t['date']:%Y-%m}" == b["month"])
        b.update(spent=used, remaining=b["limit"] - used, percent=round(used * 100 / b["limit"]))
    parts = all_of(db, Contribution, uid)
    for g in out["goals"]:
        saved = sum(c.amount for c in parts if c.goal_id == g["id"])
        g.update(saved=saved, percent=min(100, saved * 100 // g["target"]), complete=saved >= g["target"])
    first = date(int(month[:4]), int(month[5:]), 1)
    months = [f"{add_months(first, -i):%Y-%m}" for i in range(5, -1, -1)]
    yearly = sum(yearly_cost(s["amount"], s["frequency"]) for s in out["subscriptions"] if s["status"] == "active")
    out["summary"] = dict(month=month, income=total("income"), expense=total("expense"), balance=total("income") - total("expense"),
        month_income=total("income", month), month_expense=total("expense", month), categories=spent, yearly=yearly, monthly=round(yearly / 12),
        trend=[dict(month=m, income=total("income", m), expense=total("expense", m)) for m in months])
    return out

@app.post("/api/import")
def import_csv(body: Import, uid=Depends(me), db=Depends(get_db)):
    reader = csv.DictReader(io.StringIO(body.text.lstrip("\ufeff")))
    headers = reader.fieldnames or []
    if not body.mapping: return {"headers": headers}
    missing = [k for k in ("title", "amount", "date", "kind") if body.mapping.get(k) not in headers]
    if missing: raise HTTPException(422, "Map these columns: " + ", ".join(missing))
    key = lambda t: (t.date, t.amount, t.kind, t.title.lower())
    seen = {key(t) for t in all_of(db, Transaction, uid)}
    names = {c.name for c in all_of(db, Category, uid)}
    valid, rejected = [], []
    for line, r in enumerate(reader, start=2):
        try:
            t = TransactionIn(**parse_row(r, body.mapping))
            if t.category not in names: raise ValueError(f"unknown category {t.category}")
            if key(t) in seen: raise ValueError("duplicate")
            seen.add(key(t)); valid.append(t)
        except ValidationError as e: rejected.append({"line": line, "reason": "invalid " + str(e.errors()[0]["loc"][0])})
        except ValueError as e: rejected.append({"line": line, "reason": str(e)})
    if body.commit:
        db.add_all(Transaction(user_id=uid, **t.model_dump()) for t in valid); db.commit()
    return {"headers": headers, "valid": valid, "rejected": rejected, "committed": body.commit}

@app.get("/api/export")
def export(uid=Depends(me), db=Depends(get_db)):
    return PlainTextResponse(to_csv(all_of(db, Transaction, uid)), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=lifeledger.csv"})

app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
