Rung 0 optimum on 9-order instance: 414 mi. Runtimes measured on macOS-27.2.1-arm64-arm-64bit-Mach-O, Python 3.13.9.

| method                                |   total_miles |   vs_baseline_pct |   routes |   max_routes_per_day |   overnight_returns |   max_drive_h |   max_duty_h |   runtime_s | rung0_miles   | rung0_error_pct   | feasible   |
|:--------------------------------------|--------------:|------------------:|---------:|---------------------:|--------------------:|--------------:|-------------:|------------:|:--------------|:------------------|:-----------|
| Example solution (+ order 7)          |         12301 |               0   |       51 |                   13 |                   0 |         10.5  |        13.5  |       0.102 |               |                   | True       |
| Nearest Neighbor                      |          8561 |             -30.4 |       30 |                    7 |                   8 |          8.78 |        12.75 |       0.003 | 438           | 5.8               | True       |
| Clarke-Wright Savings                 |          6903 |             -43.9 |       29 |                    6 |                  10 |          9.75 |        13.02 |       0.008 | 414           | 0.0               | True       |
| NN + Local Search (first-improvement) |          7659 |             -37.7 |       30 |                    7 |                   9 |          8.8  |        12.98 |       0.229 | 414           | 0.0               | True       |
| NN + Local Search (best-improvement)  |          7212 |             -41.4 |       30 |                    7 |                   8 |          8.3  |        12.98 |       0.435 | 414           | 0.0               | True       |
| CW + Local Search (first-improvement) |          6835 |             -44.4 |       29 |                    6 |                  10 |          9.75 |        12.8  |       0.147 | 414           | 0.0               | True       |
| CW + Local Search (best-improvement)  |          6835 |             -44.4 |       29 |                    6 |                  10 |          9.75 |        12.8  |       0.214 | 414           | 0.0               | True       |
