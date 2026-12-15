# Crew duty planner

Verified with Python 3.12.10 on Windows. The code is expected to run on Python 3.7 and later. The planner and tests use only the Python standard library.

## Run the planner and tests

From the project root, replace `input.json` with your input file path.

```sh
python planner.py input.json
```

Run the official sample.

```sh
python planner.py "Example input.json"
```

Run all tests.

```sh
python -m unittest discover -s tests -v
```

## Input and output

The input is a JSON object with three fields.

- `legs` holds up to 10 flights. Each has a unique string `id`, an `origin`, a `destination`, and integer `depart` and `arrive` times in minutes from midnight. Departure must precede arrival. The loader also accepts `leg_id`, `from`, `to` or `dest`, `departure`, and `arrival`.
- `proposals` maps up to 12 duty IDs to ordered lists of one to three distinct, known leg IDs.
- `updates` holds up to five changes. Each has a unique `name`, a known `leg` ID, and replacement `depart` and `arrive` times. The name `base` is reserved.

The CLI prints a JSON object with a `plans` array. The first plan is for `base`, followed by one plan per update in input order. Updates accumulate on the current timetable, and each snapshot gets a fresh plan. For example, the official sample produces this result.

```json
{
  "plans": [
    {"snapshot": "base", "selected": ["P1", "P4"], "uncovered": [], "status": "COMPLETE"},
    {"snapshot": "delay-L3", "selected": ["P2", "P4"], "uncovered": ["L3"], "status": "PARTIAL"}
  ]
}
```

`selected` lists duty IDs, and `uncovered` lists leg IDs. `COMPLETE` means every leg is covered, including when there are no legs. Otherwise the status is `PARTIAL`.

## Plan selection

A plan uses up to two legal duties with no shared legs. Within a duty, consecutive legs must connect at the same station with a gap of at least 15 minutes. The span from the first departure to the final arrival must be at most 90 minutes.

1. Cover as many legs as possible.
2. At equal coverage, use as few crews as possible.
3. At equal coverage and crew count, minimize total waiting between consecutive legs within the selected duties.

Any remaining tie is resolved by sorted duty ID order.

## Validate a plan separately

Pass a plan dictionary, a mapping of leg IDs to `Leg` objects for the same timetable snapshot, the proposal mapping, and the expected snapshot label. The validator returns `True` for a feasible plan with correct reporting, even if another plan scores higher.

```python
from planner import load_leg, validate_plan

legs = {leg.id: leg for leg in map(load_leg, data["legs"])}
is_valid = validate_plan(plan, legs, data["proposals"], "base")
```

Here `data` is the parsed input and `plan` is the candidate base plan. For a later snapshot, pass the timetable with all updates through that snapshot applied and use its label.

## Project structure

- `planner.py` contains the CLI, planner, and validator.
- `Example input.json` is the official sample.
- `tests/example_input.json` is the bundled test fixture.
- `tests/test_planner.py`, `tests/test_cli.py`, and `tests/test_random.py` contain the regression, CLI, and randomized tests.
