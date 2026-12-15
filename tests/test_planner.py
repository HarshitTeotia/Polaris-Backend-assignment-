import json
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from planner import Leg, choose_plan, is_duty_legal, load_leg, solve, validate_plan


EXAMPLE_PATH = Path(__file__).with_name("example_input.json")


class DutyLegalityTests(unittest.TestCase):
    def setUp(self):
        self.legs = {
            "L1": Leg("L1", "A", "B", 0, 20),
            "L2": Leg("L2", "B", "C", 35, 90),
        }

    def test_duty_span_of_90_minutes_passes_and_91_fails(self):
        self.assertTrue(is_duty_legal(["L1", "L2"], self.legs))
        self.legs["L2"] = replace(self.legs["L2"], arrive=91)
        self.assertFalse(is_duty_legal(["L1", "L2"], self.legs))

    def test_connection_of_15_minutes_passes_and_14_fails(self):
        self.legs["L2"] = replace(self.legs["L2"], arrive=55)
        self.assertTrue(is_duty_legal(["L1", "L2"], self.legs))
        self.legs["L2"] = replace(self.legs["L2"], depart=34)
        self.assertFalse(is_duty_legal(["L1", "L2"], self.legs))

    def test_single_leg_span_of_90_minutes_passes_and_91_fails(self):
        self.legs["L1"] = replace(self.legs["L1"], arrive=90)
        self.assertTrue(is_duty_legal(["L1"], self.legs))
        self.legs["L1"] = replace(self.legs["L1"], arrive=91)
        self.assertFalse(is_duty_legal(["L1"], self.legs))

    def test_station_mismatch_is_illegal(self):
        self.legs["L2"] = replace(self.legs["L2"], origin="X")
        self.assertFalse(is_duty_legal(["L1", "L2"], self.legs))

    def test_proposed_order_is_used(self):
        self.assertFalse(is_duty_legal(["L2", "L1"], self.legs))


class SelectionTests(unittest.TestCase):
    def test_two_shorter_duties_beat_the_longest_duty(self):
        legs = {
            "L1": Leg("L1", "A", "B", 0, 20),
            "L2": Leg("L2", "B", "C", 35, 55),
            "L3": Leg("L3", "C", "D", 70, 90),
            "L4": Leg("L4", "D", "E", 105, 125),
        }
        proposals = {
            "P1": ["L1", "L2", "L3"],
            "P2": ["L1", "L2"],
            "P3": ["L3", "L4"],
        }
        self.assertTrue(is_duty_legal(proposals["P1"], legs))
        plan = choose_plan(legs, proposals)
        self.assertEqual(plan["selected"], ["P2", "P3"])
        self.assertEqual(plan["status"], "COMPLETE")

    def test_fewer_crews_win_at_equal_coverage_even_with_more_waiting(self):
        legs = {
            "L1": Leg("L1", "A", "B", 0, 20),
            "L2": Leg("L2", "B", "C", 35, 55),
        }
        proposals = {"P1": ["L1"], "P2": ["L2"], "P3": ["L1", "L2"]}
        self.assertEqual(choose_plan(legs, proposals)["selected"], ["P3"])

    def test_least_wait_wins_at_equal_coverage_and_crew_count(self):
        legs = {
            "L1": Leg("L1", "A", "B", 0, 20),
            "L2": Leg("L2", "B", "C", 45, 65),
            "L3": Leg("L3", "B", "D", 35, 65),
        }
        proposals = {"P1": ["L1", "L2"], "P2": ["L1", "L3"]}
        self.assertEqual(choose_plan(legs, proposals)["selected"], ["P2"])

    def test_full_tie_is_independent_of_proposal_order(self):
        legs = {"L1": Leg("L1", "A", "B", 0, 20)}
        proposals = {"P2": ["L1"], "P1": ["L1"]}
        self.assertEqual(choose_plan(legs, proposals)["selected"], ["P1"])

    def test_legs_without_proposals_are_uncovered(self):
        legs = {"L1": Leg("L1", "A", "B", 0, 20)}
        self.assertEqual(
            choose_plan(legs, {}),
            {"snapshot": "base", "selected": [], "uncovered": ["L1"], "status": "PARTIAL"},
        )


class ValidatorTests(unittest.TestCase):
    def setUp(self):
        self.legs = {
            "L1": Leg("L1", "A", "B", 0, 20),
            "L2": Leg("L2", "B", "C", 35, 55),
            "L3": Leg("L3", "C", "D", 70, 90),
        }
        self.proposals = {
            "P1": ["L1"],
            "P2": ["L2"],
            "P3": ["L3"],
            "P12": ["L1", "L2"],
            "P23": ["L2", "L3"],
        }
        self.plan = {
            "snapshot": "base",
            "selected": ["P12"],
            "uncovered": ["L3"],
            "status": "PARTIAL",
        }

    def test_rejects_wrong_snapshot(self):
        self.assertFalse(validate_plan(self.plan, self.legs, self.proposals, "delay"))

    def test_rejects_unknown_duty(self):
        plan = dict(self.plan, selected=["unknown"])
        self.assertFalse(validate_plan(plan, self.legs, self.proposals, "base"))

    def test_rejects_duplicate_duty_id(self):
        plan = dict(self.plan, selected=["P1", "P1"], uncovered=["L2", "L3"])
        self.assertFalse(validate_plan(plan, self.legs, self.proposals, "base"))

    def test_rejects_three_disjoint_duties(self):
        plan = dict(self.plan, selected=["P1", "P2", "P3"], uncovered=[], status="COMPLETE")
        self.assertFalse(validate_plan(plan, self.legs, self.proposals, "base"))

    def test_rejects_overlapping_duties(self):
        plan = dict(self.plan, selected=["P12", "P23"], uncovered=[], status="COMPLETE")
        self.assertFalse(validate_plan(plan, self.legs, self.proposals, "base"))

    def test_rejects_a_duty_that_became_illegal(self):
        self.assertTrue(validate_plan(self.plan, self.legs, self.proposals, "base"))
        self.legs["L1"] = replace(self.legs["L1"], arrive=21)
        plan = dict(self.plan, snapshot="delay")
        self.assertFalse(validate_plan(plan, self.legs, self.proposals, "delay"))

    def test_rejects_missing_uncovered_leg(self):
        plan = dict(self.plan, selected=["P1"], uncovered=["L2"])
        self.assertFalse(validate_plan(plan, self.legs, self.proposals, "base"))

    def test_rejects_duplicate_uncovered_leg(self):
        plan = dict(self.plan, selected=["P1"], uncovered=["L2", "L2"])
        self.assertFalse(validate_plan(plan, self.legs, self.proposals, "base"))

    def test_rejects_extra_uncovered_leg(self):
        for uncovered in (["L2", "L3", "unknown"], ["L1", "L3"], ["L2", "unknown"]):
            with self.subTest(uncovered=uncovered):
                plan = dict(self.plan, selected=["P1"], uncovered=uncovered)
                self.assertFalse(validate_plan(plan, self.legs, self.proposals, "base"))

    def test_rejects_incorrect_status(self):
        partial = dict(self.plan, status="COMPLETE")
        complete = dict(self.plan, selected=["P12", "P3"], uncovered=[])
        self.assertFalse(validate_plan(partial, self.legs, self.proposals, "base"))
        self.assertFalse(validate_plan(complete, self.legs, self.proposals, "base"))

    def test_accepts_legal_suboptimal_plan(self):
        self.assertEqual(choose_plan(self.legs, self.proposals)["status"], "COMPLETE")
        self.assertTrue(validate_plan(self.plan, self.legs, self.proposals, "base"))


class SolveTests(unittest.TestCase):
    def test_worked_example(self):
        data = json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(
            solve(data),
            {
                "plans": [
                    {
                        "snapshot": "base",
                        "selected": ["P1", "P4"],
                        "uncovered": [],
                        "status": "COMPLETE",
                    },
                    {
                        "snapshot": "delay-L3",
                        "selected": ["P2", "P4"],
                        "uncovered": ["L3"],
                        "status": "PARTIAL",
                    },
                ]
            },
        )

    def test_updates_accumulate_in_input_order(self):
        data = json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))
        data["updates"].append({"name": "delay-L4", "leg": "L4", "depart": 8, "arrive": 31})
        plans = solve(data)["plans"]
        self.assertEqual([plan["snapshot"] for plan in plans], ["base", "delay-L3", "delay-L4"])
        self.assertEqual(plans[2]["selected"], ["P2"])
        self.assertEqual(plans[2]["uncovered"], ["L3", "L4", "L5"])

    def test_consecutive_updates_to_same_leg_restore_duty(self):
        data = {
            "legs": [
                {"id": "L1", "origin": "A", "destination": "B", "depart": 0, "arrive": 20},
                {"id": "L2", "origin": "B", "destination": "C", "depart": 35, "arrive": 90},
            ],
            "proposals": {"P1": ["L1", "L2"]},
            "updates": [
                {"name": "short-connection", "leg": "L2", "depart": 34, "arrive": 90},
                {"name": "long-span", "leg": "L2", "depart": 36, "arrive": 91},
                {"name": "restored-duty", "leg": "L2", "depart": 36, "arrive": 90},
            ],
        }
        plans = solve(data)["plans"]
        actual = [
            (plan["snapshot"], plan["selected"], plan["uncovered"], plan["status"])
            for plan in plans
        ]
        self.assertEqual(
            actual,
            [
                ("base", ["P1"], [], "COMPLETE"),
                ("short-connection", [], ["L1", "L2"], "PARTIAL"),
                ("long-span", [], ["L1", "L2"], "PARTIAL"),
                ("restored-duty", ["P1"], [], "COMPLETE"),
            ],
        )

    def test_shuffled_input_preserves_optimal_score_and_selection(self):
        legs = [
            {"id": "L1", "origin": "A", "destination": "B", "depart": 0, "arrive": 20},
            {"id": "L2", "origin": "B", "destination": "C", "depart": 35, "arrive": 55},
            {"id": "L3", "origin": "B", "destination": "D", "depart": 35, "arrive": 55},
            {"id": "L4", "origin": "X", "destination": "Y", "depart": 8, "arrive": 30},
        ]
        proposals = {"P1": ["L1", "L2"], "P2": ["L1", "L3"], "P3": ["L4"]}
        data = {"legs": legs, "proposals": proposals, "updates": []}
        shuffled = dict(
            data,
            legs=[legs[2], legs[0], legs[3], legs[1]],
            proposals={duty_id: proposals[duty_id] for duty_id in ("P3", "P2", "P1")},
        )

        original = solve(data)
        self.assertEqual(solve(shuffled), original)
        plan = original["plans"][0]
        self.assertEqual(plan["selected"], ["P1", "P3"])
        self.assertEqual(plan["uncovered"], ["L3"])

        selected = [proposals[duty_id] for duty_id in plan["selected"]]
        legs_by_id = {leg["id"]: leg for leg in legs}
        covered = {leg_id for duty in selected for leg_id in duty}
        wait = sum(
            legs_by_id[outbound]["depart"] - legs_by_id[inbound]["arrive"]
            for duty in selected
            for inbound, outbound in zip(duty, duty[1:])
        )
        self.assertEqual((len(covered), len(selected), wait), (3, 2, 15))

    def test_all_proposals_illegal_leaves_every_leg_uncovered(self):
        data = {
            "legs": [
                {"id": "L1", "origin": "A", "destination": "B", "depart": 0, "arrive": 91},
                {"id": "L2", "origin": "X", "destination": "Y", "depart": 0, "arrive": 20},
                {"id": "L3", "origin": "Y", "destination": "Z", "depart": 34, "arrive": 54},
            ],
            "proposals": {"long-flight": ["L1"], "short-connection": ["L2", "L3"]},
            "updates": [],
        }
        self.assertEqual(
            solve(data)["plans"],
            [
                {
                    "snapshot": "base",
                    "selected": [],
                    "uncovered": ["L1", "L2", "L3"],
                    "status": "PARTIAL",
                }
            ],
        )

    def test_empty_timetable_is_complete(self):
        self.assertEqual(
            solve({"legs": [], "proposals": {}, "updates": []}),
            {"plans": [{"snapshot": "base", "selected": [], "uncovered": [], "status": "COMPLETE"}]},
        )

    def test_raises_if_validation_fails_for_an_update(self):
        data = json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))
        with patch("planner.validate_plan", side_effect=[True, False]):
            with self.assertRaisesRegex(RuntimeError, "delay-L3"):
                solve(data)


class LegLoaderTests(unittest.TestCase):
    def test_accepts_aliases(self):
        for destination_field in ("to", "dest"):
            with self.subTest(destination_field=destination_field):
                fields = {
                    "leg_id": "L1",
                    "from": "A",
                    destination_field: "B",
                    "departure": 0,
                    "arrival": 20,
                }
                self.assertEqual(load_leg(fields), Leg("L1", "A", "B", 0, 20))


if __name__ == "__main__":
    unittest.main()
