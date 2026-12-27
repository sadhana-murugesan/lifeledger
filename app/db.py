import os
from datetime import date, datetime
from dotenv import load_dotenv
from sqlalchemy import ForeignKey, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped as M, mapped_column as col, sessionmaker

load_dotenv()
URL = os.getenv("DATABASE_URL", "sqlite:///./lifeledger.db")
engine = create_engine(URL, connect_args={"check_same_thread": False} if URL.startswith("sqlite") else {})
Session = sessionmaker(engine, expire_on_commit=False)

class Base(DeclarativeBase): pass
class User(Base):
    __tablename__ = "users"
    id: M[int] = col(primary_key=True)
    username: M[str] = col(String(50), unique=True)
    password: M[str]
class Login(Base):
    __tablename__ = "logins"
    token: M[str] = col(primary_key=True)
    user_id: M[int] = col(ForeignKey("users.id"))
    expires: M[datetime]
class Owned:
    id: M[int] = col(primary_key=True)
    user_id: M[int] = col(ForeignKey("users.id"), index=True)
class Category(Owned, Base):
    __tablename__ = "categories"
    name: M[str]
class Transaction(Owned, Base):
    __tablename__ = "transactions"
    title: M[str]; description: M[str]; amount: M[int]; date: M[date]
    kind: M[str]; category: M[str]; method: M[str]
class Subscription(Owned, Base):
    __tablename__ = "subscriptions"
    name: M[str]; amount: M[int]; frequency: M[str]; start_date: M[date]
    next_date: M[date]; category: M[str]; status: M[str]
class SubscriptionEvent(Owned, Base):
    __tablename__ = "subscription_events"
    name: M[str]; note: M[str]; date: M[date]
class Budget(Owned, Base):
    __tablename__ = "budgets"
    month: M[str]; category: M[str]; limit: M[int]
class Goal(Owned, Base):
    __tablename__ = "goals"
    name: M[str]; target: M[int]; target_date: M[date]
class Contribution(Owned, Base):
    __tablename__ = "contributions"
    goal_id: M[int] = col(ForeignKey("goals.id")); amount: M[int]; date: M[date]
class Reminder(Owned, Base):
    __tablename__ = "reminders"
    title: M[str]; amount: M[int]; date: M[date]; status: M[str]

Base.metadata.create_all(engine)
