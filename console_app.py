"""Entry point for the AWS console ZIP and API Gateway HTTP API."""
import os
from pathlib import Path

import agent
import store_db


def handler(event, context):
    method, path = agent._http_request(event)
    if method == "GET" and path in ("/", "/index.html"):
        return {
            "statusCode": 200,
            "headers": {
                "content-type": "text/html; charset=utf-8",
                "cache-control": "no-store",
                "x-content-type-options": "nosniff",
                "referrer-policy": "no-referrer",
                "content-security-policy": "default-src 'none'; connect-src 'self'; img-src data:; "
                                           "style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
                                           "frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            },
            "body": Path(__file__).with_name("index.html").read_text(encoding="utf-8"),
        }
    if path == "/health":
        return agent.handler(event, context)
    if not os.getenv("STORE_TABLE") or not os.getenv("HISTORY_TABLE"):
        return agent._response(503, {"error": "Configure STORE_TABLE and HISTORY_TABLE."})

    # Direct Lambda test events only. An HTTP body never becomes a top-level event.
    if event == {"action": "seed-demo"}:
        return store_db.seed()
    if path == "/account" and method == "GET":
        customer = agent._customer_id(event)
        if not customer:
            return agent._response(401, {"error": "Check your shopper token."})
        try:
            profile = store_db.records(customer, "PROFILE")
            if not profile:
                return agent._response(503, {"error": "Run the seed-demo Lambda test event first."})
            return agent._response(200, {
                "name": profile[0]["first_name"],
                "orders": [{k: order[k] for k in ("order_id", "item", "status", "total_inr")}
                           for order in store_db.orders(customer)],
            })
        except Exception as exc:
            agent.logger.error("Account read failed (%s).", type(exc).__name__)
            return agent._response(503, {"error": "Store unavailable. Check DynamoDB settings."})
    return agent.handler(event, context)
