"""DynamoDB store for the manual Lambda deployment. No AWS credentials in code."""
import os
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from threading import local

_connections = local()


def table():
    # Tool calls may run concurrently. boto3 resources are thread-specific.
    name = os.environ["STORE_TABLE"]
    if getattr(_connections, "name", None) != name:
        import boto3
        _connections.table = boto3.session.Session().resource("dynamodb").Table(name)
        _connections.name = name
    return _connections.table


def sample_items():
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        db.executescript(Path(__file__).with_name("demo_store.sql").read_text(encoding="utf-8"))
        for sql, prefix, key in [
            ("SELECT * FROM customers", "PROFILE", None),
            ("SELECT * FROM orders", "ORDER#", "order_id"),
            ("SELECT * FROM tickets", "TICKET#", "ticket_id"),
            ("SELECT * FROM policies", "POLICY#", "topic"),
        ]:
            for row in db.execute(sql):
                data = dict(row)
                owner = data.pop("customer_id", "POLICIES")
                yield {"customer_id": "STORE#" + owner,
                       "turn_id": prefix + (data[key] if key else ""), "data": data}


def seed():
    db = table()
    added = skipped = 0
    for item in sample_items():
        try:
            db.put_item(Item=item, ConditionExpression="attribute_not_exists(customer_id)")
            added += 1
        except db.meta.client.exceptions.ConditionalCheckFailedException:
            skipped += 1
    return {"added": added, "already_present": skipped}


def records(customer, prefix):
    # All the demo's small result sets fit in a single DynamoDB query page.
    response = table().query(
        KeyConditionExpression="customer_id = :owner AND begins_with(turn_id, :prefix)",
        ExpressionAttributeValues={":owner": "STORE#" + customer, ":prefix": prefix},
        ConsistentRead=True,
    )
    return [{k: int(v) if isinstance(v, Decimal) else v for k, v in item["data"].items()}
            for item in response["Items"]]


def orders(customer, order_id=""):
    rows = records(customer, "ORDER#")
    result = []
    for row in rows:
        if order_id and row["order_id"] != order_id:
            continue
        row["today"] = datetime.now(timezone.utc).date().isoformat()
        row["return_deadline"] = None
        if row["status"] == "Delivered" and row.get("delivered_on"):
            delivered = date.fromisoformat(row["delivered_on"])
            row["return_deadline"] = (delivered + timedelta(days=14)).isoformat()
        result.append(row)
    return sorted(result, key=lambda row: row["ordered_on"], reverse=True)
