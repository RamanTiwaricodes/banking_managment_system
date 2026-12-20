# ApexTrust Bank — Banking Management System

A complete, responsive, full-stack **Banking Management System** built as a **BCA Minor Project** using Python Flask, SQLite, Bootstrap 5, Font Awesome, Chart.js, and ReportLab.

---

## Features Overview

### Administrator Portal
- Secure session-based Admin authentication with password hashing
- Branch KPI Dashboard: Total Customers, Total Accounts, Pending Approvals, Total Deposits, Total Withdrawals, Total Transactions
- Dynamic **Chart.js** analytics (6-Month Cash Flow Bar Chart + Transaction Activity Doughnut Chart)
- Full Customer Management: Search (by name, email, phone, account number), Add, Edit, Activate/Deactivate, and Delete customers
- Bank Account Management: Create Savings/Current accounts, Approve or Reject pending applications, Freeze/Unfreeze accounts
- Full Branch Transaction Ledger with search, type filter, date-range filter, and pagination
- Export Transaction Reports in **PDF** and **CSV** formats

### Customer Portal
- Self-registration with automatic Savings/Current account application (Pending approval)
- Modern Customer Dashboard with Virtual Account Card, Available Balance, Quick Actions, and Personal Cash Flow Chart
- **Atomic Banking Operations**:
  - Cash Deposit
  - Cash Withdrawal (prevents overdrafts / insufficient balance)
  - Fund Transfer (atomic SQLite `BEGIN IMMEDIATE` transaction — debit & credit succeed or roll back together)
- Saved Beneficiaries for quick one-click transfers
- Full searchable Transaction History with account, type, and date-range filters + pagination
- Instant **PDF Transaction Receipts** and **PDF Account Statements**
- Profile Management & Secure Password Change

### Security Features
- Salted Password Hashing (`werkzeug.security`) — zero plain-text passwords
- CSRF Protection (`Flask-WTF`) on all state-changing forms
- Parameterized SQL queries (`?` placeholders) preventing SQL Injection
- Role-Based Access Control decorators (`@admin_required`, `@customer_required`, `@login_required`)
- Strict server-side input validation using `Decimal` for monetary accuracy
- `HttpOnly`, `SameSite=Lax` session cookies and security response headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`)
- Branded 404, 403, and 500 error pages

---

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | HTML5, CSS3, JavaScript, Bootstrap 5.3, Font Awesome 6.5, Chart.js 4.4 |
| Backend | Python 3.x, Flask 3.1, Flask-WTF (CSRF), Werkzeug Security |
| Database | SQLite 3 (WAL mode, Foreign Keys enabled, ACID transactions) |
| PDF Engine | ReportLab |
| Testing | pytest |

---

## Project Structure

```text
banking managment/
├── app.py                     # Main Flask app factory & entry point
├── config.py                  # App configuration, session & banking rules
├── database.py                # SQLite connection, schema init & demo seeder
├── requirements.txt           # Python dependencies
├── models/                    # Modular database access layer
│   ├── admin.py
│   ├── customer.py
│   ├── account.py
│   ├── transaction.py
│   └── beneficiary.py
├── routes/                    # Flask Blueprints
│   ├── auth.py                # Landing, login, register, logout
│   ├── admin.py               # Admin dashboard, customers, accounts, reports
│   ├── customer.py            # Customer dashboard, profile, beneficiaries
│   └── banking.py             # Deposit, withdraw, transfer, history, PDFs
├── utils/
│   ├── decorators.py          # Auth & RBAC decorators
│   ├── validators.py          # Strict server-side validation
│   └── pdf_generator.py       # Branded PDF receipts, statements & reports
├── templates/                 # Jinja2 HTML templates
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── admin_dashboard.html
│   ├── customer_dashboard.html
│   ├── customers.html
│   ├── accounts.html
│   ├── banking_ops.html
│   ├── transactions.html
│   ├── profile.html
│   ├── reports.html
│   ├── beneficiaries.html
│   └── errors/
│       ├── 404.html
│       └── 500.html
├── static/
│   ├── css/style.css          # Navy blue & white banking theme
│   ├── js/script.js           # Confirm dialogs, loaders, Chart.js helpers
│   └── images/logo.svg        # Vector bank emblem
├── database/
│   └── banking.db             # Auto-created SQLite database
├── reports/                   # Generated runtime reports folder
├── tests/
│   └── test_banking.py        # Automated test suite
└── README.md
```

---

## Setup & Execution Instructions (Windows)

### 1. Prerequisites
- Python **3.10+** installed (check with `python --version`)

### 2. Install Dependencies
Open **Command Prompt** or **PowerShell** inside the project folder and run:

```powershell
python -m pip install -r requirements.txt
```

### 3. Run the Application
```powershell
python app.py
```

The SQLite database (`database/banking.db`) and demo records are **created and seeded automatically** on first launch.

### 4. Open in Browser
Visit: **http://127.0.0.1:5000**

---

## Demo Login Credentials (Fictional Data Only)

### Administrator Account
| Field | Value |
|---|---|
| Username / Email | `admin` (or `admin@apextrustbank.in`) |
| Password | `Admin@123` |

### Customer Accounts
All demo customers share the fictional demo password: **`Bank@123`**

| Customer Name | Email (Login ID) | Account Number(s) | Status |
|---|---|---|---|
| Aarav Sharma | `aarav.sharma@example.com` | `100202600001` (Savings), `100202600002` (Current) | Active |
| Priya Patel | `priya.patel@example.com` | `100202600003` (Savings) | Active |
| Rohan Verma | `rohan.verma@example.com` | `100202600004` (Current) | Active |
| Sneha Iyer | `sneha.iyer@example.com` | `100202600005` (Savings) | Active |
| Kabir Mehta | `kabir.mehta@example.com` | `100202600006` (Savings) | Active |
| Ananya Nair | `ananya.nair@example.com` | `100202600007` (Savings) | Pending Approval |

> **Note:** All names, emails, phone numbers, account numbers, ID proofs, and balances are strictly dummy data generated for academic demonstration purposes.

---

## Running Automated Tests

```powershell
python -m pytest -v
```
