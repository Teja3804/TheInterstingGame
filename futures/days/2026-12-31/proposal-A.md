Three proposals, chosen with rule 3 in mind: two are families never tested, each with its own mechanism, and the third is a deliberate dose-response check on an idea that already validated — not a parameter search. All three target the council's main finding that shorts lose money: one gates shorts on the index regime, one gives shorts a fresh-trend tailwind, one tests whether underreaction to big surprises is real on both sides. I am deliberately *not* proposing the mirror of unpredictable(follow=0) — a loser's mirror is near-guaranteed in-sample and proves nothing — nor a re-tuned season, which is a small change to a tested idea.

**1. market_direction, window=126 — gate the side on the index regime**

Reason: This is the only family that conditions the trading side on the Nifty trend, and shorting the weakest large caps should work far better when the index itself is below its half-year average, because falling prices then have the market's weight and institutional risk-off behind them; the same gate also keeps longs out of the index's own downtrends.

Would prove it wrong: Validation shorts still losing money despite being taken only below the index average; or development not clearly beating the unfiltered momentum_skip(126, share=0.15) baseline (0.243%/month dev, 1.106% validation); or the gate so rarely flipping short that the backtest is effectively long-only, which under rule 2 would make the number uninformative about the short side.

```json
{
 "family": "market_direction",
 "params": {
  "window": 126
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Weak large caps fall most reliably when the Nifty itself is below its half-year average, so gating the side on the index trend removes the headwind that has made shorts lose money in most tests."
}
```

**2. average_cross, fast=10, slow=63, follow=1, market=0 — the first cross after a long separation**

Reason: The menu's "at least 10 sessions on the other side" condition turns a normally noisy crossover into a regime-change signal — the first cross after a long separation tends to coincide with a real fundamental inflection, and anchored investors plus slow institutional repositioning make the repricing drift rather than happen at once.

Would prove it wrong: Development under roughly 0.3%/month, negative validation, or profit coming entirely from the long side — down-cross shorts already face the survivorship headwind of rule 2, so if they still lose here the fresh-cross edge does not exist.

```json
{
 "family": "average_cross",
 "params": {
  "fast": 10,
  "slow": 63,
  "follow": 1,
  "market": 0
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "The first cross of the 10-session average past the 63-session one after at least 10 sessions on the other side marks a genuine trend change, and slow repositioning by anchored investors makes prices drift in the new direction."
}
```

**3. shock_follow, atrs=4 — dose-response check on a clean validator**

Reason: T0002 (atrs=2, +1.245% validation) is among the few tests that validated clearly, and this is a mechanism check rather than a tune: if those profits come from slow diffusion of surprising news, a 4-ATR move on double volume — an unambiguous information event — should show at least as much drift per trade, with fewer but higher-quality signals; exits are kept identical to T0002 so shock size is the only thing changing.

Would prove it wrong: Per-trade profit collapsing at atrs=4, or the short side alone losing money, which would say the atrs=2 result was noise rather than underreaction; also, if signals become so rare that the monthly return cannot meaningfully scale toward the goal, the idea is impractical however real the drift.

```json
{
 "family": "shock_follow",
 "params": {
  "atrs": 4
 },
 "exits": {
  "stop_atr": 1.5,
  "target_r": 2.5,
  "max_hold": 15
 },
 "hypothesis": "If shock profits come from slow diffusion of surprising news, a 4-ATR move on twice the usual volume should drift at least as profitably per trade as the already-validated 2-ATR version."
}
```

Every number above is quoted from the project's own reported results; the outcomes of these three are to be read only from what the code shows, and none of this is a promise of performance or a suggestion to trade with real money.