"""Authentication and role-based authorization decorators."""

from functools import wraps
from flask import session, redirect, url_for, flash, request, jsonify


def _is_api_request():
    """Return True if the request expects a JSON response."""
    return "/api/" in request.path or request.headers.get("Accept") == "application/json"


def login_required(view):
    """Ensure any authenticated user (admin or customer) is logged in."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session or "role" not in session:
            if _is_api_request():
                return jsonify({"error": "Authentication required."}), 401
            flash("Please log in to continue.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    """Restrict access strictly to authenticated administrators."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session or session.get("role") != "admin":
            if _is_api_request():
                if "user_id" not in session:
                    return jsonify({"error": "Authentication required."}), 401
                return jsonify({"error": "Administrator access required."}), 403
            if "user_id" in session:
                flash("Unauthorized access. This section is restricted to Administrators.", "danger")
                return redirect(url_for("customer.dashboard"))
            flash("Please log in as an Administrator to continue.", "warning")
            return redirect(url_for("auth.login", role="admin"))
        return view(*args, **kwargs)
    return wrapped


def customer_required(view):
    """Restrict access strictly to authenticated customers."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session or session.get("role") != "customer":
            if _is_api_request():
                return jsonify({"error": "Customer access required."}), 403
            if "user_id" in session:
                flash("That section is reserved for customer accounts.", "warning")
                return redirect(url_for("admin.dashboard"))
            flash("Please log in to access your bank account.", "warning")
            return redirect(url_for("auth.login", role="customer"))
        return view(*args, **kwargs)
    return wrapped
