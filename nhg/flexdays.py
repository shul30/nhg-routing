"""M2: flexible delivery days.

Assumptions (stated on the slide and in the report):
  1. A store's delivery on a given day moves as one bundle (all of that day's orders).
  2. A bundle may move one day earlier or later (Mon..Fri, no wrap-around).
  3. Visit frequency is kept: a store never gets two bundles on the same day.
  4. Dock workload stays balanced: each day's total cube must lie within
     +/- BAND of the weekly average (violations are penalised until fixed).

Search: first-improvement local search over day assignments. Each candidate move is
scored by re-planning the two affected days with fleet-aware Clarke-Wright (fast),
plus a large penalty per ft3 outside the workload band. Routes for the final day
assignment are then optimised with local search and Simulated Annealing.
"""
from collections import defaultdict
from dataclasses import replace
from nhg.data import DAYS
from nhg.heuristics import savings_day
from nhg.route import evaluate_route

BAND = 0.15
PENALTY = 1.0          # miles per ft3 outside the band (large: balance comes first)


def bundles(orders):
    b = defaultdict(list)
    for k, o in orders.items():
        b[(o.zip, o.day)].append(k)
    return dict(b)


def with_days(orders, assign):
    """assign: {(zip, original_day): new_day} -> new orders dict with days changed."""
    return {k: replace(o, day=assign.get((o.zip, o.day), o.day)) for k, o in orders.items()}


def day_cube(orders):
    c = {d: 0 for d in DAYS}
    for o in orders.values():
        c[o.day] += o.cube
    return c


def band_violation(cube, lo, hi):
    return sum(max(0, lo - v) + max(0, v - hi) for v in cube.values())


def optimise_days(orders, dist, max_passes=20, **kw):
    total = sum(o.cube for o in orders.values())
    lo, hi = (1 - BAND) * total / 5, (1 + BAND) * total / 5
    base = bundles(orders)                      # keys: (zip, original_day)
    assign = {key: key[1] for key in base}      # current day of each bundle
    cur_orders = dict(orders)

    def day_miles(od, day):
        ids = [k for k, o in od.items() if o.day == day]
        return sum(evaluate_route(r, od, dist, **kw)[1] for r in savings_day(ids, od, dist, **kw))

    miles = {d: day_miles(cur_orders, d) for d in DAYS}
    cube = day_cube(cur_orders)
    score = sum(miles.values()) + PENALTY * band_violation(cube, lo, hi)
    log = [dict(step=0, miles=sum(miles.values()), violation=band_violation(cube, lo, hi))]
    moves = []
    for _ in range(max_passes):
        improved = False
        for key in sorted(base):
            zip_, orig = key
            d = assign[key]
            # candidate days: within one day of the ORIGINAL day (so a bundle never drifts further)
            for nd in (DAYS[i] for i in (DAYS.index(orig) - 1, DAYS.index(orig), DAYS.index(orig) + 1)
                       if 0 <= i < 5 and DAYS[i] != d):
                if any(assign[k2] == nd for k2 in base if k2[0] == zip_):   # keep visit frequency
                    continue
                trial = {k: (replace(o, day=nd) if k in base[key] else o) for k, o in cur_orders.items()}
                c2 = dict(cube); moved = sum(orders[k].cube for k in base[key]); c2[d] -= moved; c2[nd] += moved
                m2 = dict(miles); m2[d] = day_miles(trial, d); m2[nd] = day_miles(trial, nd)
                s2 = sum(m2.values()) + PENALTY * band_violation(c2, lo, hi)
                if s2 < score - 1e-9:
                    cur_orders, cube, miles, score = trial, c2, m2, s2
                    moves.append(dict(store=zip_, original_day=key[1], from_day=d, to_day=nd, cube=moved))
                    assign[key] = nd
                    improved = True
                    log.append(dict(step=len(moves), miles=sum(miles.values()), violation=band_violation(cube, lo, hi)))
                    break
        if not improved:
            break
    net = [dict(store=k[0], from_day=k[1], to_day=assign[k], cube=sum(orders[o].cube for o in base[k]),
                orders=len(base[k])) for k in sorted(base) if assign[k] != k[1]]
    return dict(orders=cur_orders, assign=assign, moves=moves, net_moves=net, log=log, band=(lo, hi), cube=cube,
                cw_miles=sum(miles.values()))
