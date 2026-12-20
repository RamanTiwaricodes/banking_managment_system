"""Customer dashboard, profile management, password change, accounts, and beneficiaries."""

from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from models.customer import CustomerModel
from models.account import AccountModel
from models.transaction import TransactionModel
from models.beneficiary import BeneficiaryModel
from utils.decorators import customer_required
from utils.validators import (
    validate_name, validate_email, validate_phone, validate_password,
    validate_account_type, validate_account_number, validate_ifsc, sanitize_text
)

customer_bp = Blueprint("customer", __name__, url_prefix="/customer")


@customer_bp.route("/dashboard")
@customer_required
def dashboard():
    cid = session["user_id"]
    customer = CustomerModel.get_by_id(cid)
    accounts = AccountModel.get_by_customer(cid)
    total_balance = round(sum(a["balance"] for a in accounts if a["status"] == "active"), 2)
    primary_account = next((a for a in accounts if a["status"] == "active"), accounts[0] if accounts else None)
    recent_txns, total_txns = TransactionModel.query(customer_id=cid, page=1, per_page=6)
    monthly_data = TransactionModel.get_monthly_chart_data(months=6, customer_id=cid)
    return render_template(
        "customer_dashboard.html",
        customer=customer,
        accounts=accounts,
        primary_account=primary_account,
        total_balance=total_balance,
        recent_txns=recent_txns,
        total_txns=total_txns,
        monthly_data=monthly_data,
    )


@customer_bp.route("/accounts")
@customer_required
def accounts():
    cid = session["user_id"]
    rows = AccountModel.get_by_customer(cid)
    return render_template(
        "accounts.html",
        is_admin=False,
        accounts=rows,
        customers=[],
        search="",
        status="",
        account_type="",
        page=1,
        total=len(rows),
        total_pages=1,
    )


@customer_bp.route("/accounts/apply", methods=["POST"])
@customer_required
def apply_account():
    cid = session["user_id"]
    account_type, err = validate_account_type(request.form.get("account_type"))
    if err:
        flash(err, "danger")
        return redirect(url_for("customer.accounts"))
    acct_num, err = AccountModel.create_account(cid, account_type, status="pending", initial_balance=0.0)
    if err:
        flash(err, "danger")
    else:
        flash(f"Your new {account_type} account application ({acct_num}) has been submitted for approval.", "success")
    return redirect(url_for("customer.accounts"))


@customer_bp.route("/profile", methods=["GET", "POST"])
@customer_required
def profile():
    cid = session["user_id"]
    customer = CustomerModel.get_by_id(cid)
    if request.method == "POST":
        full_name, err = validate_name(request.form.get("full_name"))
        if err:
            flash(err, "danger")
            return redirect(url_for("customer.profile"))
        email, err = validate_email(request.form.get("email"))
        if err:
            flash(err, "danger")
            return redirect(url_for("customer.profile"))
        phone, err = validate_phone(request.form.get("phone"))
        if err:
            flash(err, "danger")
            return redirect(url_for("customer.profile"))

        address = sanitize_text(request.form.get("address"), 200)
        city = sanitize_text(request.form.get("city"), 60)
        dob = sanitize_text(request.form.get("date_of_birth"), 20) or None

        ok, err = CustomerModel.update(
            cid, full_name, email, phone, address, city=city, date_of_birth=dob
        )
        if ok:
            session["full_name"] = full_name
            session["email"] = email
            flash("Your profile has been updated successfully.", "success")
        else:
            flash(err or "Could not update profile.", "danger")
        return redirect(url_for("customer.profile"))

    accounts = AccountModel.get_by_customer(cid)
    return render_template("profile.html", customer=customer, accounts=accounts)


@customer_bp.route("/profile/password", methods=["POST"])
@customer_required
def change_password():
    cid = session["user_id"]
    current_pw = request.form.get("current_password", "")
    new_pw = request.form.get("new_password", "")
    confirm_pw = request.form.get("confirm_password", "")

    if not current_pw or not new_pw:
        flash("Please complete all password fields.", "danger")
        return redirect(url_for("customer.profile"))
    pw_err = validate_password(new_pw)
    if pw_err:
        flash(pw_err, "danger")
        return redirect(url_for("customer.profile"))
    if new_pw != confirm_pw:
        flash("New password and confirmation do not match.", "danger")
        return redirect(url_for("customer.profile"))

    ok, err = CustomerModel.change_password(cid, current_pw, new_pw)
    if ok:
        flash("Password changed successfully.", "success")
    else:
        flash(err or "Failed to change password.", "danger")
    return redirect(url_for("customer.profile"))


@customer_bp.route("/beneficiaries", methods=["GET", "POST"])
@customer_required
def beneficiaries():
    cid = session["user_id"]
    if request.method == "POST":
        nickname = sanitize_text(request.form.get("nickname"), 40)
        b_name, err = validate_name(request.form.get("beneficiary_name"), "Beneficiary name")
        if not nickname:
            flash("Please provide a short nickname.", "danger")
            return redirect(url_for("customer.beneficiaries"))
        if err:
            flash(err, "danger")
            return redirect(url_for("customer.beneficiaries"))
        acct_num, err = validate_account_number(request.form.get("account_number"))
        if err:
            flash(err, "danger")
            return redirect(url_for("customer.beneficiaries"))
        ifsc, err = validate_ifsc(request.form.get("ifsc_code", "APXT0001001"))
        if err:
            flash(err, "danger")
            return redirect(url_for("customer.beneficiaries"))

        ok, err = BeneficiaryModel.add(cid, nickname, b_name, acct_num, "ApexTrust Bank", ifsc)
        if ok:
            flash(f"Beneficiary '{nickname}' ({acct_num}) saved successfully.", "success")
        else:
            flash(err or "Could not add beneficiary.", "danger")
        return redirect(url_for("customer.beneficiaries"))

    rows = BeneficiaryModel.get_by_customer(cid)
    return render_template("beneficiaries.html", beneficiaries=rows)


@customer_bp.route("/beneficiaries/<int:beneficiary_id>/delete", methods=["POST"])
@customer_required
def delete_beneficiary(beneficiary_id):
    cid = session["user_id"]
    ok, err = BeneficiaryModel.delete(beneficiary_id, cid)
    if ok:
        flash("Beneficiary removed.", "success")
    else:
        flash(err or "Beneficiary not found.", "danger")
    return redirect(url_for("customer.beneficiaries"))
