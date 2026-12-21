import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import check_spec_compat as gate


class ObjectiveModeContractsTest(unittest.TestCase):
    def setUp(self):
        self.loader = gate.RevisionLoader()

    def schema(self, module, name):
        directory = "src/main/resources"
        spec = "openapi/v1/action.yml" if module == "action-api" else "asyncapi/asyncapi.yml"
        path = f"{module}/{directory}/{spec}"
        document = self.loader.load(path)
        schema = document["components"]["schemas"][name]
        return gate.resolve_refs(schema, document, self.loader, path)

    def test_private_plan_contracts_share_intent(self):
        modes = ["WRITE_AND_PREVIEW", "WRITE", "PREVIEW_ONLY", "RESERVE"]
        for module in ("action-api", "actor-round-plan-event", "round-resolution-event"):
            with self.subTest(module=module):
                special = self.schema(module, "RoundPlanSpecial")
                self.assertEqual(["specialAction"], special["required"])
                properties = special["properties"]
                self.assertEqual(modes, properties["foresightMode"]["enum"])
                reservation = properties["reservation"]
                self.assertEqual({"catalogEventId", "outcomeIndex"}, set(reservation["required"]))
                self.assertFalse(reservation["additionalProperties"])
                self.assertEqual("uuid", reservation["properties"]["catalogEventId"]["format"])
                self.assertEqual(
                    {"type": "integer", "minimum": 0, "maximum": 2},
                    reservation["properties"]["outcomeIndex"],
                )

    def test_no_private_intent_in_public_summary_or_readiness(self):
        for name in ("ActionSummary", "RoundParticipantReadyPayload"):
            with self.subTest(schema=name):
                properties = self.schema("action-event", name)["properties"]
                self.assertTrue({"foresightMode", "reservation", "targetOutcomeId"}.isdisjoint(properties))
        availability = self.schema("action-event", "ReportedSpecialAvailability")
        self.assertNotIn("foresightModes", availability["required"])
        self.assertEqual(
            self.schema("action-api", "ForesightMode"),
            availability["properties"]["foresightModes"]["items"],
        )

    def test_catalog_indices_match_reservation_and_preview(self):
        index = self.schema("action-api", "ForesightReservation")["properties"]["outcomeIndex"]
        for name in ("EventsDrawnOutcome", "ForesightRevealedOutcome"):
            with self.subTest(schema=name):
                outcome = self.schema("session-event", name)
                self.assertNotIn("catalogOutcomeIndex", outcome["required"])
                actual = outcome["properties"]["catalogOutcomeIndex"]
                self.assertEqual(index, {key: actual[key] for key in index})
        event = self.schema("session-event", "EventsDrawnFutureEvent")
        successors = event["properties"]["successorThemes"]
        self.assertEqual((2, 2, True), (successors["minItems"], successors["maxItems"], successors["uniqueItems"]))
        self.assertEqual(event["properties"]["theme"], successors["items"])

    def test_objective_mark_rules_are_opt_in(self):
        start = self.schema("session-event", "GameStartedPayload")
        self.assertNotIn("objectiveMarkRules", start["required"])
        rules = start["properties"]["objectiveMarkRules"]
        self.assertEqual({"maxEras", "maxMarksPerEra"}, set(rules["required"]))
        self.assertEqual(5, rules["properties"]["maxEras"]["const"])
        self.assertEqual(1, rules["properties"]["maxMarksPerEra"]["const"])

        result = self.schema("session-event", "GameEndedPlayerScoreResult")
        self.assertIn("score", result["required"])
        self.assertNotIn("objectiveMarks", result["required"])
        marks = result["properties"]["objectiveMarks"]
        self.assertEqual((0, 5), (marks["minimum"], marks["maximum"]))
