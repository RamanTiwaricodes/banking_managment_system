"""Comprehensive automated tests for ApexTrust Bank (Banking Management System)."""

import os
import re
import tempfile
import pytest
from app import create_app
from config import Config
from database import get_db_connection


@pytest.fixture
def test_app():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)

    class IsolatedConfig(Config):
        TESTING = True
        DATABASE_PATH = db_path
        WTF_CSRF_ENABLED = False  # Separate test verifies CSRF explicitly

    app = create_app(IsolatedConfig)
    yield app

    if os.path.exists(db_path):
        try:
            os.remove(db_path)
        except OSError:
            pass


@pytest.fixture
def client(test_app):
    return test_app.test_client()


def login_admin(client):
    return client.post("/login", data={"role": "admin", "identifier": "admin", "password": "Admin@123"}, follow_redirects=True)


def login_customer(client, email="aarav.sharma@example.com", password="Bank@123"):
    return client.post("/login", data={"role": "customer", "identifier": email, "password": password}, follow_redirects=True)


def test_landing_and_demo_seeding(test_app, client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"ApexTrust Bank" in resp.data

    conn = get_db_connection(test_app.config["DATABASE_PATH"])
    try:
        assert conn.execute("SELECT COUNT(*) FROM admin").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0] >= 5
        assert conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0] >= 6
        assert conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] >= 20
        # Verify passwords are never stored in plain text
        pw = conn.execute("SELECT password_hash FROM admin WHERE username='admin'").fetchone()[0]
        assert pw != "Admin@123"
        assert ":" in pw or "$" in pw
    finally:
        conn.close()


def test_admin_login_and_dashboard(client):
    bad = client.post("/login", data={"role": "admin", "identifier": "admin", "password": "wrong"}, follow_redirects=True)
    assert b"Invalid administrator" in bad.data

    ok = login_admin(client)
    assert ok.status_code == 200
    assert b"Administrator Dashboard" in ok.data
    assert b"Total Customers" in ok.data
    assert b"Total Deposits" in ok.data

    # Analytics JSON API works
    api = client.get("/admin/api/analytics")
    assert api.status_code == 200
    data = api.get_json()
    assert len(data["monthly"]["labels"]) == 6


def test_customer_registration_approval_and_login(test_app, client):
    resp = client.post("/register", data={
        "full_name": "Meera Joshi",
        "email": "meera.joshi@example.com",
        "phone": "9811223344",
        "address": "10 FC Road, Shivajinagar",
        "city": "Pune",
        "account_type": "Savings",
        "password": "Password1",
        "confirm_password": "Password1",
    }, follow_redirects=True)
    assert b"Registration successful" in resp.data

    # Newly registered customer logs in and sees pending account
    resp = login_customer(client, "meera.joshi@example.com", "Password1")
    assert b"Welcome, Meera" in resp.data

    # Deposit blocked while account is pending
    conn = get_db_connection(test_app.config["DATABASE_PATH"])
    acct_id = conn.execute(
        "SELECT a.id FROM accounts a JOIN customers c ON c.id=a.customer_id WHERE c.email='meera.joshi@example.com'"
    ).fetchone()[0]
    conn.close()

    dep = client.post("/banking/deposit", data={"account_id": acct_id, "amount": "1000"}, follow_redirects=True)
    assert b"pending" in dep.data.lower()

    # Logout, Admin approves account
    client.post("/logout", follow_redirects=True)
    login_admin(client)
    appr = client.post(f"/admin/accounts/{acct_id}/status", data={"status": "active"}, follow_redirects=True)
    assert b"active" in appr.data.lower()

    # Now customer can deposit
    client.post("/logout", follow_redirects=True)
    login_customer(client, "meera.joshi@example.com", "Password1")
    dep_ok = client.post("/banking/deposit", data={"account_id": acct_id, "amount": "2500.50"}, follow_redirects=True)
    assert b"2,500.50" in dep_ok.data


def test_deposit_withdraw_transfer_and_edge_cases(test_app, client):
    login_customer(client)
    conn = get_db_connection(test_app.config["DATABASE_PATH"])
    src = conn.execute("SELECT id, account_number, balance FROM accounts WHERE account_number='100202600001'").fetchone()
    dst = conn.execute("SELECT id, account_number, balance FROM accounts WHERE account_number='100202600003'").fetchone()
    conn.close()

    initial_src = src["balance"]
    initial_dst = dst["balance"]

    # Negative / zero amount rejected
    r_neg = client.post("/banking/deposit", data={"account_id": src["id"], "amount": "-500"}, follow_redirects=True)
    assert b"greater than zero" in r_neg.data
    r_zero = client.post("/banking/withdraw", data={"account_id": src["id"], "amount": "0"}, follow_redirects=True)
    assert b"greater than zero" in r_zero.data

    # Valid deposit
    r_dep = client.post("/banking/deposit", data={"account_id": src["id"], "amount": "5000"}, follow_redirects=True)
    assert b"Deposited" in r_dep.data

    # Valid withdrawal
    r_wd = client.post("/banking/withdraw", data={"account_id": src["id"], "amount": "1200"}, follow_redirects=True)
    assert b"Withdrew" in r_wd.data

    # Insufficient balance withdrawal rejected
    r_over = client.post("/banking/withdraw", data={"account_id": src["id"], "amount": "499999"}, follow_redirects=True)
    assert b"Insufficient balance" in r_over.data

    # Invalid target account transfer rejected
    r_inv = client.post("/banking/transfer", data={
        "source_account_id": src["id"],
        "target_account_number": "999999999999",
        "amount": "100",
    }, follow_redirects=True)
    assert b"does not exist" in r_inv.data

    # Self-transfer rejected
    r_self = client.post("/banking/transfer", data={
        "source_account_id": src["id"],
        "target_account_number": src["account_number"],
        "amount": "100",
    }, follow_redirects=True)
    assert b"same source account" in r_self.data

    # Valid atomic transfer
    r_trf = client.post("/banking/transfer", data={
        "source_account_id": src["id"],
        "target_account_number": dst["account_number"],
        "amount": "2000",
        "description": "Test Transfer",
    }, follow_redirects=True)
    assert b"Transferred" in r_trf.data

    conn = get_db_connection(test_app.config["DATABASE_PATH"])
    new_src = conn.execute("SELECT balance FROM accounts WHERE id=?", (src["id"],)).fetchone()[0]
    new_dst = conn.execute("SELECT balance FROM accounts WHERE id=?", (dst["id"],)).fetchone()[0]
    conn.close()

    assert round(new_src, 2) == round(initial_src + 5000 - 1200 - 2000, 2)
    assert round(new_dst, 2) == round(initial_dst + 2000, 2)


def test_unauthorized_access_and_logout(client):
    # Unauthenticated blocked
    assert client.get("/admin/dashboard").status_code == 302
    assert client.get("/customer/dashboard").status_code == 302
    assert client.get("/admin/api/analytics").status_code == 401

    # Customer cannot access Admin panel
    login_customer(client)
    resp = client.get("/admin/dashboard", follow_redirects=True)
    assert b"Unauthorized access" in resp.data
    assert client.get("/admin/api/analytics").status_code == 403

    # Logout works
    client.post("/logout", follow_redirects=True)
    assert client.get("/customer/dashboard").status_code == 302


def test_pdfs_reports_and_csv(test_app, client):
    login_customer(client)
    conn = get_db_connection(test_app.config["DATABASE_PATH"])
    ref = conn.execute(
        "SELECT t.reference_id FROM transactions t JOIN accounts a ON a.id=t.account_id WHERE a.account_number='100202600001' LIMIT 1"
    ).fetchone()[0]
    other_ref = conn.execute(
        "SELECT t.reference_id FROM transactions t JOIN accounts a ON a.id=t.account_id WHERE a.account_number='100202600004' LIMIT 1"
    ).fetchone()[0]
    conn.close()

    # Customer can download own receipt
    pdf = client.get(f"/banking/receipt/{ref}")
    assert pdf.status_code == 200
    assert pdf.mimetype == "application/pdf"
    assert pdf.data.startswith(b"%PDF")

    # Customer CANNOT download another customer's receipt
    assert client.get(f"/banking/receipt/{other_ref}").status_code == 403

    # Customer statement PDF
    stmt = client.get("/banking/statement/pdf")
    assert stmt.status_code == 200
    assert stmt.data.startswith(b"%PDF")

    # Admin PDF & CSV reports
    client.post("/logout")
    login_admin(client)
    rep_pdf = client.get("/admin/reports/export/pdf")
    assert rep_pdf.status_code == 200
    assert rep_pdf.data.startswith(b"%PDF")

    rep_csv = client.get("/admin/reports/export/csv")
    assert rep_csv.status_code == 200
    assert b"Reference ID" in rep_csv.data


def test_csrf_protection_enabled():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)

    class StrictConfig(Config):
        TESTING = True
        DATABASE_PATH = db_path
        WTF_CSRF_ENABLED = True

    app = create_app(StrictConfig)
    c = app.test_client()
    # POST without CSRF token must be rejected
    resp = c.post("/login", data={"role": "admin", "identifier": "admin", "password": "Admin@123"})
    assert resp.status_code == 400
    # Valid CSRF token succeeds
    page = c.get("/login")
    match = re.search(rb'name="csrf_token"\s+value="([^"]+)"', page.data)
    assert match is not None
    ok = c.post("/login", data={
        "csrf_token": match.group(1).decode(),
        "role": "admin",
        "identifier": "admin",
        "password": "Admin@123",
    }, follow_redirects=True)
    assert b"Administrator Dashboard" in ok.data
    try:
        os.remove(db_path)
    except OSError:
        pass


def test_sql_injection_neutralized_and_404(client):
    login_admin(client)
    resp = client.get("/admin/customers?search=' OR '1'='1")
    assert resp.status_code == 200
    assert b"No customers match your search" in resp.data
    assert client.get("/this-page-does-not-exist").status_code == 404


def test_profile_password_and_beneficiary(client):
    login_customer(client)
    upd = client.post("/customer/profile", data={
        "full_name": "Aarav Sharma",
        "email": "aarav.sharma@example.com",
        "phone": "9876543210",
        "address": "99 Indiranagar 100ft Rd",
        "city": "Bengaluru",
        "date_of_birth": "1999-04-12",
    }, follow_redirects=True)
    assert b"updated successfully" in upd.data

    # Change password and re-login
    cp = client.post("/customer/profile/password", data={
        "current_password": "Bank@123",
        "new_password": "NewBank@456",
        "confirm_password": "NewBank@456",
    }, follow_redirects=True)
    assert b"changed successfully" in cp.data

    # Add beneficiary
    ben = client.post("/customer/beneficiaries", data={
        "nickname": "Kabir",
        "beneficiary_name": "Kabir Mehta",
        "account_number": "100202600006",
        "ifsc_code": "APXT0001001",
    }, follow_redirects=True)
    assert b"saved successfully" in ben.data
