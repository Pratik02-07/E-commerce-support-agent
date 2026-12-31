"""Read-only LangChain tools scoped to one authenticated demo shopper."""

import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path


def support_tools(customer_id: str):
    from langchain.tools import tool

    use_dynamo = bool(os.getenv("STORE_TABLE"))
    if use_dynamo:
        import store_db
    seed = Path(__file__).with_name("demo_store.sql").read_text(encoding="utf-8")

    def query(sql, parameters=()):
        # LangChain can run several tools on different threads in one turn.
        with closing(sqlite3.connect(":memory:")) as db:
            db.row_factory = sqlite3.Row
            db.executescript(seed)
            db.execute("PRAGMA query_only = ON")
            rows = [dict(row) for row in db.execute(sql, parameters)]
        return json.dumps(rows, ensure_ascii=False)

    @tool
    def get_my_profile() -> str:
        """Look up the current customer's first name, city, membership and points."""
        if use_dynamo:
            return json.dumps(store_db.records(customer_id, "PROFILE"))
        return query(
            "SELECT first_name, city, membership, reward_points FROM customers WHERE customer_id = ?",
            (customer_id,),
        )

    @tool
    def get_my_orders(order_id: str = "") -> str:
        """Get order, tracking, delivery, payment, invoice, return and refund details.

        Use an ID such as ORD-1001, or omit it to list my orders newest first.
        An empty list means no matching order on this account.
        """
        order_id = order_id.strip().upper()
        if use_dynamo:
            return json.dumps(store_db.orders(customer_id, order_id))
        return query(
            """SELECT order_id, item, total_inr, ordered_on, status, carrier,
                      tracking_number, estimated_delivery, delivered_on,
                      payment_method, payment_status, invoice_id,
                      return_status, refund_status, refund_inr, date('now') AS today,
                      CASE WHEN status = 'Delivered'
                           THEN date(delivered_on, '+14 days') END AS return_deadline
               FROM orders WHERE customer_id = ? AND (? = '' OR order_id = ?)
               ORDER BY ordered_on DESC""",
            (customer_id, order_id, order_id),
        )

    @tool
    def get_my_tickets() -> str:
        """List my support tickets, order numbers, issues, statuses and latest updates."""
        if use_dynamo:
            return json.dumps(store_db.records(customer_id, "TICKET#"))
        return query(
            "SELECT ticket_id, order_id, issue, status, latest_update FROM tickets WHERE customer_id = ?",
            (customer_id,),
        )

    @tool
    def get_store_policies() -> str:
        """Read store rules for shipping, returns, exchanges, refunds, cancellations,
        payments, invoices, delivery problems, account help, coupons, rewards,
        warranties and contacting a human.
        """
        if use_dynamo:
            return json.dumps(store_db.records("POLICIES", "POLICY#"))
        return query("SELECT topic, guidance FROM policies")

    return [get_my_profile, get_my_orders, get_my_tickets, get_store_policies]
