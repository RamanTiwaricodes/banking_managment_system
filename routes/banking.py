"""Core banking operations: deposit, withdraw, transfer, history, receipts, statements."""

from math import ceil
from datetime import datetime
from flask import (
    Blueprint, render_template, request, redirect, url_for,
    session, flash, send_file, abort
)
from config import Config
from models.account import AccountModel
from models.transaction import TransactionModel
from models.beneficiary import BeneficiaryModel
from utils.decorators import customer_required, login_required
from utils.validators import validate_amount, validate_account_number, sanitize_text
from utils.pdf_generator import generate_transaction_receipt_pdf, generate_statement_pdf

banking_bp = Blueprint("banking", __name__, url_prefix="/banking")


@banking_bp.route("/operations")
@customer_required
def operations():
    cid = session["user_id"]
    tab = request.args.get("tab", "deposit")
    if tab not in ("deposit", "withdraw", "transfer"):
        tab = "deposit"
    prefill_to = request.args.get("to", "").strip()
    accounts = AccountModel.get_by_customer(cid)
    active_accounts = [a for a in accounts if a["status"] == "active"]
    beneficiaries = BeneficiaryModel.get_by_customer(cid)
    return render_template(
        "banking_ops.html",
        tab=tab,
        accounts=active_accounts,
        all_accounts=accounts,
        beneficiaries=beneficiaries,
        prefill_to=prefill_to,
    )


@banking_bp.route("/deposit", methods=["POST"])
@customer_required
def deposit():
    cid = session["user_id"]
    account_id = request.form.get("account_id", type=int)
    amount, err = validate_amount(request.form.get("amount"))
    description = sanitize_text(request.form.get("description") or "Cash Deposit", 180)

    if not account_id:
        flash("Please select a bank account.", "danger")
        return redirect(url_for("banking.operations", tab="deposit"))
    if err:
        flash(err, "danger")
        return redirect(url_for("banking.operations", tab="deposit"))

    result, err = TransactionModel.deposit(account_id, cid, amount, description)
    if err:
        flash(err, "danger")
    else:
        flash(
            f"Deposited ₹{amount:,.2f} into {result['account_number']}. "
            f"Ref: {result['reference_id']} | New Balance: ₹{result['balance_after']:,.2f}",
            "success",
        )
    return redirect(url_for("banking.operations", tab="deposit"))


@banking_bp.route("/withdraw", methods=["POST"])
@customer_required
def withdraw():
    cid = session["user_id"]
    account_id = request.form.get("account_id", type=int)
    amount, err = validate_amount(request.form.get("amount"))
    description = sanitize_text(request.form.get("description") or "Cash Withdrawal", 180)

    if not account_id:
        flash("Please select a bank account.", "danger")
        return redirect(url_for("banking.operations", tab="withdraw"))
    if err:
        flash(err, "danger")
        return redirect(url_for("banking.operations", tab="withdraw"))

    result, err = TransactionModel.withdraw(account_id, cid, amount, description)
    if err:
        flash(err, "danger")
    else:
        flash(
            f"Withdrew ₹{amount:,.2f} from {result['account_number']}. "
            f"Ref: {result['reference_id']} | New Balance: ₹{result['balance_after']:,.2f}",
            "success",
        )
    return redirect(url_for("banking.operations", tab="withdraw"))


@banking_bp.route("/transfer", methods=["POST"])
@customer_required
def transfer():
    cid = session["user_id"]
    source_id = request.form.get("source_account_id", type=int)
    target_acct, err = validate_account_number(request.form.get("target_account_number"))
    description = sanitize_text(request.form.get("description") or "Fund Transfer", 160)

    if not source_id:
        flash("Please select a source account.", "danger")
        return redirect(url_for("banking.operations", tab="transfer"))
    if err:
        flash(err, "danger")
        return redirect(url_for("banking.operations", tab="transfer"))

    amount, err = validate_amount(request.form.get("amount"))
    if err:
        flash(err, "danger")
        return redirect(url_for("banking.operations", tab="transfer"))

    result, err = TransactionModel.transfer(source_id, cid, target_acct, amount, description)
    if err:
        flash(err, "danger")
    else:
        flash(
            f"Transferred ₹{amount:,.2f} to {result['recipient_name']} ({result['target_account']}). "
            f"Ref: {result['reference_id']} | New Balance: ₹{result['balance_after']:,.2f}",
            "success",
        )
    return redirect(url_for("banking.operations", tab="transfer"))


@banking_bp.route("/transactions")
@customer_required
def transactions():
    cid = session["user_id"]
    search = request.args.get("search", "").strip()
    txn_type = request.args.get("type", "").strip()
    account_id = request.args.get("account_id", type=int)
    date_from = request.args.get("date_from", "").strip()
    date_to = request.args.get("date_to", "").strip()
    page = max(1, request.args.get("page", 1, type=int))
    per_page = Config.ITEMS_PER_PAGE

    accounts = AccountModel.get_by_customer(cid)
    rows, total = TransactionModel.query(
        customer_id=cid, account_id=account_id, search=search,
        txn_type=txn_type, date_from=date_from, date_to=date_to,
        page=page, per_page=per_page,
    )
    total_pages = max(1, ceil(total / per_page))
    return render_template(
        "transactions.html",
        is_admin=False,
        transactions=rows,
        accounts=accounts,
        search=search,
        txn_type=txn_type,
        account_id=account_id,
        date_from=date_from,
        date_to=date_to,
        page=page,
        total=total,
        total_pages=total_pages,
    )


@banking_bp.route("/receipt/<reference_id>")
@login_required
def receipt(reference_id):
    """Download a PDF receipt for a single authorized transaction."""
    txn = TransactionModel.get_by_reference(reference_id)
    if not txn:
        abort(404)
    if session.get("role") == "customer" and txn["customer_id"] != session["user_id"]:
        abort(403)
    pdf_buf = generate_transaction_receipt_pdf(txn)
    return send_file(
        pdf_buf,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"receipt_{txn['reference_id']}.pdf",
    )


@banking_bp.route("/statement/pdf")
@customer_required
def statement_pdf():
    """Download filtered PDF account statement for the logged-in customer."""
    cid = session["user_id"]
    account_id = request.args.get("account_id", type=int)
    txn_type = request.args.get("type", "").strip()
    date_from = request.args.get("date_from", "").strip()
    date_to = request.args.get("date_to", "").strip()

    account_info = None
    if account_id:
        acct = AccountModel.get_by_id(account_id)
        if not acct or acct["customer_id"] != cid:
            abort(403)
        account_info = acct
    else:
        cust_accts = AccountModel.get_by_customer(cid)
        if cust_accts:
            account_info = AccountModel.get_by_id(cust_accts[0]["id"])

    txns = TransactionModel.get_all_for_export(
        customer_id=cid, account_id=account_id, txn_type=txn_type,
        date_from=date_from, date_to=date_to,
    )
    subtitle = f"Period: {date_from or 'Opening'} to {date_to or datetime.now().strftime('%Y-%m-%d')}"
    pdf_buf = generate_statement_pdf("Account Statement", subtitle, txns, account_info=account_info)
    return send_file(
        pdf_buf,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"account_statement_{datetime.now().strftime('%Y%m%d')}.pdf",
    )
