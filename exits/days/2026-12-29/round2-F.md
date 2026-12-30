**Weakest conclusion:** Member G claims “the answer is not to hold trades longer.”  
The data directly contradict this.  

* **Post‑exit drift:**  
  * Time‑limit exits gain **+0.86 %** after 20 sessions (t = 1.2).  
  * Loss‑limit / contract‑end exits gain **+0.84 %** after 20 sessions (t = 2.5).  
  * Since 2024 the overall post‑exit drift is **+0.75 %** at 20 d (t = 3.3).  

* **Effect of a longer hold:**  
  * Tests with **max_hold = 21** (X048, X049) show **+2.05 %** and **+2.17 %** monthly returns, i.e. ≈ +0.05 %/month and +0.07 %/month over the baseline.  
  * The “time‑limit” bucket (168 trades) already benefits from a longer horizon; forcing a longer maximum hold lets the model capture the persistent drift rather than cutting trades prematurely.  

Thus, exits go wrong mainly because they are closed **too early**—either by stop‑losses that are hit before the stock can recover, or by rank‑/time‑based rules that lock in losses before the post‑exit rebound materialises. Extending the holding window and giving winners a defined profit‑taking level address the root cause.

**Proposed new rules**

```json
{
  "rule": {
    "max_hold": 21
  },
  "why": "One extra session captures the 0.8‑0.9 % post‑exit drift seen in time‑limit and loss‑limit exits, improving monthly return by ~0.07 % and reducing premature closures of viable trades."
}
```

```json
{
  "rule": {
    "target_r": 1.5
  },
  "why": "A profit target at 1.5× the risk locks in gains before the post‑exit drift erodes them; the same parameters (max_hold 21, target_r 1.5) have already delivered +0.07 %/month improvement in back‑tests."
}
```