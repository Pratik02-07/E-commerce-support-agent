import copy
import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import agent
import console_app
import history
import store_db


class DemoTable:
    def __init__(self):
        self.rows = {}
        self.meta = SimpleNamespace(client=SimpleNamespace(
            exceptions=SimpleNamespace(ConditionalCheckFailedException=FileExistsError)))

    def put_item(self, Item, ConditionExpression=None):
        key = Item["customer_id"], Item["turn_id"]
        if ConditionExpression and key in self.rows:
            raise FileExistsError(key)
        self.rows[key] = copy.deepcopy(Item)

    def query(self, ExpressionAttributeValues, **options):
        args = ExpressionAttributeValues
        owner = args.get(":owner", args.get(":customer"))
        rows = [copy.deepcopy(row) for (pk, sk), row in sorted(self.rows.items())
                if pk == owner and sk.startswith(args.get(":prefix", ""))]
        if options.get("ScanIndexForward") is False:
            rows.reverse()
        return {"Items": rows[:options.get("Limit")]}


def api(path, token="a", message=None):
    event = {"rawPath": path, "requestContext": {"http": {"method": "POST" if message else "GET"}},
             "headers": {"authorization": "Bearer " + token}, "body": json.dumps({"message": message})}
    return console_app.handler(event, None)


class ConsoleAppTests(unittest.TestCase):
    def setUp(self):
        self.db = DemoTable()
        self.enterContext(patch.dict(os.environ, {"STORE_TABLE": "demo", "HISTORY_TABLE": "demo",
                                                "API_BEARER_TOKEN": "a", "SECOND_CUSTOMER_TOKEN": "b"}))
        self.enterContext(patch.object(store_db, "table", return_value=self.db))
        self.enterContext(patch.object(history, "_table", return_value=self.db))

    def test_seed_uses_only_direct_lambda_event_and_preserves_edits(self):
        event = {"action": "seed-demo"}
        self.assertEqual(console_app.handler({**event, "rawPath": "/seed"}, None)["statusCode"], 404)
        self.assertFalse(self.db.rows)
        self.assertEqual(console_app.handler(event, None)["added"], 22)
        self.db.rows["STORE#C001", "ORDER#ORD-1001"]["data"]["status"] = "Out for delivery"
        self.assertEqual(console_app.handler(event, None)["already_present"], 22)
        self.assertIn("Out for delivery", api("/account")["body"])
        self.assertNotIn("ORD-1001", api("/account", "b")["body"])

    def test_shopper_tools_and_history(self):
        store_db.seed()
        lookup = {t.name: t for t in agent.support_tools("C001")}
        self.assertEqual(lookup["get_my_orders"].invoke({"order_id": "ORD-2001"}), "[]")
        self.assertIn("T-501", lookup["get_my_tickets"].invoke({}))
        self.assertIn("14 calendar days", lookup["get_store_policies"].invoke({}))
        self.assertIn("420", lookup["get_my_profile"].invoke({}))
        with patch.object(agent, "get_agent") as model:
            def reply(state):
                row = json.loads(lookup["get_my_orders"].invoke({"order_id": "ORD-1001"}))[0]
                return {"messages": [SimpleNamespace(type="tool", name="get_my_orders"),
                                     SimpleNamespace(content=row["tracking_number"])]}
            model.return_value.invoke.side_effect = reply
            self.assertIn("SP-88241", api("/chat", message="Track ORD-1001")["body"])
        self.assertIn("get_my_orders", api("/history")["body"])
        self.assertEqual(json.loads(api("/history", "b")["body"]), {"history": []})

    def test_no_token_or_no_data(self):
        self.assertIn("Parcelly", api("/")["body"])
        self.assertEqual(api("/account", "invalid")["statusCode"], 401)
        self.assertEqual(api("/account")["statusCode"], 503)
        self.assertEqual(api("/chat", "invalid", "hello")["statusCode"], 401)


if __name__ == "__main__":
    unittest.main()
