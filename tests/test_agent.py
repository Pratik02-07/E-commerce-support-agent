import json
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import agent
import history
from support import support_tools


def api_event(method, path, body=None, headers=None):
    return {
        "requestContext": {"http": {"method": method}},
        "rawPath": path,
        "headers": headers or {},
        "body": body,
    }


class AgentHandlerTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, {
            "HISTORY_DB": os.path.join(directory, "test.sqlite3"),
            "HISTORY_TABLE": "",
            "API_BEARER_TOKEN": "first",
            "SECOND_CUSTOMER_TOKEN": "second",
        }))

    def request(self, token, message=None, **extra):
        event = api_event(
            "POST" if message else "GET",
            "/chat" if message else "/history",
            json.dumps({"message": message, **extra}),
            {"Authorization": f"Bearer {token}"},
        )
        return agent.handler(event, None)

    def test_health_is_public_and_returns_json(self):
        response = agent.handler(api_event("GET", "/health"), None)

        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(json.loads(response["body"]), {"status": "ok"})

    def test_chat_rejects_missing_or_invalid_bearer_token(self):
        event = api_event("POST", "/chat", json.dumps({"message": "find a laptop"}))
        with patch.dict(os.environ, {"API_BEARER_TOKEN": "expected-token"}):
            response = agent.handler(event, None)

        self.assertEqual(response["statusCode"], 401)

    def test_chat_rejects_invalid_json(self):
        event = api_event(
            "POST",
            "/chat",
            "{",
            {"Authorization": "Bearer expected-token"},
        )
        with patch.dict(os.environ, {"API_BEARER_TOKEN": "expected-token"}):
            response = agent.handler(event, None)

        self.assertEqual(response["statusCode"], 400)

    def test_chat_returns_agent_text(self):
        event = api_event(
            "POST",
            "/chat",
            json.dumps({"message": "  find a laptop  "}),
            {"authorization": "Bearer expected-token"},
        )
        fake_agent = SimpleNamespace(
            invoke=lambda state: {
                "messages": [SimpleNamespace(content="Found a laptop.")]
            }
        )
        with (
            patch.dict(os.environ, {"API_BEARER_TOKEN": "expected-token"}),
            patch.object(agent, "get_agent", return_value=fake_agent) as get_agent,
        ):
            response = agent.handler(event, None)

        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(json.loads(response["body"]), {"response": "Found a laptop."})
        get_agent.assert_called_once_with("C001")

    def test_history_and_follow_ups_stay_with_authenticated_shopper(self):
        with patch.object(agent, "get_agent") as build:
            invoke = build.return_value.invoke
            invoke.return_value = {"messages": [
                SimpleNamespace(type="tool", name="get_my_orders"),
                SimpleNamespace(content="In transit."),
            ]}
            self.assertEqual(self.request("first", "Track ORD-1001")["statusCode"], 200)
            self.request("second", "My orders?")
            build.assert_called_with("C002")
            self.assertEqual(len(invoke.call_args.args[0]["messages"]), 1)
            self.request("first", "When will it arrive?")
            self.assertEqual(invoke.call_args.args[0]["messages"], [
                {"role": "user", "content": "Track ORD-1001"},
                {"role": "assistant", "content": "In transit."},
                {"role": "user", "content": "When will it arrive?"},
            ])
        turns = json.loads(self.request("first")["body"])["history"]
        self.assertEqual(len(turns), 2)
        self.assertEqual(turns[0]["tools"], ["get_my_orders"])
        self.assertEqual(turns[1]["reply"], "In transit.")
        self.assertEqual(self.request("bad-token")["statusCode"], 401)
        self.assertEqual(self.request("first", "orders", customer_id="C002")["statusCode"], 400)
        with patch.dict(os.environ, {"SECOND_CUSTOMER_TOKEN": "first"}):
            self.assertEqual(self.request("first")["statusCode"], 401)

    def test_history_limits_context_to_last_five_turns(self):
        for i in range(7):
            history.save_turn("C001", str(i), "reply", [])
        self.assertEqual([t["question"] for t in history.recent_turns("C001")],
                         ["2", "3", "4", "5", "6"])

    def test_dynamodb_history_uses_partition_key_and_chronological_order(self):
        with patch.dict(os.environ, {"HISTORY_TABLE": "example"}), patch.object(history, "_table") as table:
            history.save_turn("C002", "Question", "Reply", ["get_my_tickets"])
            item = table.return_value.put_item.call_args.kwargs["Item"]
            self.assertEqual(item["customer_id"], "C002")
            table.return_value.query.return_value = {"Items": [item, {"data": {"reply": "Older"}}]}
            turns = history.recent_turns("C002")
            args = table.return_value.query.call_args.kwargs
            self.assertEqual(args["ExpressionAttributeValues"], {":customer": "C002"})
            self.assertFalse(args["ScanIndexForward"])
            self.assertEqual([t["reply"] for t in turns], ["Older", "Reply"])

    def test_product_list_omits_reviews_and_uses_fixed_api_base(self):
        product = {"id": 1, "title": "Phone", "reviews": [{"rating": 5}]}
        upstream_response = SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"products": [product]},
        )
        with patch.object(agent.requests, "get", return_value=upstream_response) as get:
            products = agent._product_list("/products")

        self.assertEqual(products, [{"id": 1, "title": "Phone"}])
        self.assertEqual(get.call_args.args[0], "https://dummyjson.com/products")
        self.assertEqual(get.call_args.kwargs["timeout"], agent.REQUEST_TIMEOUT)


class StoreTests(unittest.TestCase):
    def test_real_tools_only_expose_own_records(self):
        tools = {t.name: t for t in support_tools("C001")}
        orders = tools["get_my_orders"]
        self.assertNotIn("customer_id", orders.args)
        self.assertEqual(len(json.loads(orders.invoke({}))), 4)
        for invalid in ("ORD-2001", "' OR 1=1 --", "ORD-0000"):
            self.assertEqual(json.loads(orders.invoke({"order_id": invalid})), [])
        refund = json.loads(orders.invoke({"order_id": "ord-1003"}))[0]
        self.assertEqual((refund["refund_inr"], refund["refund_status"]), (1299, "Processing"))
        self.assertIn("Asha", tools["get_my_profile"].invoke({}))
        self.assertNotIn("T-502", tools["get_my_tickets"].invoke({}))
        self.assertIn("14 calendar days", tools["get_store_policies"].invoke({}))

    def test_other_customer_has_different_orders_and_expired_return(self):
        tools = {t.name: t for t in support_tools("C002")}
        order = json.loads(tools["get_my_orders"].invoke({"order_id": "ORD-2001"}))[0]
        self.assertLess(order["return_deadline"], order["today"])
        self.assertIn("Kabir", tools["get_my_profile"].invoke({}))
        self.assertIn("T-502", tools["get_my_tickets"].invoke({}))


if __name__ == "__main__":
    unittest.main()
