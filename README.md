# LifeDesk

LifeDesk is a lightweight personal deadline organizer for keeping important dates in one clear, local dashboard. Track documents, school deadlines, payments, renewals, appointments, and other personal events without sending reminder data to a hosted service.

## Features

- Dashboard with live SQLite counts for total, upcoming, overdue, due-today, and completed reminders.
- Create, view, edit, complete/reopen, and delete reminders, with server-side validation and delete confirmation.
- Eight built-in categories, plus combined title search, category, priority, status, timeline, and sort filters.
- Automatic deadline priority and days-remaining labels.
- Deadline watch area and optional browser notifications. Browser alerts require permission and appear only while the LifeDesk page is open; they are not background push notifications.
- Category breakdown chart, responsive layout, CSRF-protected forms, and local SQLite persistence.

## Technology

- Python 3.13.5 (also works with Python 3.12+)
- Flask 3.1.3, Flask-WTF, SQLite, Jinja2
- HTML, CSS, JavaScript, Bootstrap Icons, Chart.js
- pytest

## Project structure

```text
LIFE-DEAL/
├── app.py
├── lifedesk/
│   ├── __init__.py
│   ├── database.py
│   └── reminders.py
├── templates/
├── static/
├── tests/
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

The SQLite database is automatically initialized at `instance/lifedesk.sqlite`. That local data directory is excluded from Git.

## Installation

### Windows PowerShell

```powershell
git clone https://github.com/Gangadhar2626/LIFE-DEAL.git
cd LIFE-DEAL
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks activation, allow it for the current terminal with:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### macOS or Linux

```bash
git clone https://github.com/Gangadhar2626/LIFE-DEAL.git
cd LIFE-DEAL
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Configure and run

For local development, the app has a development-only fallback secret. For a stronger secret, copy `.env.example` to `.env`, then set the variables in your shell (Flask does not automatically load `.env`):

```powershell
$env:SECRET_KEY = (python -c "import secrets; print(secrets.token_hex(32))")
$env:FLASK_DEBUG = "1"
```

Start the application:

```powershell
python app.py
```

Open **http://127.0.0.1:5000**. The first run creates the database automatically. To initialize it explicitly:

```powershell
flask --app app init-db
```

Do not expose Flask's development server to the public internet. Use a production WSGI server and a unique secret key for any deployment.

## Run tests

```powershell
python -m pytest
```

Tests use a temporary database and do not touch your local reminders.

## Screenshots

Add screenshots of the dashboard, reminders list, and reminder details here after running the application locally.

## Future improvements

- Optional recurring reminders and export/import backups.
- Calendar integrations and configurable reminder lead times.
- Background push notifications (not provided by the current browser notification feature).
- Optional multi-user authentication for hosted deployments.
