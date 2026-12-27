# LifeLedger: personal finance and subscription manager
Track income, spending, budgets, subscriptions, bills and savings goals locally. It is an organiser, not a banking app.

## Features
Dashboard with charts, transactions (search, filter, sort), CSV import with column mapping and duplicate detection, subscriptions with history, monthly budgets with warnings, savings goals, in-app reminders, reports and CSV export.

## Stack
Python 3.12+, FastAPI, SQLAlchemy, SQLite, HTML, CSS, JavaScript, Chart.js (bundled, MIT), Pytest.

## Database
Every record belongs to a user: users, categories, transactions, subscriptions, subscription_events, budgets, goals, contributions (linked to goals), reminders. Money is stored as whole paise.

## Setup and testing
See GUIDE.md.

## Screenshots
To be added.

## Future improvements
Login rate limiting, password change, category links by ID, database migrations, HTTPS deployment.

GitHub description: Local-first personal finance and subscription manager built with FastAPI.
Topics: fastapi, python, sqlite, personal-finance, chartjs, sqlalchemy
