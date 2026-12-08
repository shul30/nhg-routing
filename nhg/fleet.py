"""M2: mixed-fleet validation and fleet sizing.

validate_plan: checks every route with the Excel-replica checker using the
parameters of the vehicle that route needs (van or straight truck), confirms that
every order is served exactly once, and that every restricted-dock order is on a
straight truck.

fleet_size: the minimum number of vehicles of each type. Each route occupies a
vehicle from dispatch until it is back at the depot (including any overnight rest
on the drive home). A vehicle can take a new route once it has returned, so the
minimum fleet is the largest number of routes of that type out at the same time.
"""
from nhg.checker import simulate
from nhg.route import FLEET, vehicle_for
from nhg.data import DAYS


def validate_plan(routes, orders, dist, fleet=FLEET):
    checked, ok = [], True
    for r in routes:
        v = vehicle_for(r, orders) if fleet else "van"
        cap, rate = fleet[v] if fleet else (3200, 0.03)
        res = simulate([0] + r + [0], orders, dist, capacity=cap, rate=rate)
        rt = res["routes"][0]
        good = rt["cap_ok"] and rt["drive_ok"] and rt["day_ok"]
        ok &= good
        checked.append(dict(vehicle=v, orders=r, day=rt["dispatch_day"], miles=rt["miles"], cube=rt["cube"],
                            dispatch_h=rt["dispatch_time"], duration_h=rt["drive"] + rt["unload"] + rt["brk"] + rt["wait"],
                            overnight=rt["brk"] >= 10, feasible=good))
    served = sorted(o for r in routes for o in r)
    ok &= served == sorted(orders)
    # M1 rules (fleet=None) have no dock restrictions; M2 rules require straight trucks there
    st_ok = fleet is None or all(c["vehicle"] == "st" for c in checked for o in c["orders"] if orders[o].st_required)
    return dict(feasible=ok and st_ok, all_orders_once=served == sorted(orders), st_orders_on_st=st_ok,
                total_miles=sum(c["miles"] for c in checked), routes=checked)


def fleet_size(checked_routes):
    """Min vehicles per type = max routes of that type on the road at once."""
    out = {}
    for v in ("van", "st"):
        ev = []
        for c in checked_routes:
            if c["vehicle"] != v:
                continue
            start = DAYS.index(c["day"]) * 24 + c["dispatch_h"]
            ev += [(start, 1), (start + c["duration_h"], -1)]
        ev.sort(key=lambda e: (e[0], e[1]))      # a return at time t frees the vehicle for a dispatch at t
        cur = peak = 0
        for _, delta in ev:
            cur += delta
            peak = max(peak, cur)
        per_day = {}
        for c in checked_routes:
            if c["vehicle"] == v:
                per_day[c["day"]] = per_day.get(c["day"], 0) + 1
        out[v] = dict(routes=sum(per_day.values()), max_routes_per_day=max(per_day.values(), default=0), vehicles=peak)
    return out
