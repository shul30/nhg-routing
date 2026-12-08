"""Fast single-day route check, used inside heuristics and brute force.

Encodes how Solution_Check.xlsm treats a route that serves one day's orders:
  - truck reaches the first stop at exactly 8:00 AM (clocks start at depot departure)
  - every delivery must finish by 6:00 PM
  - cumulative drive <= 11 h and on-duty <= 14 h up to the last delivery
  - total cube <= capacity
  - the return leg to the depot is unconstrained (driver may rest on the way back)
Validated against nhg.checker.simulate (see tests/test_route_vs_checker.py).
"""
from nhg.checker import unload_hours, SPEED, DRIVE_MAX, DUTY_MAX, OPEN, CLOSE

EPS = 1e-9


# M2 mixed fleet: vehicle parameters (capacity ft3, unload min per ft3)
VAN = (3200, 0.03)
STRAIGHT_TRUCK = (1400, 0.043)
FLEET = {"van": VAN, "st": STRAIGHT_TRUCK}


def vehicle_for(route, orders):
    """A route must use a straight truck if any of its stores has a restricted dock."""
    return "st" if any(orders[o].st_required for o in route) else "van"


def evaluate_route(route, orders, dist, depot="01887", capacity=3200, rate=0.03, fleet=None):
    """route: list of order IDs (no depot zeros). Returns (feasible, miles, info).
    If fleet is given (e.g. FLEET), the vehicle type is chosen from the route's stores
    and its capacity / unload rate override `capacity` and `rate` (M2 mixed fleet)."""
    if not route:
        return True, 0.0, {}
    if fleet is not None:
        capacity, rate = fleet[vehicle_for(route, orders)]
    if sum(orders[o].cube for o in route) > capacity:
        return False, None, {"reason": "capacity"}
    day = orders[route[0]].day
    if any(orders[o].day != day for o in route):
        return False, None, {"reason": "mixed days"}

    prev = depot
    miles = 0.0
    t = OPEN
    drive = duty = 0.0
    for k, o in enumerate(route):
        z = orders[o].zip
        d = dist[prev][z]
        miles += d
        h = d / SPEED
        drive += h
        duty += h
        if drive > DRIVE_MAX + EPS or duty > DUTY_MAX + EPS:
            return False, None, {"reason": "hours", "stop": k}
        if k > 0:
            t += h
        u = unload_hours(orders[o].cube, rate)
        if t + u > CLOSE + EPS or duty + u > DUTY_MAX + EPS:
            return False, None, {"reason": "window/duty", "stop": k}
        t += u
        duty += u
        prev = z
    miles += dist[prev][depot]
    return True, miles, {"drive_h": drive, "duty_h": duty, "last_departure": t}


def route_to_sequence(routes):
    """[[85, 87], [76]] -> [0, 85, 87, 0, 76, 0] (format for the Excel tool)."""
    seq = [0]
    for r in routes:
        seq += list(r) + [0]
    return seq
