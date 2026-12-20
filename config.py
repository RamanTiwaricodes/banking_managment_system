"""Configuration settings for the Banking Management System."""

import os
from datetime import timedelta

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE_DIR = os.path.join(BASE_DIR, "database")
REPORTS_DIR = os.path.join(BASE_DIR, "reports")


class Config:
    """Base application configuration."""

    APP_NAME = "ApexTrust Bank"
    APP_TAGLINE = "Digital Banking Management System"
    BANK_IFSC = "APXT0001001"
    BANK_BRANCH = "Main Branch, Academic Plaza"
    BRANCH_CODE = "APX001"

    SECRET_KEY = os.environ.get("SECRET_KEY", "apextrust-bca-minor-project-secret-key-2026-change-in-prod")
    DATABASE_PATH = os.environ.get("DATABASE_PATH", os.path.join(DATABASE_DIR, "banking.db"))

    # Session & security settings
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"

    # CSRF protection
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600

    # Banking rules
    MIN_TRANSACTION_AMOUNT = 1.00
    MAX_SINGLE_TRANSACTION = 500000.00
    MAX_DAILY_TRANSFER = 1000000.00
    INITIAL_SAVINGS_MIN = 500.00
    INITIAL_CURRENT_MIN = 1000.00

    # Pagination
    ITEMS_PER_PAGE = 10


class TestConfig(Config):
    """Testing configuration using isolated settings."""

    TESTING = True
    WTF_CSRF_ENABLED = True
