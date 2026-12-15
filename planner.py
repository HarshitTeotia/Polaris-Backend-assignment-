"""Plan up to two crew duties for each timetable snapshot."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, replace
from itertools import combinations


MIN_CONNECTION = 15
MAX_DUTY_SPAN = 90
CREW_LIMIT = 2


@dataclass(frozen=True)
class Leg:
    id: str
    origin: str
    destination: str
    depart: int
    arrive: int


def load_leg(fields: dict) -> Leg:
    """Normalize leg field aliases, preferring the canonical name."""

    def field(*names):
        for name in names:
            if name in fields:
                return fields[name]
        raise KeyError(names[0])

    return Leg(
        id=field("id", "leg_id"),
        origin=field("origin", "from"),
        destination=field("destination", "to", "dest"),
        depart=field("depart", "departure"),
        arrive=field("arrive", "arrival"),
    )


def duty_wait(duty: list[str], legs: dict[str, Leg]) -> int | None:
    """Return the wait in minutes for a legal duty, or None if illegal."""
    flights = [legs[leg_id] for leg_id in duty]
    if flights[-1].arrive - flights[0].depart > MAX_DUTY_SPAN:
        return None

    total_wait = 0
    for previous, following in zip(flights, flights[1:]):
        wait = following.depart - previous.arrive
        if previous.destination != following.origin or wait < MIN_CONNECTION:
            return None
        total_wait += wait
    return total_wait


def is_duty_legal(duty: list[str], legs: dict[str, Leg]) -> bool:
    """Check the proposed leg sequence against the current timetable."""
    return duty_wait(duty, legs) is not None


def choose_plan(
    legs: dict[str, Leg], proposals: dict[str, list[str]], snapshot: str = "base"
) -> dict:
    """Return the highest-ranked plan for one timetable snapshot."""
    legal_duties = []
    for duty_id, duty in sorted(proposals.items()):
        wait = duty_wait(duty, legs)
        if wait is not None:
            legal_duties.append((duty_id, set(duty), wait))

    best_key = None
    best_selected = []
    best_covered = set()
    for crew_count in range(CREW_LIMIT + 1):
        for chosen in combinations(legal_duties, crew_count):
            covered = set().union(*(leg_ids for _, leg_ids, _ in chosen))
            if len(covered) != sum(len(leg_ids) for _, leg_ids, _ in chosen):
                continue

            total_wait = sum(wait for _, _, wait in chosen)
            key = (-len(covered), crew_count, total_wait)
            if best_key is None or key < best_key:
                best_key = key
                best_selected = [duty_id for duty_id, _, _ in chosen]
                best_covered = covered

    uncovered = sorted(legs.keys() - best_covered)
    return {
        "snapshot": snapshot,
        "selected": best_selected,
        "uncovered": uncovered,
        "status": "PARTIAL" if uncovered else "COMPLETE",
    }


def validate_plan(
    plan: dict, legs: dict[str, Leg], proposals: dict[str, list[str]], snapshot: str
) -> bool:
    """Check feasibility and reporting for the expected snapshot."""
    if plan.get("snapshot") != snapshot:
        return False

    selected = plan.get("selected")
    if not isinstance(selected, list) or len(selected) > CREW_LIMIT:
        return False

    covered = set()
    for duty_id in selected:
        if not isinstance(duty_id, str) or duty_id not in proposals:
            return False
        duty = proposals[duty_id]
        if not covered.isdisjoint(duty) or not is_duty_legal(duty, legs):
            return False
        covered.update(duty)

    expected_uncovered = legs.keys() - covered
    uncovered = plan.get("uncovered")
    if (
        not isinstance(uncovered, list)
        or len(uncovered) != len(expected_uncovered)
        or any(not isinstance(leg_id, str) for leg_id in uncovered)
        or set(uncovered) != expected_uncovered
    ):
        return False

    expected_status = "PARTIAL" if expected_uncovered else "COMPLETE"
    return plan.get("status") == expected_status


def solve(data: dict) -> dict:
    """Plan and validate the base timetable and each cumulative update."""
    legs = {leg.id: leg for leg in map(load_leg, data["legs"])}
    proposals = data["proposals"]
    plans = []
    snapshot = "base"
    for update in (None, *data["updates"]):
        if update is not None:
            snapshot = update["name"]
            leg_id = update["leg"]
            legs[leg_id] = replace(
                legs[leg_id], depart=update["depart"], arrive=update["arrive"]
            )

        plan = choose_plan(legs, proposals, snapshot)
        if not validate_plan(plan, legs, proposals, snapshot):
            raise RuntimeError(f"Planner produced an invalid plan for {snapshot!r}")
        plans.append(plan)

    return {"plans": plans}


class _CliParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.exit(2, f"{self.prog}: error: {message}\n")


def main() -> None:
    parser = _CliParser(description=__doc__)
    parser.add_argument("input", help="path to the input JSON file")
    args = parser.parse_args()
    try:
        with open(args.input, encoding="utf-8-sig") as input_file:
            data = json.load(input_file)
    except OSError as error:
        parser.error(f"cannot read {args.input!r}: {error.strerror}")
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        parser.error(f"invalid JSON in {args.input!r}: {error}")
    print(json.dumps(solve(data), indent=2))


if __name__ == "__main__":
    main()
