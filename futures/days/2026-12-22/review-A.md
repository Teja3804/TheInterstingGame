**T0007 (A – blend momentum/reversal)**  
Believable. It is the only idea in this batch where validation shows profit on **both** longs (+111k) and shorts (+265k) with a bearable worst fall (–6.4%). The economic reason—balancing 63/126-session trend persistence against 5-session mean-reversion overreaction—is distinct from the single-factor momentum or reversal tests already tried. Development shorts lose (–2.6M), but that is the expected survivorship bias; validation flips them positive, which is the signal we need. Win-rate improves from 48% to 54%. I keep it.

**T0008 (A – average_gap 5% calm)**  
Reject. Development is flat (–0.05%) and shorts bleed (–4.6M). Validation loses on both sides (–2%/mo, 0% goal months). The “institutional rebalancing” story is generic; the numbers do not support it.

**T0009 (A – trend_pullback RSI dip 25 / trend 126)**  
Reject. Development shorts are flat (–8k), validation both sides negative. No symmetric edge. The RSI-dip parameter adds complexity without validation payoff.

**T0010 (B – reversal 5-day)**  
Reject. Development shorts lose 5.6M—catastrophic. Validation 0% goal months, both sides negative. Short-term mean-reversion on large caps is a crowded, overfitted trade; the data confirm it fails here.

**T0011 (B – trend_pullback dip 20 / trend 126)**  
Reject. Development shorts lose 1.4M. Validation worst fall –28% on 48 trades with –3.7%/mo return. A minor parameter tweak (dip 20 vs 25) does not create a new economic idea; it curve-fits the development set and collapses in validation.

**T0012 (B – average_gap 8% calm market=1)**  
Reject. Development negative (–0.05%), shorts –3.5M. Validation shows +0.44% with both sides positive, but only **18 trades**—statistically meaningless. The “calm market” filter is a post-hoc slice; no robust edge.

**T0013 (C – momentum_skip 126 skip 1 month)**  
**Believable.** Validation: +1.1%/mo, **both sides positive** (longs +230k, shorts +287k), worst fall –7.9%, 41 trades, 51% win-rate. The 12-1 momentum skip (6-month lookback excluding recent month) has decades of academic and practitioner support—it avoids the short-term reversal that hurts pure momentum. Development shorts lose (–3.2M) due to survivorship bias, but validation confirms the short leg works on the live universe. This is the strongest economic reason and validation result in the batch.

**T0014 (C – reversal 10-day)**  
Reject. Development shorts –3.2M. Validation shorts –375k (longs +153k). Asymmetric failure; the “overreaction” story does not survive validation.

**T0015 (C – trend_pullback trend 63)**  
Reject. Validation longs –812k, shorts +347k. Asymmetric and negative net. Shortening the trend window to 63 sessions adds no new logic—just another parameter permutation that fails validation.

**T0016 (D – sector_spread 7% 15-session)**  
Reject. Development net ~0 (longs +6M, shorts –5M). Validation net negative, 0% goal months. Sector-mean reversion is a plausible idea, but the 7%/15-day parameters show no edge after costs.

**T0017 (D – average_cross 10/30 market=2)**  
Reject. Only 364 development trades, 4% goal months. Validation negative, 27 trades. Complex regime filter (market=2) is classic overfitting; no economic justification for “jumpy market” improving a simple MA cross.

**T0018 (D – shock_follow 2.5ATR volume)**  
Reject. Development longs –3.6M, shorts +1.0M—**asymmetric by design**. Validation relies entirely on shorts (+166k vs longs –37k). A strategy that only works on the short side in a long-biased universe is not a symmetric long/short system; it is a hidden short bias that will fail when the regime shifts.

---

**PROMOTE: T0013, T0007**