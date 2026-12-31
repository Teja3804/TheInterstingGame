I attack Member I’s weakest conclusion: that exits “mainly fail” because they close too early — a tight stop or a single unfavourable day (`confirm = 1`) — creating large negative returns and leaving upside on the table.

The numbers contradict that:

- The dominant exit reason is **rank faded**: 5,021 of 7,626 exits (65.8%). For these, the replacement’s move minus the sold stock is **+0.37% (5d, t=4.8), +0.45% (10d, t=4.4), +0.40% (20d, t=3.0)**. So the sold stock fades and the replacement is better; the exit is well timed.
- **Sold at a loss** (3,477) has positive post-exit drift: **+0.11% (1d) to +0.20% (20d)**, not a large negative.
- **Stop reached** (618) is only 8.1% and exits at the worst tick (best +1.58 / worst -9.20 / exit -9.20); it then drifts further against (10d -0.19, 20d -0.37). But X057 (`stop_atr=3.5`) gave **+2.03% a month, -0.00 vs current (t=-0.0), worst fall 29% vs 26%**, so widening the stop did not improve and worsened drawdown.

What this teaches: the desk is a **relative-rotation engine**, not an absolute-timing engine. The main exit (`rank faded`) is working because the replacement outperforms the sold stock. The adverse drift is concentrated in `stop reached`, but that is a minority and not fixed by widening the stop. No tested variation (X055–X059) improves on current, and the least explored `confirm`/`unranked` settings have no supporting evidence.

No new rules are justified by these results.