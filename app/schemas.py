import datetime as dt
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class Strict(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
Name = Field(min_length=1, max_length=100)
Paise = Field(gt=0, le=10**11)

class Creds(Strict):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8, max_length=100)
class CategoryIn(Strict):
    name: str = Name
class TransactionIn(Strict):
    title: str = Name
    description: str = Field("", max_length=300)
    amount: int = Paise
    date: dt.date
    kind: Literal["income", "expense"]
    category: str = Name
    method: Literal["Cash", "UPI", "Card", "Bank transfer", "Other"] = "Other"
class SubscriptionIn(Strict):
    name: str = Name
    amount: int = Paise
    frequency: Literal["weekly", "monthly", "quarterly", "yearly"]
    start_date: dt.date
    next_date: dt.date | None = None
    category: str = Name
    status: Literal["active", "paused", "cancelled"] = "active"
class BudgetIn(Strict):
    month: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    category: str = Name
    limit: int = Paise
class GoalIn(Strict):
    name: str = Name
    target: int = Paise
    target_date: dt.date
class ReminderIn(Strict):
    title: str = Name
    amount: int = Paise
    date: dt.date
    status: Literal["due", "paid"] = "due"
class Contribute(Strict):
    amount: int = Field(ge=-10**11, le=10**11)
class Import(Strict):
    text: str = Field(max_length=1_000_000)
    mapping: dict[str, str] = {}
    commit: bool = False
