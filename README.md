NSE's public end-of-day option prices, 2012 to 24 Dec 2026, used by `python -m app.option_test` on `main`.
One row per option that traded: d (session), sym, exp, k (strike), call, o (first trade), c (close), n (contracts).
Kept: stocks among the 150 most traded futures, strikes within 15.5% of the nearest future, up to 48 days to expiry.
Source: nsearchives.nseindia.com (daily F&O files). Do not delete this branch.
