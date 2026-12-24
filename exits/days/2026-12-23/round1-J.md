The exit data shows two consistent timing problems. Rank‑faded exits (4300 trades) close positions after temporary rank dips, producing early negative P&L (‑0.11/‑0.13 at 1‑3d) but positive later returns (+0.24/+0.39 at 10‑20d), meaning we sell on noise and miss the trend’s continuation. Profit‑taking exits (3199 trades) exhibit the same pattern: early reversal (‑0.10/‑0.12 at 1‑3d) but a strong late tail (+0.72 at 20d), indicating we close winners before the trend’s final leg. In both cases the replacement system compensates with a solid edge (+0.47/+0.58/+0.46 overall; +0.51/+0.70/+0.56 after rank fading), but the exits themselves are mistimed, cutting positions that would have turned profitable had they been held longer.

```json
{"rule": {"keep_rank": 0.7, "swap_lead": 0.3}, "why": "Rank faded exits suffer early negative P&L (-0.11/-0.13 at 1-3d) but positive late (+0.24/+0.39 at 10-20d), indicating we sell on temporary dips; raising keep_rank retains positions through noise, and swap_lead=0.3 ensures we only replace fading stocks when a meaningfully better candidate appears, capturing the +0.51/+0.70/+0.56 replacement edge."}
```

```json
{"rule": {"winner_slack": 0.3, "winner_from": 1}, "why": "Sold-at-profit exits show early reversal (-0.10/-0.12 at 1-3d) but strong late trend (+0.72 at 20d); winner_slack=0.3 with winner_from=1 allows winners to endure moderate rank decline within profit, capturing more of the trend and reducing premature exits that miss the tail, while the system's +0.47/+0.58/+0.46 swap benefit still applies."}
```