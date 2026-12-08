"""Rung 3: Simulated Annealing on a single day's routes.

Same moves as local search (2-Opt, Relocate, Swap), chosen at random. A move that
saves miles is always accepted; a move that adds `delta` miles is accepted with
probability exp(-delta / T). T cools geometrically from t_start to t_end, so the
search explores widely at first and settles later. The best legal plan seen is
returned, then polished with best-improvement local search.

Every candidate route is checked with nhg.route.evaluate_route, so the plan is
always legal. Randomness comes from a seeded random.Random, so runs reproduce.
"""
import math, random
from nhg.route import evaluate_route
from nhg.local_search import improve_day


def _cost(route, orders, dist, cache, **kw):
    if not route:
        return 0.0
    key = tuple(route)
    if key not in cache:
        ok, miles, _ = evaluate_route(route, orders, dist, **kw)
        cache[key] = miles if ok else None
    return cache[key]


def _random_move(routes, rng):
    """Return (a, b, new_a, new_b); b is None for single-route moves."""
    R = len(routes)
    kind = rng.random()
    if kind < 0.3:                                   # 2-Opt
        a = rng.randrange(R); r = routes[a]
        if len(r) < 3:
            return None
        i, j = sorted(rng.sample(range(len(r)), 2))
        return a, None, r[:i] + r[i:j + 1][::-1] + r[j + 1:], None
    if kind < 0.75:                                  # Relocate
        a = rng.randrange(R); ra = routes[a]
        i = rng.randrange(len(ra)); o = ra[i]; rest = ra[:i] + ra[i + 1:]
        b = rng.randrange(R)
        if b == a:
            p = rng.randrange(len(rest) + 1)
            return a, None, rest[:p] + [o] + rest[p:], None
        rb = routes[b]; p = rng.randrange(len(rb) + 1)
        return a, b, rest, rb[:p] + [o] + rb[p:]
    if R < 2:                                        # Swap
        return None
    a, b = rng.sample(range(R), 2)
    ra, rb = routes[a][:], routes[b][:]
    i, j = rng.randrange(len(ra)), rng.randrange(len(rb))
    ra[i], rb[j] = rb[j], ra[i]
    return a, b, ra, rb


def anneal_day(routes, orders, dist, seed=0, iters=40000, t_start=30.0, t_end=0.05,
               polish=True, trace=None, **kw):
    rng = random.Random(seed)
    routes = [list(r) for r in routes if r]
    cache = {}
    cost = [_cost(r, orders, dist, cache, **kw) for r in routes]
    cur = sum(cost)
    best, best_routes = cur, [r[:] for r in routes]
    alpha = (t_end / t_start) ** (1.0 / iters)
    T = t_start
    for it in range(iters):
        if trace is not None and it % 500 == 0:
            trace.append((it, cur, best))
        mv = _random_move(routes, rng)
        T *= alpha
        if mv is None:
            continue
        a, b, na, nb = mv
        ca = _cost(na, orders, dist, cache, **kw)
        if ca is None:
            continue
        if b is None:
            delta = ca - cost[a]
        else:
            cb = _cost(nb, orders, dist, cache, **kw)
            if cb is None:
                continue
            delta = ca + cb - cost[a] - cost[b]
        if delta <= 0 or rng.random() < math.exp(-delta / T):
            routes[a], cost[a] = na, ca
            if b is not None:
                routes[b], cost[b] = nb, cb
            if any(not r for r in routes):
                keep = [k for k, r in enumerate(routes) if r]
                routes, cost = [routes[k] for k in keep], [cost[k] for k in keep]
            cur += delta
            if cur < best - 1e-9:
                best, best_routes = cur, [r[:] for r in routes]
    if polish:
        best_routes, _ = improve_day(best_routes, orders, dist, strategy="best", **kw)
    return best_routes


def anneal_week(plan, orders, dist, seed=0, **kw):
    out, traces = {}, {}
    for k, (day, routes) in enumerate(plan.items()):
        tr = []
        out[day] = anneal_day(routes, orders, dist, seed=seed * 101 + k, trace=tr, **kw)
        traces[day] = tr
    return out, traces
