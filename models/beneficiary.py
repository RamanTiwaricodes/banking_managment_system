"""Saved beneficiary model for quick fund transfers."""

from database import get_db_connection


class BeneficiaryModel:
    """Data access helpers for customer beneficiaries."""

    @staticmethod
    def get_by_customer(customer_id: int):
        conn = get_db_connection()
        try:
            rows = conn.execute(
                "SELECT * FROM beneficiaries WHERE customer_id = ? ORDER BY nickname ASC",
                (customer_id,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def add(customer_id: int, nickname: str, beneficiary_name: str, account_number: str,
            bank_name: str = "ApexTrust Bank", ifsc_code: str = "APXT0001001"):
        conn = get_db_connection()
        try:
            existing = conn.execute(
                "SELECT 1 FROM beneficiaries WHERE customer_id = ? AND account_number = ?",
                (customer_id, account_number),
            ).fetchone()
            if existing:
                return False, "This account number is already saved in your beneficiaries."

            acct = conn.execute(
                "SELECT status FROM accounts WHERE account_number = ?",
                (account_number,),
            ).fetchone()
            if not acct:
                return False, f"Account {account_number} was not found in ApexTrust Bank."
            if acct["status"] != "active":
                return False, f"Account {account_number} is currently {acct['status']}."

            conn.execute(
                """
                INSERT INTO beneficiaries (
                    customer_id, nickname, beneficiary_name, account_number, bank_name, ifsc_code
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (customer_id, nickname, beneficiary_name, account_number, bank_name, ifsc_code),
            )
            return True, None
        finally:
            conn.close()

    @staticmethod
    def delete(beneficiary_id: int, customer_id: int):
        conn = get_db_connection()
        try:
            cur = conn.execute(
                "DELETE FROM beneficiaries WHERE id = ? AND customer_id = ?",
                (beneficiary_id, customer_id),
            )
            if cur.rowcount == 0:
                return False, "Beneficiary not found."
            return True, None
        finally:
            conn.close()
