"""Admin authentication and dashboard summary queries."""

from datetime import datetime
from werkzeug.security import check_password_hash
from database import get_db_connection


class AdminModel:
    """Data access helpers for administrator accounts and stats."""

    @staticmethod
    def authenticate(identifier: str, password: str):
        """Authenticate an admin by username or email."""
        identifier = (identifier or "").strip().lower()
        conn = get_db_connection()
        try:
            row = conn.execute(
                """
                SELECT * FROM admin
                WHERE LOWER(username) = ? OR LOWER(email) = ?
                """,
                (identifier, identifier),
            ).fetchone()
            if row and check_password_hash(row["password_hash"], password):
                conn.execute(
                    "UPDATE admin SET last_login = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
                    (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), row["id"]),
                )
                return dict(row)
            return None
        finally:
            conn.close()

    @staticmethod
    def get_by_id(admin_id: int):
        conn = get_db_connection()
        try:
            row = conn.execute("SELECT id, username, full_name, email, role, last_login, created_at FROM admin WHERE id = ?", (admin_id,)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    @staticmethod
    def get_dashboard_stats():
        """Aggregate high-level KPI metrics for the Admin Dashboard."""
        conn = get_db_connection()
        try:
            total_customers = conn.execute("SELECT COUNT(*) AS cnt FROM customers").fetchone()["cnt"]
            active_customers = conn.execute("SELECT COUNT(*) AS cnt FROM customers WHERE status = 'active'").fetchone()["cnt"]
            total_accounts = conn.execute("SELECT COUNT(*) AS cnt FROM accounts").fetchone()["cnt"]
            pending_accounts = conn.execute("SELECT COUNT(*) AS cnt FROM accounts WHERE status = 'pending'").fetchone()["cnt"]
            active_accounts = conn.execute("SELECT COUNT(*) AS cnt FROM accounts WHERE status = 'active'").fetchone()["cnt"]
            total_balance = conn.execute("SELECT COALESCE(SUM(balance), 0) AS s FROM accounts WHERE status = 'active'").fetchone()["s"]
            total_deposits = conn.execute(
                "SELECT COALESCE(SUM(amount), 0) AS s FROM transactions WHERE transaction_type = 'deposit' AND status = 'completed'"
            ).fetchone()["s"]
            total_withdrawals = conn.execute(
                "SELECT COALESCE(SUM(amount), 0) AS s FROM transactions WHERE transaction_type = 'withdrawal' AND status = 'completed'"
            ).fetchone()["s"]
            total_transfers = conn.execute(
                "SELECT COALESCE(SUM(amount), 0) AS s FROM transactions WHERE transaction_type = 'transfer_out' AND status = 'completed'"
            ).fetchone()["s"]
            total_transactions = conn.execute("SELECT COUNT(*) AS cnt FROM transactions").fetchone()["cnt"]
            return {
                "total_customers": total_customers,
                "active_customers": active_customers,
                "total_accounts": total_accounts,
                "active_accounts": active_accounts,
                "pending_accounts": pending_accounts,
                "total_balance": round(total_balance, 2),
                "total_deposits": round(total_deposits, 2),
                "total_withdrawals": round(total_withdrawals, 2),
                "total_transfers": round(total_transfers, 2),
                "total_transactions": total_transactions,
            }
        finally:
            conn.close()
