Exits go wrong mainly on stop/loss-limit exits: stopped stocks rebound (+0.49% the next session and +0.80% over 20 sessions) and replacements underperform after stop exits (-0.30% at 5 days), so the 3 ATR stop is being whipsawed by noise. Elsewhere the post-exit drift is small and the replacement edge mostly offsets it; since 2024 the drift is uniformly positive, suggesting single-evening rank drops are exiting a touch early.

```json
{"rule": {"stop_atr": 4.5}, "why": "Widening the stop from 3 to 4.5 ATR reduces loss-limit exits that are followed by strong rebounds, since stopped stocks gain next session and replacements underperform after stop exits."}
```

```json
{"rule": {"confirm": 2}, "why": "Requiring two consecutive evenings out of favour filters one-day rank noise, which is costly since 2024 because exited stocks keep drifting up while the replacement edge is only modest."}
```