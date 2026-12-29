"""One conversation per demo customer, stored independently of the model."""

import json
import os
import sqlite3
import tempfile
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

RECENT_TURNS = 5


@lru_cache(maxsize=1)
def _table(name):
    import boto3

    return boto3.resource("dynamodb").Table(name)


@contextmanager
def _local_history():
    default = Path(tempfile.gettempdir()) / "demo-store-history.sqlite3"
    with closing(sqlite3.connect(os.getenv("HISTORY_DB", default))) as db:
        db.execute(
            """CREATE TABLE IF NOT EXISTS turns (
               customer_id TEXT, turn_id TEXT, data TEXT,
               PRIMARY KEY (customer_id, turn_id))"""
        )
        with db:
            yield db


def save_turn(customer_id: str, question: str, reply: str, tools: list[str]):
    now = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    turn_id = f"{now}#{uuid4().hex}"
    turn = {"timestamp": now, "question": question, "reply": reply, "tools": tools}
    table = os.getenv("HISTORY_TABLE")
    if table:
        _table(table).put_item(
            Item={"customer_id": customer_id, "turn_id": turn_id, "data": turn}
        )
    else:
        with _local_history() as db:
            db.execute(
                "INSERT INTO turns VALUES (?, ?, ?)",
                (customer_id, turn_id, json.dumps(turn)),
            )


def recent_turns(customer_id: str) -> list[dict]:
    """Read just this shopper's most recent exchanges, oldest first."""
    table = os.getenv("HISTORY_TABLE")
    if table:
        result = _table(table).query(
            KeyConditionExpression="customer_id = :customer",
            ExpressionAttributeValues={":customer": customer_id},
            ScanIndexForward=False,
            ConsistentRead=True,
            Limit=RECENT_TURNS,
        )
        return [item["data"] for item in reversed(result["Items"])]

    with _local_history() as db:
        rows = db.execute(
            """SELECT data FROM turns WHERE customer_id = ?
               ORDER BY turn_id DESC LIMIT ?""",
            (customer_id, RECENT_TURNS),
        ).fetchall()
    return [json.loads(row[0]) for row in reversed(rows)]
