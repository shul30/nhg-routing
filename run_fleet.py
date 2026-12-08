"""M2: mixed fleet (vans + straight trucks) and fleet sizing.  Usage: python run_fleet.py

Straight trucks: 1,400 ft3, unloading 0.043 min/ft3. Any route serving a restricted-dock
store must use a straight truck; every other route uses a van. Methods: Clarke-Wright,
then local search, then Simulated Annealing (10 seeds), all fleet-aware.
"""
import json, os, statistics as st, time, warnings
warnings.filterwarnings("ignore")
from nhg.data import load_orders, load_distances
from nhg.heuristics import savings_day, plan_week, flatten
from nhg.local_search import improve_week
from nhg.annealing import anneal_week
from nhg.route import FLEET, route_to_sequence
from nhg.fleet import validate_plan, fleet_size

orders, dist = load_orders(), load_distances()
os.makedirs("results/sequences", exist_ok=True)
n_st = sum(o.st_required for o in orders.values())
print(f"{n_st} of {len(orders)} orders ({len({o.zip for o in orders.values() if o.st_required})} stores) need a straight truck\n")

rows = []
def report(label, routes, fleet, runtime):
    v = validate_plan(routes, orders, dist, fleet)
    fs = fleet_size(v["routes"])
    row = dict(method=label, miles=round(v["total_miles"]), feasible=v["feasible"], runtime_s=round(runtime, 2),
               van_routes=fs["van"]["routes"], st_routes=fs["st"]["routes"],
               vans_needed=fs["van"]["vehicles"], st_needed=fs["st"]["vehicles"],
               overnight=sum(c["overnight"] for c in v["routes"]))
    rows.append(row)
    print(f"{label:<40} {row['miles']:>6} mi  routes {row['van_routes']:>2} van + {row['st_routes']:>2} ST  "
          f"fleet {row['vans_needed']} vans + {row['st_needed']} ST  {runtime:5.1f}s  feasible: {v['feasible']}")
    return v

# --- reference: M1 van-only plans (restricted docks ignored, as in the M1 rules) ---
print("M1 van-only plans (fleet sizing only; these ignore the dock restrictions):")
t = time.perf_counter(); cw_ls, _ = improve_week(plan_week(savings_day, orders, dist), orders, dist, strategy="best")
report("M1: CW + Local Search (vans only)", flatten(cw_ls), None, time.perf_counter() - t)
sa_vans, _ = anneal_week(cw_ls, orders, dist, seed=0, iters=60000, t_start=20.0)
report("M1: Simulated Annealing (vans only)", flatten(sa_vans), None, 0)

# --- M2 mixed fleet ---
print("\nM2 mixed fleet (straight trucks required at restricted docks):")
t = time.perf_counter(); cw = plan_week(savings_day, orders, dist, fleet=FLEET)
report("M2: Clarke-Wright", flatten(cw), FLEET, time.perf_counter() - t)
# comparison: two separate fleets that never share routes (ST routes carry only restricted-dock orders)
from nhg.route import VAN, STRAIGHT_TRUCK
t = time.perf_counter(); sep = []
for st_group, (cap, rate) in ((True, STRAIGHT_TRUCK), (False, VAN)):
    sub = {k: o for k, o in orders.items() if o.st_required == st_group}
    p, _ = improve_week(plan_week(savings_day, sub, dist, capacity=cap, rate=rate), sub, dist, strategy="best", capacity=cap, rate=rate)
    sep += flatten(p)
report("M2: Separate fleets (no shared routes) + LS", sep, FLEET, time.perf_counter() - t)
t = time.perf_counter(); ls, _ = improve_week(cw, orders, dist, strategy="best", fleet=FLEET)
report("M2: CW + Local Search", flatten(ls), FLEET, time.perf_counter() - t)
sa_runs = []
for s in range(10):
    t = time.perf_counter()
    p, _ = anneal_week(ls, orders, dist, seed=s, iters=60000, t_start=20.0, fleet=FLEET)
    sa_runs.append((sum(c["miles"] for c in validate_plan(flatten(p), orders, dist, FLEET)["routes"]), s, p, time.perf_counter() - t))
best = min(sa_runs, key=lambda x: (x[0], x[1]))
v = report(f"M2: Simulated Annealing (best of 10, seed {best[1]})", flatten(best[2]), FLEET, best[3])
ms = [x[0] for x in sa_runs]
print(f"   SA over 10 seeds: mean {st.mean(ms):.0f}, sd {st.pstdev(ms):.0f}, worst {max(ms):.0f}")

open("results/sequences/m2_mixed_fleet_best.txt", "w").write("\n".join(map(str, route_to_sequence(flatten(best[2])))) + "\n")
json.dump(dict(table=rows, sa_mixed_runs=[round(m) for m in ms],
               best_routes=[dict(vehicle=c["vehicle"], day=c["day"], orders=c["orders"], miles=c["miles"],
                                 cube=c["cube"], overnight=c["overnight"]) for c in v["routes"]]),
          open("results/m2_mixed_fleet.json", "w"), indent=2)
print("\nSaved results/m2_mixed_fleet.json and results/sequences/m2_mixed_fleet_best.txt")
