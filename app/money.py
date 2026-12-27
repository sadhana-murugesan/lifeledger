import calendar, csv, io
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

def add_months(start, n):
    y, m = divmod(start.month - 1 + n, 12)
    y += start.year
    return date(y, m + 1, min(start.day, calendar.monthrange(y, m + 1)[1]))

def next_renewal(start, frequency, after):
    """First renewal on or after `after`, keeping the original day of month."""
    n = 0
    while True:
        d = start + timedelta(weeks=n) if frequency == "weekly" else add_months(start, n * {"monthly": 1, "quarterly": 3, "yearly": 12}[frequency])
        if d >= after: return d
        n += 1

def yearly_cost(amount, frequency):
    return amount * {"weekly": 52, "monthly": 12, "quarterly": 4, "yearly": 1}[frequency]

def parse_row(row, mapping):
    get = lambda k: (row.get(mapping.get(k, "")) or "").strip()
    try: amount = Decimal(get("amount").replace(",", "")) * 100
    except InvalidOperation: raise ValueError("amount is not a number")
    if not amount.is_finite() or amount != amount.to_integral_value() or amount <= 0:
        raise ValueError("amount must be positive with at most 2 decimals")
    try: day = datetime.strptime(get("date"), "%Y-%m-%d").date()
    except ValueError: raise ValueError("date must be YYYY-MM-DD")
    return dict(title=get("title"), amount=int(amount), date=day, kind=get("kind").lower(),
                category=get("category") or "Other", method=get("method") or "Other", description=get("description"))

def to_csv(rows):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["date", "title", "kind", "category", "method", "amount", "description"])
    safe = lambda v: "'" + v if v.startswith(("=", "+", "-", "@")) else v  # block spreadsheet formulas
    for t in rows:
        w.writerow([t.date, safe(t.title), t.kind, safe(t.category), t.method, f"{t.amount / 100:.2f}", safe(t.description)])
    return out.getvalue()
