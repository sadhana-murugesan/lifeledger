# Windows 11 guide (PowerShell in VS Code)
1. Right-click the ZIP, **Extract All**. In VS Code: File, Open Folder, pick the folder containing `requirements.txt`.
2. Terminal, New Terminal. Install Python 3.12+ first if `py --version` fails.
3. `py -m venv .venv`
4. `.venv\Scripts\python -m pip install -r requirements.txt`
5. `copy .env.example .env` (no secret key is needed: sessions are random tokens)
6. Database: created automatically at first start (`lifeledger.db`).
7. Start: `.venv\Scripts\python -m uvicorn app.main:app --port 8002`
8. Open http://localhost:8002 in Chrome and click **Create account**. This is your account; there is no separate admin role.
9. Tests: `.venv\Scripts\python -m pytest`
10. Stop with Ctrl+C. Restart with step 7.

To try the importer: Transactions, Import CSV, choose `sample.csv`. A first import shows 2 ready and 2 rejected.
