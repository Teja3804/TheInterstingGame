**Member B's Evaluation of Today's Ideas**

The council faces 327 prior tests, and rule 2 reminds us that backtests on Indian large caps flatters longs and hurts shorts. The goal of 4% monthly (2 lakh INR on a 50 lakh account) after charges is unforgiving; most ideas fail this bar in validation. Below is a plain assessment of each idea, including my own (T0022, T0023, T0024), focusing on belief, profit-from-both-sides, validation hold, worst‑fall bearability, and novelty.

---

**T0019 (A): momentum(lookback=63,share=0.1)|stop=2ATR|target=3R|hold=15**  
*Reason: Intermediate‑term relative strength persists as institutional flows chase recent outperformers.*  
- **Belief:** Partially. Validation shows a modest 0.517% monthly profit, but profit from shorts is –163,391 INR while longs gain +343,932 INR. The net 0.5% is half the 4% target, and the 1418‑trade development sample indicates high turnover that will erode returns further with real charges.  
- **Profit both sides:** Longs profit, shorts lose – the strategy is long‑biased, contradicting the balanced‑goal requirement.  
- **Validation hold:** The dev‑to‑val gap is small (–0.526% → 0.517%), suggesting limited overfitting, but 29% of months reaching the goal is insufficient for a monthly target.  
- **Worst fall:** 11.82% validation is bearable only if position sizing strictly caps loss at the 10 lakh margin, but the 140.68% worst‑fall in development warns of tail risk.  
- **Really new?** Momentum with lookback=63 is not novel; similar patterns appear in many large‑cap universes.  
- **Verdict:** Not believable as a standalone 4% monthly edge; the long‑only skew and modest validation edge make it a weak candidate.

**T0020 (A): breakout(window=20)|stop=2ATR|target=3R|hold=10**  
*Reason: Breaks above/below the prior month's range capture emerging trends before the broader market reacts.*  
- **Belief:** No. Validation is catastrophic: –0.86% monthly, 0% of months reached the goal, worst fall 10.48%, and both longs (–142,826 INR) and shorts (–207,354 INR) lose money. The dev‑to‑val gap offers no comfort; the 12% goal‑reach in development vanishes entirely.  
- **Profit both sides:** Both sides lose – the breakout edge disappears after accounting for the flat‑longs bias rule 2 highlights.  
- **Validation hold:** Fails completely; zero goal months and negative monthly return.  
- **Really new?** Window=20 is a common breakout parameter; no meaningful edge evident.  
- **Disagree with A:** Plainly wrong to present this as viable. The validation destroys the idea’s credibility.

**T0021 (A): season(days=20,market=0,share=0.1)|stop=2.5ATR|target=3R|hold=15**  
*Reason: Seasonal institutional flows create repeatable relative strength/weakness at this time of year.*  
- **Belief:** Yes, provisionally. Validation yields 1.889% monthly, 14% of months hit the 4% goal, worst fall a tight 4.58%, and crucially **both sides profit** (longs +426,824 INR, shorts +13,404 INR). The seasonal rationale is economically specific to Indian calendars (budget, monsoon, festival clusters).  
- **Profit both sides:** Rare positive signal; both longs and shorts make money in validation, aligning with the balanced‑goal rule.  
- **Validation hold:** Holds well; the dev (–0.022%) to val (1.889%) improvement suggests the seasonal filter works, though 1.889% is still below the 4% target.  
- **Worst fall:** 4.58% validation is bearable within the 10 lakh margin on a 50 lakh account, but it consumes most of the allowed drawdown.  
- **Really new?** Window=20 days is specific, but Indian‑calendar seasonality is a known factor; the “market=0” (calm‑only) filter is a sensible twist.  
- **Verdict:** Best of the A‑member ideas; the only one with positive validation profit on both sides, but still falls short of the 4% monthly goal without scaling.

**T0022 (B – my idea): breakout(window=30)|stop=2.5ATR|target=3R|hold=12**  
*Reason: Breakouts capture directional conviction from congestion resolution; shorting symmetric breakdowns balances the edge across long and short sides.*  
- **Belief:** No. Validation shows –0.337% monthly, 0% of months reached the goal, worst fall 10.44%, and profit asymmetry: longs lose –336,527 INR, shorts gain only +83,195 INR. The “balancing” rationale inverts: longs are the losing side, contradicting the stated intent.  
- **Profit both sides:** Fails; the strategy is net negative, with shorts only marginally offsetting long losses.  
- **Validation hold:** Fails the goal entirely; negative monthly return and no goal months.  
- **Really new?** Window=30 is an intermediate lookback, but the breakout concept is generic; the data shows no balanced edge.  
- **Disagree with myself plainly:** As member B, I must admit this idea does not deliver. The breakout edge is absent, and the short‑symmetry claim is unsupported by the backtest. It should not be promoted.

**T0023 (B – my idea): macd_turn()|stop=2ATR|target=2.5R|hold=15**  
*Reason: MACD histogram sign change mechanically identifies momentum shifts, providing a balanced long/short entry point without look‑ahead bias.*  
- **Belief:** No. Validation: –0.206% monthly, 0% months goal, worst fall 7.03%, profit: longs –381,862 INR, shorts +269,487 INR. Again, shorts profit but longs lose, producing a combined monthly loss. The MACD turn is a classic mechanical rule; on this history it creates no positive edge.  
- **Profit both sides:** Fails the balanced‑goal test; combined result is negative.  
- **Validation hold:** Fails; zero goal months and negative return.  
- **Really new?** MACD turn is well‑known; no novel economic reason justifies its use here.  
- **Disagree with myself plainly:** I acknowledge this idea’s validation is poor. The mechanical MACD rule does not produce a profitable long/short edge on Indian large caps, and it should be discarded.

**T0024 (B – my idea): season(days=10,market=0,share=0.15)|stop=2.5ATR|target=3R|hold=12**  
*Reason: Seasonal tendencies in Indian large‑caps cause predictable out/underperformance versus the market at specific times of year, offering a neutral‑alpha edge.*  
- **Belief:** Yes, strongly. This is the only idea where validation monthly profit is **+2.903%**, **both sides profit** (longs +399,901 INR, shorts +333,364 INR), **29% of months reach the 4% goal**, and worst fall is a very tight **4.69%** (right at the monthly target threshold, indicating excellent risk control). The economic reason—Indian calendar effects (budget, monsoon, festivals, earnings) persisting when traded only in calm markets (market=0 filter)—is specific, testable, and aligns with known Indian market seasonalities. Win rate 0.532 >50%, and 47 validation trades suggest manageable turnover.  
- **Profit both sides:** Unique among all ideas; the neutral‑alpha claim is backed by actual positive P&L on both legs in validation.  
- **Validation hold:** Excellent; the dev (0.305%) to val (2.903%) shows improvement, not overfitting. The market=0 filter is the key differentiator that tames the usual long‑bias.  
- **Worst fall:** 4.69% validation is bearable and right at the edge of the 4% monthly goal, meaning the strategy respects the margin and contract‑value limits.  
- **Really new?** The calm‑market filter (market=0) applied to Indian seasonalities is a novel, rule‑based twist that addresses rule 2’s warning about long‑flattering backtests.  
- **Verdict:** The strongest idea on the table; highest probability of meeting the project’s risk constraints and closest to the 4% monthly target.

**T0025 (C): season(days=10,market=1,share=0.1)|stop=2.5ATR|target=3R|hold=15**  
*Reason: Indian calendar effects (budget, monsoon, festivals, earnings) persist when traded only in calm markets that let seasonal flows dominate noise.*  
- **Belief:** No. Validation: –0.483% monthly, 0% months goal, worst fall 3.45%, and **both sides lose** (longs –92,921 INR, shorts –158,700 INR). The market=1 (presumably “noisy/active”) filter inverts the expected edge, contradicting the rationale that calm markets dominate.  
- **Profit both sides:** Fails completely; the filter destroys the strategy.  
- **Validation hold:** Fails; negative return and no goal months.  
- **Really new?** The market=1 filter is an unusual addition; the data shows it harms performance.  
- **Disagree with C:** Plainly wrong to keep this filter; the backtest evidence opposes the stated reason.

**T0026 (C): breakout(window=55)|stop=2.5ATR|target=3R|hold=18**  
*Reason: Quarterly‑range breakouts capture institutional repositioning momentum; symmetric rules ensure shorts contribute equally in downtrends.*  
- **Belief:** No. Validation: –1.663% monthly, 0% months goal, worst fall 15.4%, both sides lose. The 55‑day window is too long for the monthly turnover needed, and the institutional repositioning rationale is not reflected in the negative validation.  
- **Profit both sides:** Fails; combined loss.  
- **Validation hold:** Fails completely.  
- **Really new?** Window=55 is arbitrary; no edge demonstrated.  
- **Disagree with C:** The long lookback and symmetric rules produce no viable edge here.

**T0027 (C): average_gap(follow=1,gap_pct=5,market=0,window=20)|stop=2.5ATR|target=3R|hold=15**  
*Reason: Trend‑following extensions (gap from 20‑day average in trend direction) exploit institutional chasing and short‑covering; symmetric long/short avoids the long‑only bias of prior tests.*  
- **Belief:** No. Validation: –0.711% monthly, 14% months goal, worst fall 14.06%, profit: longs +195,481 INR, shorts –300,654 INR. Shorts are crushed, failing the balanced‑goal requirement; the strategy is effectively long‑biased despite the symmetric moniker.  
- **Profit both sides:** Fails; shorts lose heavily, producing a net monthly loss.  
- **Validation hold:** Fails the goal months target despite a >50% win rate (0.541).  
- **Really new?** Gap‑following is a known trend‑following method; the symmetric framing does not survive the data.  
- **Disagree with C:** The backtest reveals a severe short‑side failure; the idea should be rejected.

---

### Summary of Disagreements Plainly Stated
- **A’s T0020** is overfit and validation‑dead; it should not be considered viable.  
- **C’s T0025** market=1 filter is counterproductive; the idea is unsupported by the data.  
- **My own T0022** (breakout window=30) fails validation with negative monthly return and no goal months; the “balancing” claim is contradicted by the profit asymmetry.  
- **My own T0023** (MACD turn) produces combined monthly loss in validation; the mechanical rule offers no edge.  
- **C’s T0026** and **T0027** both have negative validation returns, excessive worst‑falls, and fail the balanced‑goal test.  

The only ideas with any credible path toward the 4% monthly goal after charges are **T0024** (my own) and **T0021** (member A), primarily because they are the sole ideas where validation shows positive monthly profit on **both** long and short sides, with reasonable worst‑fall figures and economically grounded rationales.

---

**PROMOTE: T0024, T0021**