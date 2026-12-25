"""One year of NSE stock and Nifty options near the money, two nearest monthly expiries."""
import sys, os, datetime as dt, numpy as np, pandas as pd, nse
nse.PAUSE = 0.6
y, q = (int(v) for v in sys.argv[1].split('q')); os.makedirs('out', exist_ok=True); fr = []; bad = []; n = 0
d = dt.date(y, q, 1); end = (dt.date(y, q, 28) + dt.timedelta(days=7)).replace(day=1) - dt.timedelta(days=1)
while d <= end:
    print(d, flush=True)
    if d.weekday() < 5 or (d.month, d.day) in ((2, 1), (2, 28), (1, 20), (3, 2), (5, 18), (11, 1), (10, 24), (11, 12), (11, 4), (11, 14), (10, 27), (10, 30), (11, 7), (11, 11), (11, 3), (11, 13)):
        try:
            raw = nse._get(nse.contract_path(d))
            if raw is not None:
                c = nse.parse_contracts(nse._unzip(raw)); f = nse.futures_table(c, d)
                m = f[f.i < 2]; px = f[f.i == 0].drop_duplicates('sym').set_index('sym')['s']
                keep = m[['sym', 'exp']].drop_duplicates()
                o = c[(c.kind == 'O') & ((c.n > 0) | (c.oi > 0))].merge(keep, on=['sym', 'exp'])
                o = o[~o.sym.isin(['BANKNIFTY', 'FINNIFTY', 'MIDCPNIFTY', 'NIFTYNXT50', 'NIFTYIT', 'CNXIT', 'NFTYMCAP50', 'DJIA', 'S&P500', 'FTSE100'])]
                p = o.sym.map(px); w = np.where(o.sym == 'NIFTY', .10, .16); o = o[(o.k / p - 1).abs() <= w]
                o = pd.DataFrame({'sym': o.sym.astype(str), 'exp': o.exp, 'k': o.k.astype('float32'), 'call': o.call, **{q: o[q].astype('float32') for q in 'ohlcs'}, 'n': o.n.fillna(0).astype('int32'), 'oi': o.oi.fillna(0).astype('int64')}); o['d'] = pd.Timestamp(d)
                fr.append(o); n += 1
        except nse.NseError as e: bad.append(str(e))
    d += dt.timedelta(days=1)
x = pd.concat(fr).sort_values(['sym', 'exp', 'call', 'k', 'd']); x['sym'] = x.sym.astype('category')
x.to_parquet(f'out/opt_{y}q{q}.parquet', compression='zstd', compression_level=15, index=False)
print(y, n, 'days', len(x), 'rows', os.path.getsize(f'out/opt_{y}q{q}.parquet') // 2**20, 'MB', 'bad', bad)
