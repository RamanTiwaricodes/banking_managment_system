"""Administrator dashboard, customer management, account approvals, and reports."""

import csv
from io import StringIO
from math import ceil
from datetime import datetime
from flask import (
    Blueprint, render_template, request, redirect, url_for,
    flash, jsonify, send_file, Response
)
from config import Config
from models.admin import AdminModel
from models.customer import CustomerModel
from models.account import AccountModel
from models.transaction import TransactionModel
from utils.decorators import admin_required
from utils.validators import (
    validate_name, validate_email, validate_phone,
    validate_password, validate_account_type, validate_amount, sanitize_text
)
from utils.pdf_generator import generate_statement_pdf

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@admin_required
def dashboard():
    stats = AdminModel.get_dashboard_stats()
    recent_txns, _ = TransactionModel.query(page=1, per_page=8)
    pending_accounts, _ = AccountModel.get_all(status="pending", page=1, per_page=5)
    monthly_data = TransactionModel.get_monthly_chart_data(months=6)
    type_data = TransactionModel.get_type_breakdown()
    return render_template(
        "admin_dashboard.html",
        stats=stats,
        recent_txns=recent_txns,
        pending_accounts=pending_accounts,
        monthly_data=monthly_data,
        type_data=type_data,
    )


@admin_bp.route("/api/analytics")
@admin_required
def analytics_api():
    """JSON endpoint powering dynamic dashboard charts."""
    return jsonify({
        "monthly": TransactionModel.get_monthly_chart_data(months=6),
        "breakdown": TransactionModel.get_type_breakdown(),
        "stats": AdminModel.get_dashboard_stats(),
    })


@admin_bp.route("/customers")
@admin_required
def customers():
    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()
    page = max(1, request.args.get("page", 1, type=int))
    per_page = Config.ITEMS_PER_PAGE
    rows, total = CustomerModel.get_all(search=search, status=status, page=page, per_page=per_page)
    total_pages = max(1, ceil(total / per_page))
    return render_template(
        "customers.html",
        customers=rows,
        search=search,
        status=status,
        page=page,
        total=total,
        total_pages=total_pages,
    )


@admin_bp.route("/customers/add", methods=["POST"])
@admin_required
def add_customer():
    full_name, err = validate_name(request.form.get("full_name"))
    if err:
        flash(err, "danger")
        return redirect(url_for("admin.customers"))

    email, err = validate_email(request.form.get("email"))
    if err:
        flash(err, "danger")
        return redirect(url_for("admin.customers"))

    phone, err = validate_phone(request.form.get("phone"))
    if err:
        flash(err, "danger")
        return redirect(url_for("admin.customers"))

    password = request.form.get("password", "")
    pw_err = validate_password(password)
    if pw_err:
        flash(pw_err, "danger")
        return redirect(url_for("admin.customers"))

    address = sanitize_text(request.form.get("address"), 200)
    city = sanitize_text(request.form.get("city"), 60)
    dob = sanitize_text(request.form.get("date_of_birth"), 20) or None
    id_type = sanitize_text(request.form.get("id_proof_type"), 30) or "Aadhaar"
    id_num = sanitize_text(request.form.get("id_proof_number"), 40)
    account_type, err = validate_account_type(request.form.get("account_type", "Savings"))
    if err:
        flash(err, "danger")
        return redirect(url_for("admin.customers"))

    raw_opening = request.form.get("initial_balance", "0").strip() or "0"
    initial_balance = 0.0
    if raw_opening != "0" and raw_opening != "0.0" and raw_opening != "0.00":
        initial_balance, err = validate_amount(raw_opening, min_amount=0.0)
        if err:
            flash(err, "danger")
            return redirect(url_for("admin.customers"))

    _, acct_num, err = CustomerModel.create(
        full_name=full_name,
        email=email,
        phone=phone,
        address=address or "Not Provided",
        password=password,
        city=city,
        date_of_birth=dob,
        id_proof_type=id_type,
        id_proof_number=id_num,
        account_type=account_type,
        account_status="active",
        initial_balance=initial_balance,
    )
    if err:
        flash(err, "danger")
    else:
        flash(f"Customer '{full_name}' added with active {account_type} account {acct_num}.", "success")
    return redirect(url_for("admin.customers"))


@admin_bp.route("/customers/<int:customer_id>/edit", methods=["POST"])
@admin_required
def edit_customer(customer_id):
    full_name, err = validate_name(request.form.get("full_name"))
    if err:
        flash(err, "danger")
        return redirect(url_for("admin.customers"))
    email, err = validate_email(request.form.get("email"))
    if err:
        flash(err, "danger")
        return redirect(url_for("admin.customers"))
    phone, err = validate_phone(request.form.get("phone"))
    if err:
        flash(err, "danger")
        return redirect(url_for("admin.customers"))

    address = sanitize_text(request.form.get("address"), 200)
    city = sanitize_text(request.form.get("city"), 60)
    dob = sanitize_text(request.form.get("date_of_birth"), 20) or None
    status = request.form.get("status", "active")
    ok, err = CustomerModel.update(
        customer_id, full_name, email, phone, address, city=city,
        date_of_birth=dob, status=status
    )
    if ok:
        flash(f"Customer '{full_name}' updated successfully.", "success")
    else:
        flash(err or "Failed to update customer.", "danger")
    return redirect(url_for("admin.customers"))


@admin_bp.route("/customers/<int:customer_id>/status", methods=["POST"])
@admin_required
def toggle_customer_status(customer_id):
    new_status = request.form.get("status", "inactive")
    ok, err = CustomerModel.update_status(customer_id, new_status)
    if ok:
        flash(f"Customer status updated to {new_status}.", "success")
    else:
        flash(err or "Could not update status.", "danger")
    return redirect(url_for("admin.customers"))


@admin_bp.route("/customers/<int:customer_id>/delete", methods=["POST"])
@admin_required
def delete_customer(customer_id):
    ok, err = CustomerModel.delete(customer_id)
    if ok:
        flash("Customer and linked records deleted successfully.", "success")
    else:
        flash(err or "Could not delete customer.", "danger")
    return redirect(url_for("admin.customers"))


@admin_bp.route("/accounts")
@admin_required
def accounts():
    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()
    account_type = request.args.get("account_type", "").strip()
    page = max(1, request.args.get("page", 1, type=int))
    per_page = Config.ITEMS_PER_PAGE
    rows, total = AccountModel.get_all(
        search=search, status=status, account_type=account_type,
        page=page, per_page=per_page
    )
    all_customers, _ = CustomerModel.get_all(page=1, per_page=500)
    total_pages = max(1, ceil(total / per_page))
    return render_template(
        "accounts.html",
        is_admin=True,
        accounts=rows,
        customers=all_customers,
        search=search,
        status=status,
        account_type=account_type,
        page=page,
        total=total,
        total_pages=total_pages,
    )


@admin_bp.route("/accounts/create", methods=["POST"])
@admin_required
def create_account():
    customer_id = request.form.get("customer_id", type=int)
    account_type, err = validate_account_type(request.form.get("account_type"))
    if not customer_id:
        flash("Please select a valid customer.", "danger")
        return redirect(url_for("admin.accounts"))
    if err:
        flash(err, "danger")
        return redirect(url_for("admin.accounts"))

    raw_bal = request.form.get("initial_balance", "0").strip() or "0"
    init_bal = 0.0
    if raw_bal not in ("0", "0.0", "0.00"):
        init_bal, err = validate_amount(raw_bal, min_amount=0.0)
        if err:
            flash(err, "danger")
            return redirect(url_for("admin.accounts"))

    acct_num, err = AccountModel.create_account(customer_id, account_type, status="active", initial_balance=init_bal)
    if err:
        flash(err, "danger")
    else:
        flash(f"New {account_type} account {acct_num} created and activated.", "success")
    return redirect(url_for("admin.accounts"))


@admin_bp.route("/accounts/<int:account_id>/status", methods=["POST"])
@admin_required
def update_account_status(account_id):
    new_status = request.form.get("status", "")
    ok, err = AccountModel.update_status(account_id, new_status)
    if ok:
        flash(f"Account status updated to '{new_status}'.", "success")
    else:
        flash(err or "Could not update account status.", "danger")
    return redirect(request.referrer or url_for("admin.accounts"))


@admin_bp.route("/transactions")
@admin_required
def transactions():
    search = request.args.get("search", "").strip()
    txn_type = request.args.get("type", "").strip()
    date_from = request.args.get("date_from", "").strip()
    date_to = request.args.get("date_to", "").strip()
    page = max(1, request.args.get("page", 1, type=int))
    per_page = Config.ITEMS_PER_PAGE
    rows, total = TransactionModel.query(
        search=search, txn_type=txn_type, date_from=date_from,
        date_to=date_to, page=page, per_page=per_page
    )
    total_pages = max(1, ceil(total / per_page))
    return render_template(
        "transactions.html",
        is_admin=True,
        transactions=rows,
        accounts=[],
        search=search,
        txn_type=txn_type,
        account_id=None,
        date_from=date_from,
        date_to=date_to,
        page=page,
        total=total,
        total_pages=total_pages,
    )


@admin_bp.route("/reports")
@admin_required
def reports():
    txn_type = request.args.get("type", "").strip()
    date_from = request.args.get("date_from", "").strip()
    date_to = request.args.get("date_to", "").strip()
    txns = TransactionModel.get_all_for_export(txn_type=txn_type, date_from=date_from, date_to=date_to)
    total_credits = sum(t["amount"] for t in txns if t["transaction_type"] in ("deposit", "transfer_in"))
    total_debits = sum(t["amount"] for t in txns if t["transaction_type"] in ("withdrawal", "transfer_out"))
    monthly_data = TransactionModel.get_monthly_chart_data(months=6)
    return render_template(
        "reports.html",
        transactions=txns[:25],
        total_count=len(txns),
        total_credits=round(total_credits, 2),
        total_debits=round(total_debits, 2),
        net_flow=round(total_credits - total_debits, 2),
        txn_type=txn_type,
        date_from=date_from,
        date_to=date_to,
        monthly_data=monthly_data,
    )


@admin_bp.route("/reports/export/<fmt>")
@admin_required
def export_report(fmt):
    txn_type = request.args.get("type", "").strip()
    date_from = request.args.get("date_from", "").strip()
    date_to = request.args.get("date_to", "").strip()
    txns = TransactionModel.get_all_for_export(txn_type=txn_type, date_from=date_from, date_to=date_to)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")

    if fmt == "csv":
        out = StringIO()
        writer = csv.writer(out)
        writer.writerow(["Reference ID", "Date", "Account Number", "Customer", "Type", "Amount (INR)", "Balance After (INR)", "Description", "Status"])
        for t in txns:
            writer.writerow([
                t["reference_id"], t["created_at"], t["account_number"], t["full_name"],
                t["transaction_type"], f"{t['amount']:.2f}", f"{t['balance_after']:.2f}",
                t["description"], t["status"],
            ])
        return Response(
            out.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename=apextrust_report_{stamp}.csv"},
        )

    subtitle = f"Period: {date_from or 'All'} to {date_to or 'Today'}"
    pdf_buf = generate_statement_pdf("Transaction Report", subtitle, txns)
    return send_file(
        pdf_buf,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"apextrust_report_{stamp}.pdf",
    )
