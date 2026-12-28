"""Which past data on big deals, insider trades and analyst estimates is free? Reads samples, saves nothing."""
import requests,time,json
s=requests.Session(); s.headers.update({'User-Agent':'Mozilla/5.0','Accept':'application/json,text/plain,*/*'}); s.get('https://www.nseindia.com/companies-listing/corporate-filings-insider-trading',timeout=25)
def t(n,u):
    try:
        r=s.get(u,timeout=60); 
        try: d=r.json(); d=d.get('data',d) if isinstance(d,dict) else d; print('LOOK',n,r.status_code,len(d),json.dumps(d[0])[:700] if len(d) and isinstance(d,list) else str(d)[:200])
        except Exception: print('LOOK',n,r.status_code,r.text[:100].replace('\n',' '))
    except Exception as e: print('LOOK',n,'ERR',str(e)[:120])
    time.sleep(2)
for y in(2012,2016,2020,2026):
    a,b=f'01-02-{y}',f'28-02-{y}'
    for k in('bulk_deals','block_deals'): t(f'{k} {y}',f'https://www.nseindia.com/api/historicalOR/bulk-block-short-deals?optionType={k}&from={a}&to={b}')
    t(f'insider {y}',f'https://www.nseindia.com/api/corporates-pit?index=equities&from_date={a}&to_date={b}')
import yfinance as yf
for q in('RELIANCE.NS','TCS.NS'):
    x=yf.Ticker(q)
    for k in('upgrades_downgrades','earnings_dates','eps_trend','eps_revisions','recommendations'):
        try: d=getattr(x,k); print('LOOK',q,k,None if d is None else d.shape,'' if d is None or not len(d) else (str(d.index[-1]),str(d.index[0]),d.head(2).to_dict('records')))
        except Exception as e: print('LOOK',q,k,'ERR',str(e)[:120])
