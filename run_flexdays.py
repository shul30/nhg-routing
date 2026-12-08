"""M2: flexible delivery days, on top of the mixed fleet.  Usage: python run_flexdays.py"""
import json, os, statistics as st, time, warnings
warnings.filterwarnings("ignore")
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from nhg.data import load_orders, load_distances, DAYS
from nhg.heuristics import savings_day, plan_week, flatten
from nhg.local_search import improve_week
from nhg.annealing import anneal_week
from nhg.route import FLEET, route_to_sequence
from nhg.fleet import validate_plan, fleet_size
from nhg.flexdays import optimise_days, day_cube, bundles, BAND

orders, dist = load_orders(), load_distances()
cities = pd.read_excel("data/deliveries.xlsx", "LocationTable", dtype={"ZIP": str}).set_index("ZIP")["CITY"].to_dict()
os.makedirs("results/figures", exist_ok=True); os.makedirs("results/sequences", exist_ok=True)

def best_routes(od, seeds=range(10)):
    ls, _ = improve_week(plan_week(savings_day, od, dist, fleet=FLEET), od, dist, strategy="best", fleet=FLEET)
    runs = []
    for s in seeds:
        p, _ = anneal_week(ls, od, dist, seed=s, iters=60000, t_start=20.0, fleet=FLEET)
        v = validate_plan(flatten(p), od, dist, FLEET)
        runs.append((v["total_miles"], s, p, v))
    return min(runs, key=lambda x: (x[0], x[1])), [r[0] for r in runs]

t = time.perf_counter()
res = optimise_days(orders, dist, fleet=FLEET)
t_search = time.perf_counter() - t
flex = res["orders"]
lo, hi = res["band"]
print(f"Day-assignment search: {len(res['moves'])} steps accepted in {t_search:.1f}s; "
      f"net result: {len(res['net_moves'])} of {len(bundles(orders))} store-day deliveries moved "
      f"(workload band {lo:,.0f}-{hi:,.0f} ft3/day)")
for m in res["net_moves"]:
    print(f"  {cities.get(m['store'], m['store']):<16} {m['store']}  {m['from_day']} -> {m['to_day']}  {m['cube']:>5} ft3")

print("\nOptimising routes (local search + SA, 10 seeds) for fixed days and for flexible days ...")
(fixed_best, fixed_all), (flex_best, flex_all) = best_routes(orders), best_routes(flex)
rows = []
for label, (mi, seed, plan, v), allm, od in [("Fixed days (M2 mixed fleet)", fixed_best, fixed_all, orders),
                                             ("Flexible days (M2 mixed fleet)", flex_best, flex_all, flex)]:
    fs = fleet_size(v["routes"]); cube = day_cube(od)
    rows.append(dict(plan=label, miles=round(mi), sa_mean=round(st.mean(allm)), sa_sd=round(st.pstdev(allm)),
                     van_routes=fs["van"]["routes"], st_routes=fs["st"]["routes"], vans=fs["van"]["vehicles"],
                     straight_trucks=fs["st"]["vehicles"], max_day_cube=max(cube.values()), min_day_cube=min(cube.values()),
                     feasible=v["feasible"]))
    print(f"{label:<32} {mi:>6.0f} mi (SA mean {st.mean(allm):.0f})  routes {fs['van']['routes']} van + {fs['st']['routes']} ST  "
          f"fleet {fs['van']['vehicles']} vans + {fs['st']['vehicles']} ST  day cube {min(cube.values()):,}-{max(cube.values()):,}  "
          f"feasible: {v['feasible']}")
saving = rows[0]["miles"] - rows[1]["miles"]
print(f"\nFlexible days save {saving} mi/week ({100*saving/rows[0]['miles']:.1f}%) vs fixed days, mixed fleet")

open("results/sequences/m2_flexdays_best.txt", "w").write("\n".join(map(str, route_to_sequence(flatten(flex_best[2])))) + "\n")
json.dump(dict(assumptions=dict(bundle="store-day", shift="+/-1 day", keep_visit_frequency=True, workload_band=BAND),
               net_moves=res["net_moves"], search_steps=len(res["moves"]), table=rows, search_log=res["log"]),
          open("results/m2_flexdays.json", "w"), indent=2)

# workload chart
c0, c1 = day_cube(orders), day_cube(flex)
fig, ax = plt.subplots(figsize=(7, 3)); x = range(5); w = .38
ax.bar([i - w/2 for i in x], [c0[d] for d in DAYS], w, color="#8D99AE", label="Fixed days")
ax.bar([i + w/2 for i in x], [c1[d] for d in DAYS], w, color="#2A9D8F", label="Flexible days")
ax.axhspan(lo, hi, color="#2A9D8F", alpha=.08, label=f"±{int(BAND*100)}% of average")
ax.set_xticks(list(x)); ax.set_xticklabels(DAYS); ax.set_ylabel("Cube shipped (ft³)")
ax.legend(frameon=False, fontsize=8, ncol=3, loc="upper left"); ax.set_ylim(0, 19000)
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig("results/figures/flexdays_workload.png", dpi=200)
print("Saved results/m2_flexdays.json, results/sequences/m2_flexdays_best.txt, results/figures/flexdays_workload.png")
