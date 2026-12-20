"""Authentication routes: landing page, login, registration, logout."""

from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from models.admin import AdminModel
from models.customer import CustomerModel
from utils.validators import (
    validate_email,
    validate_phone,
    validate_password,
    validate_name,
    validate_account_type,
    sanitize_text,
)

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/")
def index():
    """Public banking portal landing page."""
    if session.get("role") == "admin":
        return redirect(url_for("admin.dashboard"))
    if session.get("role") == "customer":
        return redirect(url_for("customer.dashboard"))
    return render_template("index.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Unified login supporting both Customer and Administrator roles."""
    if session.get("role") == "admin":
        return redirect(url_for("admin.dashboard"))
    if session.get("role") == "customer":
        return redirect(url_for("customer.dashboard"))

    active_role = request.args.get("role", "customer")
    if active_role not in ("customer", "admin"):
        active_role = "customer"

    if request.method == "POST":
        role = request.form.get("role", "customer")
        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "")
        active_role = role if role in ("customer", "admin") else "customer"

        if not identifier or not password:
            flash("Please enter both your login ID and password.", "danger")
            return render_template("login.html", active_role=active_role, identifier=identifier)

        if role == "admin":
            admin = AdminModel.authenticate(identifier, password)
            if not admin:
                flash("Invalid administrator username/email or password.", "danger")
                return render_template("login.html", active_role="admin", identifier=identifier)
            session.clear()
            session.permanent = True
            session["user_id"] = admin["id"]
            session["role"] = "admin"
            session["full_name"] = admin["full_name"]
            session["email"] = admin["email"]
            session["username"] = admin["username"]
            flash(f"Welcome back, {admin['full_name']}!", "success")
            return redirect(url_for("admin.dashboard"))

        customer, error = CustomerModel.authenticate(identifier, password)
        if error:
            flash(error, "danger")
            return render_template("login.html", active_role="customer", identifier=identifier)

        session.clear()
        session.permanent = True
        session["user_id"] = customer["id"]
        session["role"] = "customer"
        session["full_name"] = customer["full_name"]
        session["email"] = customer["email"]
        session["customer_code"] = customer["customer_code"]
        flash(f"Welcome back, {customer['full_name']}!", "success")
        return redirect(url_for("customer.dashboard"))

    return render_template("login.html", active_role=active_role, identifier="")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Customer self-registration with initial bank account application."""
    if "user_id" in session:
        return redirect(url_for("admin.dashboard" if session.get("role") == "admin" else "customer.dashboard"))

    if request.method == "POST":
        form_data = request.form.to_dict()
        full_name, err = validate_name(form_data.get("full_name"))
        if err:
            flash(err, "danger")
            return render_template("register.html", form_data=form_data)

        email, err = validate_email(form_data.get("email"))
        if err:
            flash(err, "danger")
            return render_template("register.html", form_data=form_data)

        phone, err = validate_phone(form_data.get("phone"))
        if err:
            flash(err, "danger")
            return render_template("register.html", form_data=form_data)

        address = sanitize_text(form_data.get("address"), 200)
        city = sanitize_text(form_data.get("city"), 60)
        if len(address) < 5:
            flash("Please provide your complete residential address.", "danger")
            return render_template("register.html", form_data=form_data)

        account_type, err = validate_account_type(form_data.get("account_type", "Savings"))
        if err:
            flash(err, "danger")
            return render_template("register.html", form_data=form_data)

        password = form_data.get("password", "")
        confirm = form_data.get("confirm_password", "")
        pw_err = validate_password(password)
        if pw_err:
            flash(pw_err, "danger")
            return render_template("register.html", form_data=form_data)
        if password != confirm:
            flash("Passwords do not match.", "danger")
            return render_template("register.html", form_data=form_data)

        dob = sanitize_text(form_data.get("date_of_birth"), 20) or None
        id_type = sanitize_text(form_data.get("id_proof_type"), 30) or "Aadhaar"
        id_num = sanitize_text(form_data.get("id_proof_number"), 40)

        customer_id, acct_number, err = CustomerModel.create(
            full_name=full_name,
            email=email,
            phone=phone,
            address=address,
            password=password,
            city=city,
            date_of_birth=dob,
            id_proof_type=id_type,
            id_proof_number=id_num,
            account_type=account_type,
            account_status="pending",
            initial_balance=0.0,
        )
        if err:
            flash(err, "danger")
            return render_template("register.html", form_data=form_data)

        flash(
            f"Registration successful! Your {account_type} account application ({acct_number}) "
            "has been submitted for administrator approval. You may now log in.",
            "success",
        )
        return redirect(url_for("auth.login", role="customer"))

    return render_template("register.html", form_data={})


@auth_bp.route("/logout", methods=["POST", "GET"])
def logout():
    """Securely clear user session."""
    session.clear()
    flash("You have been logged out securely.", "info")
    return redirect(url_for("auth.login"))
