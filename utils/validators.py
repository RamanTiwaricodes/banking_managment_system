"""Server-side input validation utilities for Banking Management System."""

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from config import Config

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
PHONE_REGEX = re.compile(r"^[6-9]\d{9}$")
ACCOUNT_REGEX = re.compile(r"^\d{10,16}$")
IFSC_REGEX = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")


def validate_email(email: str):
    email = (email or "").strip().lower()
    if not email or not EMAIL_REGEX.match(email):
        return None, "Please enter a valid email address."
    return email, None


def validate_phone(phone: str):
    cleaned = re.sub(r"[\s\-+()]", "", (phone or "").strip())
    if cleaned.startswith("91") and len(cleaned) == 12:
        cleaned = cleaned[2:]
    if not re.match(r"^\d{10}$", cleaned):
        return None, "Please enter a valid 10-digit phone number."
    return cleaned, None


def validate_password(password: str):
    if not password or len(password) < 6:
        return "Password must be at least 6 characters long."
    if not re.search(r"[A-Za-z]", password):
        return "Password must include at least one letter."
    if not re.search(r"\d", password):
        return "Password must include at least one number."
    return None


def validate_name(name: str, field_label="Full name"):
    name = (name or "").strip()
    if len(name) < 2 or len(name) > 80:
        return None, f"{field_label} must be between 2 and 80 characters."
    if not re.match(r"^[A-Za-z\s.'\-]+$", name):
        return None, f"{field_label} contains invalid characters."
    return name, None


def validate_amount(raw_amount, min_amount=None, max_amount=None):
    """Validate and round a currency amount strictly using Decimal."""
    min_val = Decimal(str(Config.MIN_TRANSACTION_AMOUNT if min_amount is None else min_amount))
    max_val = Decimal(str(Config.MAX_SINGLE_TRANSACTION if max_amount is None else max_amount))
    try:
        cleaned = str(raw_amount).replace(",", "").strip()
        if not cleaned:
            return None, "Please enter an amount."
        dec = Decimal(cleaned)
    except (InvalidOperation, ValueError, TypeError):
        return None, "Please enter a valid numeric amount."

    if dec.is_nan() or dec.is_infinite():
        return None, "Invalid numeric amount."
    if dec <= 0:
        return None, "Amount must be greater than zero. Negative or zero values are not allowed."
    if dec < min_val:
        return None, f"Minimum allowed amount is ₹{min_val:,.2f}."
    if dec > max_val:
        return None, f"Maximum single transaction limit is ₹{max_val:,.2f}."

    rounded = dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if rounded != dec:
        return None, "Amount can have at most two decimal places."
    return float(rounded), None


def validate_account_number(acct: str):
    cleaned = (acct or "").strip()
    if not ACCOUNT_REGEX.match(cleaned):
        return None, "Account number must contain 10 to 16 digits."
    return cleaned, None


def validate_ifsc(ifsc: str):
    cleaned = (ifsc or "").strip().upper()
    if not IFSC_REGEX.match(cleaned):
        return None, "IFSC code must follow the standard format (e.g., APXT0001001)."
    return cleaned, None


def validate_account_type(account_type: str):
    cleaned = (account_type or "").strip().title()
    if cleaned not in ("Savings", "Current"):
        return None, "Account type must be either Savings or Current."
    return cleaned, None


def sanitize_text(value: str, max_len: int = 200):
    text = (value or "").strip()
    return text[:max_len]
