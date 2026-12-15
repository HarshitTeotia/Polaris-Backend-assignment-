## 2a. How the code chooses between duties
We have used an exhaustive search algorithm because  it guarantees the optimal result because every combination is considered
It first removes all duties that violate the scheduling rules then checks every possible combination of zero , one or two and then rejects the overlapping combinations.

## 2b. My example

Consider the timetable after the first update in that test:

| Flight | From | To | Depart | Arrive |
| L1 | A | B | 0 | 20 |
| L2 | B | C | 35 | 55 |
| L3 | C | D | 70 | 95 |
| L4 | X | Y | 8 | 30 |
| L5 | Y | Z | 45 | 65 |

The supplied duties are:

| Duty | Flights |
| P1 | L1, L2, L3 |
| P2 | L1, L2 |
| P3 | L2, L3 |
| P4 | L4, L5 |

Now L4's arrival changes from minute 30 to minute 31.
Before the delay, the connection time is 45 - 30 = 15 minutes, which is legal.
After the delay, the connection time becomes 45 - 31 = 14 minutes, which violates the minimum connection rule. Therefore, P4 becomes illegal and the planner selects only P2.

## 2c. Design choice and alternative

Exhaustive search versus greedy selection.
Exhaustive search evaluates every possible combination whereas a greedy algorithm selects what appears to be the best duty at each step.
The problem with choosing the longest duty first is that it might overlap with smaller duties that together cover more flights.
