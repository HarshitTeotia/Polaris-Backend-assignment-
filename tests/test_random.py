import random
import unittest

from planner import Leg, choose_plan, validate_plan


def random_case(rng):
    stations = "ABCDE"
    legs = {}
    previous = None
    for index in range(rng.randint(3, 8)):
        if previous is not None and rng.random() < 0.75:
            origin = previous.destination
            depart = previous.arrive + rng.choice([0, 14, 15, 16, 30, 60])
        else:
            origin = rng.choice(stations)
            depart = rng.randint(0, 200)

        destination = rng.choice(stations.replace(origin, ""))
        duration = rng.randint(5, 40) if rng.random() < 0.7 else rng.randint(85, 100)
        leg_id = f"L{index}"
        previous = Leg(leg_id, origin, destination, depart, depart + duration)
        legs[leg_id] = previous

    leg_ids = list(legs)
    proposals = {}
    for index in range(rng.randint(3, 12)):
        size = rng.randint(1, 3)
        if rng.random() < 0.5:
            start = rng.randint(0, len(leg_ids) - size)
            duty = leg_ids[start : start + size]
        else:
            duty = rng.sample(leg_ids, size)
        proposals[f"P{index}"] = duty
    return legs, proposals


def reference_wait(duty, legs):
    flights = [legs[leg_id] for leg_id in duty]
    start, end = flights[0].depart, flights[-1].arrive
    if end > start + 90:
        return None

    for index in range(1, len(flights)):
        inbound, outbound = flights[index - 1], flights[index]
        if inbound.destination != outbound.origin or inbound.arrive + 15 > outbound.depart:
            return None

    minutes_in_flight = sum(leg.arrive - leg.depart for leg in flights)
    return end - start - minutes_in_flight


def reference_score(duties):
    def search(index, covered, crews, wait):
        if crews == 2 or index == len(duties):
            return len(covered), -crews, -wait

        without_duty = search(index + 1, covered, crews, wait)
        leg_ids, minutes = duties[index]
        if minutes is None or covered.intersection(leg_ids):
            return without_duty

        with_duty = search(index + 1, covered.union(leg_ids), crews + 1, wait + minutes)
        return max(without_duty, with_duty)

    coverage, negative_crews, negative_wait = search(0, set(), 0, 0)
    return coverage, -negative_crews, -negative_wait


def plan_score(plan, legs, proposals):
    selected = [proposals[duty_id] for duty_id in plan["selected"]]
    covered = {leg_id for duty in selected for leg_id in duty}
    wait = sum(
        legs[next_id].depart - legs[previous_id].arrive
        for duty in selected
        for previous_id, next_id in zip(duty, duty[1:])
    )
    return len(covered), len(selected), wait


class RandomizedPlannerTests(unittest.TestCase):
    def test_matches_recursive_reference(self):
        rng = random.Random(20261214)
        legality_outcomes = set()
        for case in range(500):
            with self.subTest(case=case):
                legs, proposals = random_case(rng)
                duties = [(duty, reference_wait(duty, legs)) for duty in proposals.values()]
                legality_outcomes.update(wait is not None for _, wait in duties)

                plan = choose_plan(legs, proposals)
                self.assertTrue(validate_plan(plan, legs, proposals, "base"), plan)
                self.assertEqual(plan_score(plan, legs, proposals), reference_score(duties))

        self.assertEqual(legality_outcomes, {False, True})
