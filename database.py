"""SQLite database connection, schema management, and demo data seeding."""

import os
import sqlite3
import random
import string
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash
from config import Config


def get_db_connection(db_path=None):
    """Open a SQLite connection with foreign keys and dict-like row access enabled."""
    if db_path is None:
        try:
            from flask import current_app
            if current_app:
                db_path = current_app.config.get("DATABASE_PATH")
        except RuntimeError:
            db_path = None
    target = db_path or Config.DATABASE_PATH
    os.makedirs(os.path.dirname(target), exist_ok=True)
    conn = sqlite3.connect(target, timeout=15.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def generate_reference_id():
    """Generate a unique transaction reference ID."""
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    suffix = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"TXN{stamp}{suffix}"


def generate_account_number(conn):
    """Generate the next unique 12-digit bank account number."""
    row = conn.execute("SELECT MAX(id) AS max_id FROM accounts").fetchone()
    next_seq = (row["max_id"] or 0) + 1
    candidate = f"1002026{next_seq:05d}"
    while conn.execute("SELECT 1 FROM accounts WHERE account_number = ?", (candidate,)).fetchone():
        next_seq += 1
        candidate = f"1002026{next_seq:05d}"
    return candidate


def generate_customer_code(conn):
    """Generate the next unique customer code."""
    row = conn.execute("SELECT MAX(id) AS max_id FROM customers").fetchone()
    next_seq = 1001 + (row["max_id"] or 0)
    candidate = f"CUST{next_seq}"
    while conn.execute("SELECT 1 FROM customers WHERE customer_code = ?", (candidate,)).fetchone():
        next_seq += 1
        candidate = f"CUST{next_seq}"
    return candidate


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS admin (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'admin',
    last_login TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_code TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    phone TEXT UNIQUE NOT NULL,
    address TEXT NOT NULL,
    city TEXT NOT NULL DEFAULT '',
    date_of_birth TEXT,
    id_proof_type TEXT DEFAULT 'Aadhaar',
    id_proof_number TEXT,
    password_hash TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'inactive', 'suspended')),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_number TEXT UNIQUE NOT NULL,
    customer_id INTEGER NOT NULL,
    account_type TEXT NOT NULL CHECK (account_type IN ('Savings', 'Current')),
    branch_code TEXT NOT NULL DEFAULT 'APX001',
    ifsc_code TEXT NOT NULL DEFAULT 'APXT0001001',
    balance REAL NOT NULL DEFAULT 0.0 CHECK (balance >= 0),
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'active', 'rejected', 'frozen', 'closed')),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reference_id TEXT UNIQUE NOT NULL,
    account_id INTEGER NOT NULL,
    related_account_id INTEGER,
    counterparty_account TEXT,
    transaction_type TEXT NOT NULL CHECK (transaction_type IN ('deposit', 'withdrawal', 'transfer_out', 'transfer_in')),
    amount REAL NOT NULL CHECK (amount > 0),
    balance_after REAL NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'completed' CHECK (status IN ('completed', 'failed', 'reversed')),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE CASCADE,
    FOREIGN KEY (related_account_id) REFERENCES accounts(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS beneficiaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL,
    nickname TEXT NOT NULL,
    beneficiary_name TEXT NOT NULL,
    account_number TEXT NOT NULL,
    bank_name TEXT NOT NULL DEFAULT 'ApexTrust Bank',
    ifsc_code TEXT NOT NULL DEFAULT 'APXT0001001',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE(customer_id, account_number),
    FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_accounts_customer ON accounts(customer_id);
CREATE INDEX IF NOT EXISTS idx_transactions_account ON transactions(account_id);
CREATE INDEX IF NOT EXISTS idx_transactions_created ON transactions(created_at);
CREATE INDEX IF NOT EXISTS idx_beneficiaries_customer ON beneficiaries(customer_id);
"""


def init_db(db_path=None, seed=True):
    """Initialize database schema and seed demo data if empty."""
    conn = get_db_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        if seed:
            seed_demo_data(conn)
    finally:
        conn.close()


def seed_demo_data(conn):
    """Populate realistic fictional demo records only when tables are empty."""
    admin_count = conn.execute("SELECT COUNT(*) AS cnt FROM admin").fetchone()["cnt"]
    if admin_count == 0:
        conn.execute(
            """
            INSERT INTO admin (username, full_name, email, password_hash, role)
            VALUES (?, ?, ?, ?, 'admin')
            """,
            (
                "admin",
                "Vikram Desai",
                "admin@apextrustbank.in",
                generate_password_hash("Admin@123"),
            ),
        )

    cust_count = conn.execute("SELECT COUNT(*) AS cnt FROM customers").fetchone()["cnt"]
    if cust_count > 0:
        return

    now = datetime.now()
    demo_customers = [
        ("CUST1001", "Aarav Sharma", "aarav.sharma@example.com", "9876543210",
         "14 MG Road, Indiranagar", "Bengaluru", "1999-04-12", "Aadhaar", "XXXX-XXXX-4512", "Bank@123", "active", 165),
        ("CUST1002", "Priya Patel", "priya.patel@example.com", "9823456789",
         "22 CG Road, Navrangpura", "Ahmedabad", "2000-08-25", "PAN", "ABCDE1234F", "Bank@123", "active", 150),
        ("CUST1003", "Rohan Verma", "rohan.verma@example.com", "9912345678",
         "88 Connaught Place, Block B", "New Delhi", "1996-11-03", "Aadhaar", "XXXX-XXXX-7823", "Bank@123", "active", 140),
        ("CUST1004", "Sneha Iyer", "sneha.iyer@example.com", "9765432109",
         "45 Anna Nagar East", "Chennai", "2001-02-19", "Passport", "Z4589123", "Bank@123", "active", 125),
        ("CUST1005", "Kabir Mehta", "kabir.mehta@example.com", "9898765432",
         "7 Bandra West, Linking Road", "Mumbai", "1998-07-08", "Aadhaar", "XXXX-XXXX-9034", "Bank@123", "active", 110),
        ("CUST1006", "Ananya Nair", "ananya.nair@example.com", "9745612390",
         "31 Panampilly Nagar", "Kochi", "2002-01-30", "Aadhaar", "XXXX-XXXX-6619", "Bank@123", "active", 5),
    ]

    pw_hash = generate_password_hash("Bank@123")
    customer_ids = {}
    for code, name, email, phone, addr, city, dob, id_type, id_num, _pw, status, days_ago in demo_customers:
        created = (now - timedelta(days=days_ago)).strftime("%Y-%m-%d %H:%M:%S")
        cur = conn.execute(
            """
            INSERT INTO customers (
                customer_code, full_name, email, phone, address, city,
                date_of_birth, id_proof_type, id_proof_number, password_hash, status,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (code, name, email, phone, addr, city, dob, id_type, id_num, pw_hash, status, created, created),
        )
        customer_ids[code] = cur.lastrowid

    # Accounts (balance starts at 0 and is built accurately from ledger transactions)
    account_specs = [
        ("100202600001", "CUST1001", "Savings", "active", 160),
        ("100202600002", "CUST1001", "Current", "active", 130),
        ("100202600003", "CUST1002", "Savings", "active", 148),
        ("100202600004", "CUST1003", "Current", "active", 138),
        ("100202600005", "CUST1004", "Savings", "active", 122),
        ("100202600006", "CUST1005", "Savings", "active", 108),
        ("100202600007", "CUST1006", "Savings", "pending", 4),
    ]

    acct_ids = {}
    balances = {}
    for acct_num, cust_code, acct_type, status, days_ago in account_specs:
        created = (now - timedelta(days=days_ago)).strftime("%Y-%m-%d %H:%M:%S")
        cur = conn.execute(
            """
            INSERT INTO accounts (
                account_number, customer_id, account_type, branch_code, ifsc_code,
                balance, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 0.0, ?, ?, ?)
            """,
            (acct_num, customer_ids[cust_code], acct_type, Config.BRANCH_CODE, Config.BANK_IFSC, status, created, created),
        )
        acct_ids[acct_num] = cur.lastrowid
        balances[acct_num] = 0.0

    txn_counter = 1000

    def add_txn(acct_num, ttype, amount, desc, days_ago, related_num=None):
        nonlocal txn_counter
        txn_counter += 1
        dt = now - timedelta(days=days_ago, hours=(txn_counter % 8) + 9, minutes=(txn_counter * 7) % 60)
        ts = dt.strftime("%Y-%m-%d %H:%M:%S")
        ref = f"TXN{dt.strftime('%Y%m%d')}{txn_counter:06d}"

        if ttype in ("deposit", "transfer_in"):
            balances[acct_num] = round(balances[acct_num] + amount, 2)
        else:
            balances[acct_num] = round(balances[acct_num] - amount, 2)

        conn.execute(
            """
            INSERT INTO transactions (
                reference_id, account_id, related_account_id, counterparty_account,
                transaction_type, amount, balance_after, description, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'completed', ?)
            """,
            (
                ref,
                acct_ids[acct_num],
                acct_ids[related_num] if related_num else None,
                related_num,
                ttype,
                round(amount, 2),
                balances[acct_num],
                desc,
                ts,
            ),
        )

    def add_transfer(src, dst, amount, desc, days_ago):
        add_txn(src, "transfer_out", amount, f"Transfer to {dst} - {desc}", days_ago, dst)
        add_txn(dst, "transfer_in", amount, f"Received from {src} - {desc}", days_ago, src)

    # Spread realistic transactions over the past ~5.5 months
    # Month -5
    add_txn("100202600001", "deposit", 45000.00, "Initial Opening Deposit & Salary Credit", 155)
    add_txn("100202600003", "deposit", 38000.00, "Initial Opening Deposit", 145)
    add_txn("100202600004", "deposit", 95000.00, "Business Capital Deposit", 136)
    add_txn("100202600001", "withdrawal", 6500.00, "ATM Cash Withdrawal - MG Road", 142)

    # Month -4
    add_txn("100202600002", "deposit", 62000.00, "Freelance Project Payment", 126)
    add_txn("100202600005", "deposit", 28000.00, "Opening Deposit & Scholarship", 120)
    add_txn("100202600006", "deposit", 52000.00, "Salary Credit", 106)
    add_transfer("100202600004", "100202600001", 12500.00, "Consulting Invoice #104", 112)
    add_txn("100202600003", "withdrawal", 4200.00, "Cash Withdrawal - Branch Counter", 104)

    # Month -3
    add_txn("100202600001", "deposit", 42000.00, "Monthly Salary Credit", 88)
    add_txn("100202600003", "deposit", 26000.00, "Salary Credit", 85)
    add_txn("100202600004", "deposit", 78000.00, "Client Retainer Payment", 80)
    add_txn("100202600005", "withdrawal", 3500.00, "ATM Cash Withdrawal", 77)
    add_transfer("100202600001", "100202600003", 8000.00, "Shared Travel Reimbursement", 74)
    add_txn("100202600002", "withdrawal", 11000.00, "Office Supplies Purchase", 70)

    # Month -2
    add_txn("100202600001", "deposit", 44000.00, "Monthly Salary Credit", 58)
    add_txn("100202600006", "deposit", 35000.00, "Bonus & Incentives Credit", 55)
    add_txn("100202600004", "withdrawal", 22000.00, "Vendor Cash Settlement", 52)
    add_transfer("100202600006", "100202600005", 5500.00, "Books & Tuition Help", 48)
    add_txn("100202600003", "deposit", 19500.00, "FD Interest Payout", 44)
    add_transfer("100202600002", "100202600004", 15000.00, "Equipment Advance", 41)

    # Month -1
    add_txn("100202600001", "deposit", 46000.00, "Monthly Salary Credit", 28)
    add_txn("100202600003", "deposit", 27500.00, "Monthly Salary Credit", 25)
    add_txn("100202600005", "deposit", 18000.00, "Internship Stipend", 22)
    add_txn("100202600004", "deposit", 64000.00, "Quarterly Sales Collection", 19)
    add_txn("100202600001", "withdrawal", 8000.00, "ATM Cash Withdrawal", 16)
    add_transfer("100202600001", "100202600002", 10000.00, "Internal Savings to Current", 14)

    # Current month (recent activity)
    add_txn("100202600006", "withdrawal", 7500.00, "Cash Withdrawal - Bandra ATM", 9)
    add_transfer("100202600003", "100202600001", 4500.00, "Dinner Split Settlement", 7)
    add_txn("100202600001", "deposit", 15000.00, "Cash Deposit - Main Branch", 5)
    add_txn("100202600004", "withdrawal", 14000.00, "Petty Cash Withdrawal", 3)
    add_transfer("100202600001", "100202600005", 3200.00, "Monthly Support", 2)
    add_txn("100202600005", "deposit", 9000.00, "Part-time Lab Assistant Pay", 1)

    # Persist final computed balances into accounts table
    for acct_num, bal in balances.items():
        conn.execute(
            "UPDATE accounts SET balance = ? WHERE account_number = ?",
            (round(bal, 2), acct_num),
        )

    # Demo Beneficiaries
    beneficiaries = [
        (customer_ids["CUST1001"], "Priya", "Priya Patel", "100202600003", "ApexTrust Bank", Config.BANK_IFSC),
        (customer_ids["CUST1001"], "Sneha", "Sneha Iyer", "100202600005", "ApexTrust Bank", Config.BANK_IFSC),
        (customer_ids["CUST1001"], "My Current", "Aarav Sharma", "100202600002", "ApexTrust Bank", Config.BANK_IFSC),
        (customer_ids["CUST1002"], "Aarav", "Aarav Sharma", "100202600001", "ApexTrust Bank", Config.BANK_IFSC),
        (customer_ids["CUST1003"], "Aarav Consulting", "Aarav Sharma", "100202600001", "ApexTrust Bank", Config.BANK_IFSC),
        (customer_ids["CUST1005"], "Sneha", "Sneha Iyer", "100202600005", "ApexTrust Bank", Config.BANK_IFSC),
    ]
    for b in beneficiaries:
        conn.execute(
            """
            INSERT OR IGNORE INTO beneficiaries (
                customer_id, nickname, beneficiary_name, account_number, bank_name, ifsc_code
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            b,
        )
