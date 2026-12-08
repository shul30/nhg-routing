"""Rung 3: Simulated Annealing (M2). Usage: python run_sa.py

Runs SA from two starting plans with 10 fixed seeds each, reports best / mean / spread,
verifies the best plan with the Excel-replica checker, and writes its sequence, driver
schedule and a convergence chart.
"""
import json, os, statistics as st, time, warnings
warnings.filterwarnings("ignore")
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from nhg.data import load_orders, load_distances, DAYS
from nhg.heuristics import savings_day, nearest_neighbor_day, plan_week, flatten
from nhg.local_search import improve_week
from nhg.annealing import anneal_week
from nhg.route import evaluate_route, route_to_sequence
from nhg.checker import simulate
from nhg.report import driver_schedule, route_summary, write_csv

SEEDS, ITERS, T0 = range(10), 60000, 20.0
orders, dist = load_orders(), load_distances()
cities = pd.read_excel("data/deliveries.xlsx", "LocationTable", dtype={"ZIP": str}).set_index("ZIP")["CITY"].to_dict()
for d in ("results", "results/schedules", "results/sequences", "results/figures"):
    os.makedirs(d, exist_ok=True)
miles = lambda plan: sum(evaluate_route(r, orders, dist)[1] for rs in plan.values() for r in rs)

starts = {
    "CW + Local Search": improve_week(plan_week(savings_day, orders, dist), orders, dist, strategy="best")[0],
    "Nearest Neighbor": plan_week(nearest_neighbor_day, orders, dist),
}
summary, best_overall = {}, None
for name, start in starts.items():
    runs = []
    for s in SEEDS:
        t0 = time.perf_counter()
        plan, traces = anneal_week(start, orders, dist, seed=s, iters=ITERS, t_start=T0)
        runs.append(dict(seed=s, miles=miles(plan), routes=len(flatten(plan)), runtime=time.perf_counter() - t0,
                         plan=plan, traces=traces))
    ms = [r["miles"] for r in runs]
    best = min(runs, key=lambda r: (r["miles"], r["seed"]))
    summary[name] = dict(start_miles=miles(start), best=best["miles"], best_seed=best["seed"], mean=round(st.mean(ms), 1),
                         sd=round(st.pstdev(ms), 1), worst=max(ms), mean_runtime_s=round(st.mean(r["runtime"] for r in runs), 2),
                         all_runs=[round(m) for m in ms])
    print(f"SA from {name:<18} start {summary[name]['start_miles']:>6.0f}  best {best['miles']:>6.0f} (seed {best['seed']})  "
          f"mean {summary[name]['mean']:>7.1f}  sd {summary[name]['sd']:>5.1f}  worst {max(ms):>5.0f}  "
          f"{summary[name]['mean_runtime_s']:.1f}s/run")
    if best_overall is None or best["miles"] < best_overall["miles"]:
        best_overall = dict(best, start=name)

# verify best plan with the full checker and write outputs
seq = route_to_sequence(flatten(best_overall["plan"]))
sched, res = driver_schedule(seq, orders, dist, cities)
rsum = route_summary(res, orders, dist)
write_csv("results/schedules/sa_best_schedule.csv", sched)
write_csv("results/schedules/sa_best_routes.csv", rsum)
open("results/sequences/sa_best.txt", "w").write("\n".join(map(str, seq)) + "\n")
summary["best_plan"] = dict(start=best_overall["start"], seed=best_overall["seed"], total_miles=res["total_miles"],
                            routes=res["n_routes"], feasible=res["feasible"],
                            overnight_returns=sum(r["overnight_rest"] for r in rsum),
                            max_drive_h=max(r["drive_h_to_last_stop"] for r in rsum),
                            max_duty_h=max(r["duty_h_to_last_stop"] for r in rsum))
json.dump(summary, open("results/rung3_sa.json", "w"), indent=2)
print(f"\nBest SA plan: {res['total_miles']:.0f} mi, {res['n_routes']} routes, checker feasible: {res['feasible']}")
print("Saved results/rung3_sa.json, results/sequences/sa_best.txt, results/schedules/sa_best_*.csv")

# convergence chart: current vs best miles over iterations, summed over the 5 days
tr = best_overall["traces"]
its = [x[0] for x in tr[DAYS[0]]]
cur = [sum(tr[dy][k][1] for dy in DAYS) for k in range(len(its))]
bst = [sum(tr[dy][k][2] for dy in DAYS) for k in range(len(its))]
fig, ax = plt.subplots(figsize=(7, 3))
ax.plot(its, cur, color="#E76F51", lw=1, label="current plan (accepts some worse moves)")
ax.plot(its, bst, color="#1F3864", lw=2, label="best plan found")
ax.axhline(summary["CW + Local Search"]["start_miles"], ls=":", color="grey", label="CW + Local Search (start)")
ax.set_xlabel("Iteration (per day)"); ax.set_ylabel("Weekly miles")
ax.legend(frameon=False, fontsize=8); ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig("results/figures/sa_convergence.png", dpi=200)
