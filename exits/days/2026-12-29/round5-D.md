**Attack on Member H’s weakest conclusion**

H’s weakest claim is: *“Sold at a profit drifts +0.54% at 20d, but the replacement matches it exactly (+0.54%). There is no alpha left on the table from closing winners.”*

That exact replacement number is **not in the table**. The table gives replacement-minus-sold for **every swap** (+0.34 at 20d) and for several categories, but **not** for the sold-at-profit bucket. So H cannot conclude “exactly +0.54” or “no alpha left”; that is an invented comparison.

H’s related claim that the “real leaks are mechanical non-rank exits that cut profitable trades” is also contradicted by the replacement rows:

- **Loss limit or contract end**: replacement minus sold is **+0.19 at 20d**, so the replacement **beat** the sold stock. The +0.84 post-exit drift is not an uncaptured leak.
- **Time limit**: replacement minus sold is **−0.12 at 20d**, so the sold stock beat the replacement by only 0.12, on just **168 trades**, t 1.2. That is not a large mechanical leak.

So H misattributes the problem: the mechanical exits are not mainly cutting winners that the replacement fails to match.

**What these results teach about why exits go wrong**

The exit engine is **not mainly closing too early**.

- **Rank faded is the dominant working bucket**: 5,018 trades, replacement beats the sold stock by **+0.36 / +0.43 / +0.41%** at 5/10/20 sessions. The rank exit is doing its job.
- **Stop reached is also working**: 616 trades peaked at only **+1.62%**, closed at **−9.16%**, and kept falling **−0.47% at 20d**; the replacement beat them by **+0.23% at 20d**. These are broken trades, not premature exits.
- **Longer holding has failed**: X047, X048, X049 and X051 all include `max_hold=21` and none beats the current rule; the best is X049 at **+0.01, t +0.1**.
- **Mechanical exits are not the main leak**: loss-limit/contract-end replacement is **+0.19 at 20d**; time-limit is **−0.12 at 20d** on a tiny sample.

The lesson is: protect the rank-rotation exits, do not extend holding to chase post-exit drift, and treat stop-reached names as broken rather than “early.” The remaining plausible lever is not holding longer; it is reducing giveback from winners and avoiding immediate re-entry into losing names.

**New rules**

```json
{"rule": {"trail": 1.0}, "why": "Sold-at-profit trades peaked at +6.10% but exited at +4.16%, giving back 1.94%. A trailing exit is the least-explored setting and directly targets that giveback without delaying rank-faded exits, which the replacement data says are working."}
```

```json
{"rule": {"cooldown": 5}, "why": "Stop-reached trades are structurally broken: peak +1.62%, exit -9.16%, and -0.47% further at 20d. A cooldown after a loss is a reasoned way to avoid immediately re-opening the same side in a broken name. X047 tested cooldown only together with max_hold=21, which may have masked it; cooldown alone is new."}
```