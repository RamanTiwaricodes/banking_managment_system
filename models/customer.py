"""Customer CRUD, authentication, and profile management model."""

from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db_connection, generate_customer_code, generate_account_number
from config import Config


class CustomerModel:
    """Data access layer for customer records."""

    @staticmethod
    def authenticate(email: str, password: str):
        email = (email or "").strip().lower()
        conn = get_db_connection()
        try:
            row = conn.execute(
                "SELECT * FROM customers WHERE LOWER(email) = ?",
                (email,),
            ).fetchone()
            if not row:
                return None, "Invalid email address or password."
            if row["status"] != "active":
                return None, f"Your account is currently {row['status']}. Please contact the bank administrator."
            if not check_password_hash(row["password_hash"], password):
                return None, "Invalid email address or password."
            return dict(row), None
        finally:
            conn.close()

    @staticmethod
    def create(full_name, email, phone, address, password, city="", date_of_birth=None,
               id_proof_type="Aadhaar", id_proof_number="", account_type=None,
               account_status="pending", initial_balance=0.0):
        """Create a customer and optionally their first bank account atomically."""
        email = email.strip().lower()
        conn = get_db_connection()
        try:
            conn.execute("BEGIN IMMEDIATE")
            if conn.execute("SELECT 1 FROM customers WHERE LOWER(email) = ?", (email,)).fetchone():
                conn.execute("ROLLBACK")
                return None, None, "An account with this email address already exists."
            if conn.execute("SELECT 1 FROM customers WHERE phone = ?", (phone,)).fetchone():
                conn.execute("ROLLBACK")
                return None, None, "An account with this phone number already exists."

            code = generate_customer_code(conn)
            pw_hash = generate_password_hash(password)
            cur = conn.execute(
                """
                INSERT INTO customers (
                    customer_code, full_name, email, phone, address, city,
                    date_of_birth, id_proof_type, id_proof_number, password_hash, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
                """,
                (code, full_name, email, phone, address, city, date_of_birth,
                 id_proof_type, id_proof_number, pw_hash),
            )
            customer_id = cur.lastrowid
            account_number = None

            if account_type in ("Savings", "Current"):
                account_number = generate_account_number(conn)
                init_bal = round(max(0.0, float(initial_balance or 0.0)), 2)
                acc_cur = conn.execute(
                    """
                    INSERT INTO accounts (
                        account_number, customer_id, account_type, branch_code, ifsc_code,
                        balance, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (account_number, customer_id, account_type, Config.BRANCH_CODE,
                     Config.BANK_IFSC, init_bal, account_status),
                )
                if init_bal > 0:
                    from database import generate_reference_id
                    conn.execute(
                        """
                        INSERT INTO transactions (
                            reference_id, account_id, transaction_type, amount,
                            balance_after, description, status
                        ) VALUES (?, ?, 'deposit', ?, ?, 'Initial Opening Deposit', 'completed')
                        """,
                        (generate_reference_id(), acc_cur.lastrowid, init_bal, init_bal),
                    )

            conn.execute("COMMIT")
            return customer_id, account_number, None
        except Exception as exc:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            return None, None, f"Unable to create customer: {exc}"
        finally:
            conn.close()

    @staticmethod
    def get_by_id(customer_id: int):
        conn = get_db_connection()
        try:
            row = conn.execute(
                """
                SELECT id, customer_code, full_name, email, phone, address, city,
                       date_of_birth, id_proof_type, id_proof_number, status, created_at, updated_at
                FROM customers WHERE id = ?
                """,
                (customer_id,),
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    @staticmethod
    def get_all(search: str = "", status: str = "", page: int = 1, per_page: int = 10):
        conn = get_db_connection()
        try:
            where = []
            params = []
            if search:
                like = f"%{search.strip()}%"
                where.append("""(
                    c.full_name LIKE ? OR c.email LIKE ? OR c.phone LIKE ?
                    OR c.customer_code LIKE ?
                    OR EXISTS (SELECT 1 FROM accounts a WHERE a.customer_id = c.id AND a.account_number LIKE ?)
                )""")
                params.extend([like, like, like, like, like])
            if status in ("active", "inactive", "suspended"):
                where.append("c.status = ?")
                params.append(status)

            clause = f"WHERE {' AND '.join(where)}" if where else ""
            total = conn.execute(f"SELECT COUNT(*) AS cnt FROM customers c {clause}", params).fetchone()["cnt"]
            offset = (max(1, page) - 1) * per_page

            rows = conn.execute(
                f"""
                SELECT c.id, c.customer_code, c.full_name, c.email, c.phone, c.city, c.address,
                       c.date_of_birth, c.id_proof_type, c.id_proof_number, c.status, c.created_at,
                       COUNT(a.id) AS account_count,
                       COALESCE(SUM(CASE WHEN a.status = 'active' THEN a.balance ELSE 0 END), 0) AS total_balance,
                       GROUP_CONCAT(a.account_number, ', ') AS account_numbers
                FROM customers c
                LEFT JOIN accounts a ON a.customer_id = c.id
                {clause}
                GROUP BY c.id
                ORDER BY c.created_at DESC
                LIMIT ? OFFSET ?
                """,
                params + [per_page, offset],
            ).fetchall()
            return [dict(r) for r in rows], total
        finally:
            conn.close()

    @staticmethod
    def update(customer_id: int, full_name, email, phone, address, city="",
               date_of_birth=None, id_proof_type=None, id_proof_number=None, status=None):
        conn = get_db_connection()
        try:
            email = email.strip().lower()
            existing = conn.execute(
                "SELECT id FROM customers WHERE (LOWER(email) = ? OR phone = ?) AND id != ?",
                (email, phone, customer_id),
            ).fetchone()
            if existing:
                return False, "Another customer already uses this email or phone number."

            fields = [
                "full_name = ?", "email = ?", "phone = ?", "address = ?", "city = ?",
                "date_of_birth = ?", "updated_at = datetime('now', 'localtime')"
            ]
            params = [full_name, email, phone, address, city, date_of_birth]
            if id_proof_type:
                fields.append("id_proof_type = ?")
                params.append(id_proof_type)
            if id_proof_number is not None:
                fields.append("id_proof_number = ?")
                params.append(id_proof_number)
            if status in ("active", "inactive", "suspended"):
                fields.append("status = ?")
                params.append(status)
            params.append(customer_id)

            conn.execute(f"UPDATE customers SET {', '.join(fields)} WHERE id = ?", params)
            return True, None
        finally:
            conn.close()

    @staticmethod
    def update_status(customer_id: int, status: str):
        if status not in ("active", "inactive", "suspended"):
            return False, "Invalid status value."
        conn = get_db_connection()
        try:
            conn.execute(
                "UPDATE customers SET status = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
                (status, customer_id),
            )
            return True, None
        finally:
            conn.close()

    @staticmethod
    def change_password(customer_id: int, current_password: str, new_password: str):
        conn = get_db_connection()
        try:
            row = conn.execute("SELECT password_hash FROM customers WHERE id = ?", (customer_id,)).fetchone()
            if not row:
                return False, "Customer not found."
            if not check_password_hash(row["password_hash"], current_password):
                return False, "Current password is incorrect."
            conn.execute(
                "UPDATE customers SET password_hash = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
                (generate_password_hash(new_password), customer_id),
            )
            return True, None
        finally:
            conn.close()

    @staticmethod
    def delete(customer_id: int):
        conn = get_db_connection()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT id FROM customers WHERE id = ?", (customer_id,)).fetchone()
            if not row:
                conn.execute("ROLLBACK")
                return False, "Customer not found."
            conn.execute("DELETE FROM customers WHERE id = ?", (customer_id,))
            conn.execute("COMMIT")
            return True, None
        except Exception as exc:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            return False, f"Failed to delete customer: {exc}"
        finally:
            conn.close()
