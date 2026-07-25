# SplitTrip 🗺️💼

SplitTrip is a complete, production-ready Travel Expense Management System designed for groups going on trips. Built exclusively using **Django**, **Bootstrap 5**, and **Vanilla Javascript**, it features sequential wallet deductions, automated settlements, PDF/Excel reports, and visual dashboards.

## Core Features

- **Sequential Wallet Deduction**: When an expense is recorded, SplitTrip locks the wallets atomically and draws funds sequentially from member wallets (sorted by join order) until the expense is fully paid. If combined balances are insufficient, it blocks the transaction to prevent accounting errors.
- **Dynamic settlements**: An optimized debt-simplification algorithm calculates who owes whom the minimum number of transactions based on wallet usage vs. equal shares.
- **Smart Categories**: Type-to-select autocomplete categories using HTML5 datalists. If a category doesn't exist, it is auto-created.
- **Reports Export**: Generates styled PDF trip summaries (via `xhtml2pdf`) and multi-tab Excel workbooks (via `openpyxl`).
- **Live Search & Filter**: Dynamically filter expenses by keywords, categories, payers, dates, and amounts.
- **In-App Notification Center**: Alerts members on wallet updates, budget limit overruns, low balances, and settlement finalized statuses.

---

## Tech Stack

- **Backend**: Python 3.13 + Django 6.0
- **Frontend**: Django Templates + Bootstrap 5 + Vanilla JS
- **Charts**: Chart.js (CDN-based integrations)
- **Database**: SQLite (Development) / PostgreSQL-compatible
- **Report Engines**: `xhtml2pdf` (PDF compilation) & `openpyxl` (Excel)

---

## Installation & Setup

Follow these steps to run SplitTrip on your local machine:

### 1. Create and Activate Virtual Environment
Open your shell (PowerShell or Bash) in the project root directory and run:

**On Windows (PowerShell)**:
```powershell
python -m venv venv
.\venv\Scripts\activate
```

**On macOS/Linux (Bash)**:
```bash
python3 -m venv venv
source venv/bin/activate
```

### 2. Install Dependencies
Install all package requirements in your virtual environment:
```bash
pip install -r requirements.txt
```

### 3. Run Database Migrations
Create and migrate SQLite database tables:
```bash
python manage.py makemigrations accounts trips expenses notifications
python manage.py migrate
```

### 4. Create an Admin / Superuser
To access the Django Admin backend:
```bash
python manage.py createsuperuser
```

### 5. Start the Development Server
Run the local webserver:
```bash
python manage.py runserver
```
Visit the website at [http://127.0.0.1:8000/](http://127.0.0.1:8000/) and sign in.

---

## Running Automated Tests

To verify that the sequential wallet deductions, dynamic settlements, and database logic pass validation:
```bash
python manage.py test
```

---

## Directory Structure

```
split/                          # Workspace Root
├── manage.py
├── db.sqlite3                  # SQLite Database
├── README.md
│
├── accounts/                   # Custom Auth & Profile management
│   ├── models.py               # Custom User model
│   ├── views.py                # Register, Login, Logout, Profile CBVs
│   └── forms.py
│
├── trips/                      # Trips, wallets, and advance money app
│   ├── models.py               # Trip, Member, Wallet, Transaction schemas
│   ├── views.py                # DashboardView, details, wallet collections
│   └── services.py             # Wallet deposit backend logic
│
├── expenses/                   # Expenses, settlements, reports, and files
│   ├── models.py               # Category, Expense, Deduction, Settlement schemas
│   ├── views.py                # CRUD views, category analysis, marked paid
│   ├── services.py             # Automatic sequential deduction & debt simplification
│   └── forms.py
│
├── notifications/              # In-app notifications
│   ├── models.py               # Notification schema
│   ├── context_processors.py   # Global unread counts helper
│   └── views.py
│
├── templates/                  # Global templates layout
│   ├── base.html               # Sticky navbar & sidebar layout
│   ├── accounts/               # Login, Register, Profile templates
│   ├── trips/                  # Dashboard, Trip Details & Wallet templates
│   ├── expenses/               # Expense log, category breakdown, PDF template
│   └── notifications/          # Notifications log template
│
└── static/                     # Global static assets
    └── css/
        └── styles.css          # Notion-like custom styles
```
