"""Check the private offer, owner view and selection request together."""

import unittest
from pathlib import Path

import yaml


def schemas(module, spec):
    root = Path(__file__).resolve().parents[2]
    path = root / module / "src/main/resources" / spec
    return yaml.safe_load(path.read_text(encoding="utf-8"))["components"]["schemas"]


class HandSelectionContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.events = schemas("session-event", "asyncapi/asyncapi.yml")
        cls.views = schemas("projection-api", "openapi/v1/projection.yml")
        cls.actions = schemas("action-api", "openapi/v1/action.yml")

    def test_owner_view_can_represent_every_offer_and_slot(self):
        for offer, card in (
            (self.events["HandDealtPayload"], self.events["HandDealtCardInstance"]),
            (self.views["PendingHandSelection"], self.views["DealtHandCard"]),
        ):
            self.assertIn("requiredSelectionCount", offer["required"])
            count = offer["properties"]["requiredSelectionCount"]
            self.assertEqual(count["type"], "integer")
            self.assertNotIn("enum", count)
            self.assertEqual((count["minimum"], count["maximum"]), (4, 6))
            cards = offer["properties"]["cards"]
            self.assertEqual((cards["minItems"], cards["maxItems"]), (5, 9))
            slot = card["properties"]["dealSlot"]
            self.assertEqual((slot["minimum"], slot["maximum"]), (1, 9))

    def test_request_and_result_support_the_same_counts(self):
        request = self.actions["HandSelectionRequest"]
        self.assertIn("keptCardInstanceIds", request["required"])
        ids = request["properties"]["keptCardInstanceIds"]
        self.assertTrue(ids["uniqueItems"])
        result = self.events["HandSelectedPayload"]["properties"]["cards"]
        for array in (ids, result):
            self.assertEqual((array["minItems"], array["maxItems"]), (4, 6))
