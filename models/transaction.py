"""Atomic banking transactions, filtering, pagination, and analytics model."""

from datetime import datetime, timedelta
from database import get_db_connection, generate_reference_id


class TransactionModel:
    """Handles safe ACID-compliant banking transactions and reporting queries."""

    @staticmethod
    def deposit(account_id: int, customer_id: int, amount: float, description: str = "Cash Deposit"):
        """Atomically credit funds into an active customer account."""
        if amount <= 0:
            return None, "Deposit amount must be positive."
        conn = get_db_connection()
        try:
            conn.execute("BEGIN IMMEDIATE")
            acct = conn.execute(
                "SELECT * FROM accounts WHERE id = ? AND customer_id = ?",
                (account_id, customer_id),
            ).fetchone()
            if not acct:
                conn.execute("ROLLBACK")
                return None, "Selected bank account was not found."
            if acct["status"] != "active":
                conn.execute("ROLLBACK")
                return None, f"Deposits are not allowed on {acct['status']} accounts."

            new_balance = round(float(acct["balance"]) + float(amount), 2)
            ref_id = generate_reference_id()
            desc = (description or "Cash Deposit").strip()[:200]

            conn.execute(
                "UPDATE accounts SET balance = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
                (new_balance, account_id),
            )
            conn.execute(
                """
                INSERT INTO transactions (
                    reference_id, account_id, transaction_type, amount,
                    balance_after, description, status
                ) VALUES (?, ?, 'deposit', ?, ?, ?, 'completed')
                """,
                (ref_id, account_id, round(amount, 2), new_balance, desc),
            )
            conn.execute("COMMIT")
            return {"reference_id": ref_id, "balance_after": new_balance, "account_number": acct["account_number"]}, None
        except Exception as exc:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            return None, f"Deposit failed: {exc}"
        finally:
            conn.close()

    @staticmethod
    def withdraw(account_id: int, customer_id: int, amount: float, description: str = "Cash Withdrawal"):
        """Atomically debit funds if sufficient balance exists."""
        if amount <= 0:
            return None, "Withdrawal amount must be positive."
        conn = get_db_connection()
        try:
            conn.execute("BEGIN IMMEDIATE")
            acct = conn.execute(
                "SELECT * FROM accounts WHERE id = ? AND customer_id = ?",
                (account_id, customer_id),
            ).fetchone()
            if not acct:
                conn.execute("ROLLBACK")
                return None, "Selected bank account was not found."
            if acct["status"] != "active":
                conn.execute("ROLLBACK")
                return None, f"Withdrawals are not allowed on {acct['status']} accounts."
            if float(acct["balance"]) < float(amount):
                conn.execute("ROLLBACK")
                return None, f"Insufficient balance. Available balance is ₹{float(acct['balance']):,.2f}."

            new_balance = round(float(acct["balance"]) - float(amount), 2)
            ref_id = generate_reference_id()
            desc = (description or "Cash Withdrawal").strip()[:200]

            conn.execute(
                "UPDATE accounts SET balance = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
                (new_balance, account_id),
            )
            conn.execute(
                """
                INSERT INTO transactions (
                    reference_id, account_id, transaction_type, amount,
                    balance_after, description, status
                ) VALUES (?, ?, 'withdrawal', ?, ?, ?, 'completed')
                """,
                (ref_id, account_id, round(amount, 2), new_balance, desc),
            )
            conn.execute("COMMIT")
            return {"reference_id": ref_id, "balance_after": new_balance, "account_number": acct["account_number"]}, None
        except Exception as exc:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            return None, f"Withdrawal failed: {exc}"
        finally:
            conn.close()

    @staticmethod
    def transfer(source_account_id: int, customer_id: int, target_account_number: str,
                 amount: float, description: str = "Fund Transfer"):
        """Atomically transfer funds between two valid active accounts."""
        if amount <= 0:
            return None, "Transfer amount must be positive."
        target_num = (target_account_number or "").strip()
        conn = get_db_connection()
        try:
            conn.execute("BEGIN IMMEDIATE")
            src = conn.execute(
                "SELECT * FROM accounts WHERE id = ? AND customer_id = ?",
                (source_account_id, customer_id),
            ).fetchone()
            if not src:
                conn.execute("ROLLBACK")
                return None, "Source account was not found."
            if src["status"] != "active":
                conn.execute("ROLLBACK")
                return None, f"Transfers are not allowed from a {src['status']} account."

            if src["account_number"] == target_num:
                conn.execute("ROLLBACK")
                return None, "Cannot transfer funds to the same source account."

            dst = conn.execute(
                """
                SELECT a.*, c.full_name AS recipient_name
                FROM accounts a
                JOIN customers c ON c.id = a.customer_id
                WHERE a.account_number = ?
                """,
                (target_num,),
            ).fetchone()
            if not dst:
                conn.execute("ROLLBACK")
                return None, f"Destination account {target_num} does not exist."
            if dst["status"] != "active":
                conn.execute("ROLLBACK")
                return None, f"Destination account {target_num} is currently {dst['status']} and cannot receive funds."

            if float(src["balance"]) < float(amount):
                conn.execute("ROLLBACK")
                return None, f"Insufficient balance. Available balance is ₹{float(src['balance']):,.2f}."

            src_new_bal = round(float(src["balance"]) - float(amount), 2)
            dst_new_bal = round(float(dst["balance"]) + float(amount), 2)
            ref_out = generate_reference_id()
            ref_in = generate_reference_id()
            clean_desc = (description or "Fund Transfer").strip()[:160]

            conn.execute(
                "UPDATE accounts SET balance = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
                (src_new_bal, src["id"]),
            )
            conn.execute(
                "UPDATE accounts SET balance = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
                (dst_new_bal, dst["id"]),
            )
            conn.execute(
                """
                INSERT INTO transactions (
                    reference_id, account_id, related_account_id, counterparty_account,
                    transaction_type, amount, balance_after, description, status
                ) VALUES (?, ?, ?, ?, 'transfer_out', ?, ?, ?, 'completed')
                """,
                (ref_out, src["id"], dst["id"], dst["account_number"], round(amount, 2),
                 src_new_bal, f"Transfer to {dst['account_number']} ({dst['recipient_name']}) - {clean_desc}"),
            )
            conn.execute(
                """
                INSERT INTO transactions (
                    reference_id, account_id, related_account_id, counterparty_account,
                    transaction_type, amount, balance_after, description, status
                ) VALUES (?, ?, ?, ?, 'transfer_in', ?, ?, ?, 'completed')
                """,
                (ref_in, dst["id"], src["id"], src["account_number"], round(amount, 2),
                 dst_new_bal, f"Received from {src['account_number']} - {clean_desc}"),
            )
            conn.execute("COMMIT")
            return {
                "reference_id": ref_out,
                "balance_after": src_new_bal,
                "source_account": src["account_number"],
                "target_account": dst["account_number"],
                "recipient_name": dst["recipient_name"],
            }, None
        except Exception as exc:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            return None, f"Fund transfer failed: {exc}"
        finally:
            conn.close()

    @staticmethod
    def get_by_reference(reference_id: str):
        conn = get_db_connection()
        try:
            row = conn.execute(
                """
                SELECT t.*, a.account_number, a.account_type, a.ifsc_code, a.branch_code,
                       a.customer_id, c.full_name, c.email, c.phone, c.address, c.city, c.customer_code
                FROM transactions t
                JOIN accounts a ON a.id = t.account_id
                JOIN customers c ON c.id = a.customer_id
                WHERE t.reference_id = ?
                """,
                (reference_id,),
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    @staticmethod
    def query(customer_id=None, account_id=None, search="", txn_type="",
              date_from="", date_to="", page=1, per_page=10):
        """Flexible parameterized query supporting admin & customer history, filters, pagination."""
        conn = get_db_connection()
        try:
            where = []
            params = []
            if customer_id is not None:
                where.append("a.customer_id = ?")
                params.append(customer_id)
            if account_id:
                where.append("t.account_id = ?")
                params.append(account_id)
            if txn_type in ("deposit", "withdrawal", "transfer_out", "transfer_in"):
                where.append("t.transaction_type = ?")
                params.append(txn_type)
            if date_from:
                where.append("date(t.created_at) >= date(?)")
                params.append(date_from)
            if date_to:
                where.append("date(t.created_at) <= date(?)")
                params.append(date_to)
            if search:
                like = f"%{search.strip()}%"
                where.append("""(
                    t.reference_id LIKE ? OR t.description LIKE ?
                    OR a.account_number LIKE ? OR c.full_name LIKE ?
                    OR COALESCE(t.counterparty_account, '') LIKE ?
                )""")
                params.extend([like, like, like, like, like])

            clause = f"WHERE {' AND '.join(where)}" if where else ""
            base_sql = """
                FROM transactions t
                JOIN accounts a ON a.id = t.account_id
                JOIN customers c ON c.id = a.customer_id
            """
            total = conn.execute(f"SELECT COUNT(*) AS cnt {base_sql} {clause}", params).fetchone()["cnt"]
            offset = (max(1, page) - 1) * per_page

            rows = conn.execute(
                f"""
                SELECT t.*, a.account_number, a.account_type, c.full_name, c.customer_code
                {base_sql}
                {clause}
                ORDER BY t.created_at DESC, t.id DESC
                LIMIT ? OFFSET ?
                """,
                params + [per_page, offset],
            ).fetchall()
            return [dict(r) for r in rows], total
        finally:
            conn.close()

    @staticmethod
    def get_all_for_export(customer_id=None, account_id=None, txn_type="", date_from="", date_to=""):
        rows, _ = TransactionModel.query(
            customer_id=customer_id,
            account_id=account_id,
            txn_type=txn_type,
            date_from=date_from,
            date_to=date_to,
            page=1,
            per_page=10000,
        )
        return rows

    @staticmethod
    def get_monthly_chart_data(months: int = 6, customer_id=None):
        """Return monthly deposits vs withdrawals/transfers for Chart.js."""
        conn = get_db_connection()
        try:
            now = datetime.now()
            month_keys = []
            labels = []
            for i in range(months - 1, -1, -1):
                year = now.year
                month = now.month - i
                while month <= 0:
                    month += 12
                    year -= 1
                key = f"{year:04d}-{month:02d}"
                month_keys.append(key)
                labels.append(datetime(year, month, 1).strftime("%b %Y"))

            filter_sql = "AND a.customer_id = ?" if customer_id is not None else ""
            params = [customer_id] if customer_id is not None else []

            rows = conn.execute(
                f"""
                SELECT strftime('%Y-%m', t.created_at) AS ym,
                       SUM(CASE WHEN t.transaction_type IN ('deposit', 'transfer_in') THEN t.amount ELSE 0 END) AS inflow,
                       SUM(CASE WHEN t.transaction_type IN ('withdrawal', 'transfer_out') THEN t.amount ELSE 0 END) AS outflow
                FROM transactions t
                JOIN accounts a ON a.id = t.account_id
                WHERE t.status = 'completed' {filter_sql}
                GROUP BY ym
                """,
                params,
            ).fetchall()
            data_map = {r["ym"]: (round(r["inflow"], 2), round(r["outflow"], 2)) for r in rows}

            return {
                "labels": labels,
                "deposits": [data_map.get(k, (0.0, 0.0))[0] for k in month_keys],
                "withdrawals": [data_map.get(k, (0.0, 0.0))[1] for k in month_keys],
            }
        finally:
            conn.close()

    @staticmethod
    def get_type_breakdown(customer_id=None):
        """Return transaction count/volume breakdown by type for doughnut chart."""
        conn = get_db_connection()
        try:
            filter_sql = "WHERE a.customer_id = ?" if customer_id is not None else ""
            params = [customer_id] if customer_id is not None else []
            rows = conn.execute(
                f"""
                SELECT t.transaction_type, COUNT(*) AS cnt, COALESCE(SUM(t.amount), 0) AS total
                FROM transactions t
                JOIN accounts a ON a.id = t.account_id
                {filter_sql}
                GROUP BY t.transaction_type
                """,
                params,
            ).fetchall()
            mapping = {r["transaction_type"]: {"count": r["cnt"], "total": round(r["total"], 2)} for r in rows}
            return {
                "labels": ["Deposits", "Withdrawals", "Transfers Out", "Transfers In"],
                "counts": [
                    mapping.get("deposit", {}).get("count", 0),
                    mapping.get("withdrawal", {}).get("count", 0),
                    mapping.get("transfer_out", {}).get("count", 0),
                    mapping.get("transfer_in", {}).get("count", 0),
                ],
                "volumes": [
                    mapping.get("deposit", {}).get("total", 0.0),
                    mapping.get("withdrawal", {}).get("total", 0.0),
                    mapping.get("transfer_out", {}).get("total", 0.0),
                    mapping.get("transfer_in", {}).get("total", 0.0),
                ],
            }
        finally:
            conn.close()
