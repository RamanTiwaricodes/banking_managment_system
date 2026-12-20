"""Bank account management model."""

from database import get_db_connection, generate_account_number, generate_reference_id
from config import Config


class AccountModel:
    """Data access helpers for Savings and Current bank accounts."""

    @staticmethod
    def create_account(customer_id: int, account_type: str, status: str = "pending", initial_balance: float = 0.0):
        conn = get_db_connection()
        try:
            conn.execute("BEGIN IMMEDIATE")
            cust = conn.execute("SELECT id FROM customers WHERE id = ?", (customer_id,)).fetchone()
            if not cust:
                conn.execute("ROLLBACK")
                return None, "Selected customer does not exist."

            account_number = generate_account_number(conn)
            init_bal = round(max(0.0, float(initial_balance or 0.0)), 2)
            cur = conn.execute(
                """
                INSERT INTO accounts (
                    account_number, customer_id, account_type, branch_code, ifsc_code,
                    balance, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (account_number, customer_id, account_type, Config.BRANCH_CODE,
                 Config.BANK_IFSC, init_bal, status),
            )
            if init_bal > 0:
                conn.execute(
                    """
                    INSERT INTO transactions (
                        reference_id, account_id, transaction_type, amount,
                        balance_after, description, status
                    ) VALUES (?, ?, 'deposit', ?, ?, 'Initial Opening Deposit', 'completed')
                    """,
                    (generate_reference_id(), cur.lastrowid, init_bal, init_bal),
                )
            conn.execute("COMMIT")
            return account_number, None
        except Exception as exc:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            return None, f"Could not create account: {exc}"
        finally:
            conn.close()

    @staticmethod
    def get_by_id(account_id: int):
        conn = get_db_connection()
        try:
            row = conn.execute(
                """
                SELECT a.*, c.full_name, c.email, c.phone, c.customer_code, c.status AS customer_status
                FROM accounts a
                JOIN customers c ON c.id = a.customer_id
                WHERE a.id = ?
                """,
                (account_id,),
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    @staticmethod
    def get_by_number(account_number: str):
        conn = get_db_connection()
        try:
            row = conn.execute(
                """
                SELECT a.*, c.full_name, c.email, c.customer_code, c.status AS customer_status
                FROM accounts a
                JOIN customers c ON c.id = a.customer_id
                WHERE a.account_number = ?
                """,
                (account_number.strip(),),
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    @staticmethod
    def get_by_customer(customer_id: int):
        conn = get_db_connection()
        try:
            rows = conn.execute(
                """
                SELECT * FROM accounts
                WHERE customer_id = ?
                ORDER BY created_at DESC
                """,
                (customer_id,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def get_all(search: str = "", status: str = "", account_type: str = "", page: int = 1, per_page: int = 10):
        conn = get_db_connection()
        try:
            where = []
            params = []
            if search:
                like = f"%{search.strip()}%"
                where.append("(a.account_number LIKE ? OR c.full_name LIKE ? OR c.customer_code LIKE ?)")
                params.extend([like, like, like])
            if status in ("pending", "active", "rejected", "frozen", "closed"):
                where.append("a.status = ?")
                params.append(status)
            if account_type in ("Savings", "Current"):
                where.append("a.account_type = ?")
                params.append(account_type)

            clause = f"WHERE {' AND '.join(where)}" if where else ""
            total = conn.execute(
                f"SELECT COUNT(*) AS cnt FROM accounts a JOIN customers c ON c.id = a.customer_id {clause}",
                params,
            ).fetchone()["cnt"]
            offset = (max(1, page) - 1) * per_page

            rows = conn.execute(
                f"""
                SELECT a.*, c.full_name, c.email, c.customer_code
                FROM accounts a
                JOIN customers c ON c.id = a.customer_id
                {clause}
                ORDER BY CASE a.status WHEN 'pending' THEN 0 ELSE 1 END, a.created_at DESC
                LIMIT ? OFFSET ?
                """,
                params + [per_page, offset],
            ).fetchall()
            return [dict(r) for r in rows], total
        finally:
            conn.close()

    @staticmethod
    def update_status(account_id: int, new_status: str):
        allowed = ("pending", "active", "rejected", "frozen", "closed")
        if new_status not in allowed:
            return False, "Invalid account status."
        conn = get_db_connection()
        try:
            cur = conn.execute(
                "UPDATE accounts SET status = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
                (new_status, account_id),
            )
            if cur.rowcount == 0:
                return False, "Account not found."
            return True, None
        finally:
            conn.close()
