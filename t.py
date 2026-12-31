"""Read-only: NSE's public live futures prices beside the share prices, once."""
import http.cookiejar,json,time,urllib.request,urllib.parse,datetime
jar=http.cookiejar.CookieJar(); op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar)); op.addheaders=[("User-Agent","Mozilla/5.0"),("Accept","application/json,*/*")]
B='https://www.nseindia.com/'
def g(p,**q):
    time.sleep(.5)
    try: r=op.open(B+p+('?'+urllib.parse.urlencode(q) if q else ''),timeout=20); t=r.read().decode('utf8','ignore'); return r.status,t
    except Exception as e: return repr(e)[:120],''
print('LOOK first',g('get-quotes/derivatives',symbol='SBIN')[0]); print('LOOK utc',datetime.datetime.now(datetime.UTC))
for p,q in(('api/liveEquity-derivatives',dict(index='stock_fut')),('api/quote-derivative',dict(symbol='SBIN')),('api/NextApi/apiClient/GetQuoteApi',dict(functionName='getSymbolDerivativesData',symbol='SBIN')),('api/market-data-pre-open',dict(key='FO')),('api/equity-stockIndices',dict(index='SECURITIES IN F&O'))):
    s,t=g(p,**q); print('LOOK',p,s,len(t),t[:700].replace('\n',' '))
S='SBIN RELIANCE LODHA CGPOWER MUTHOOTFIN KOTAKBANK MPHASIS APOLLOHOSP TMPV ADANIPOWER ZYDUSLIFE RBLBANK NATIONALUM INDIGO BHEL UPL TATASTEEL YESBANK MAZDOCK LT DMART GODREJPROP TCS INFY HDFCBANK ICICIBANK ITC MARUTI AXISBANK SUNPHARMA HAL BEL TITAN WIPRO NTPC ONGC COALINDIA BPCL DLF VEDL HAVELLS VOLTAS DIXON TRENT POLICYBZR PAYTM'.split()
for s in S:
    a,t=g('api/NextApi/apiClient/GetQuoteApi',functionName='getSymbolDerivativesData',symbol=s)
    try:
        for x in json.loads(t)['data']:
            if x.get('instrumentType')=='FUTSTK' : print('LOOKF',json.dumps({k:x.get(k) for k in('underlying','expiryDate','lastPrice','underlyingValue','openPrice','prevClose','closePrice','totalTradedVolume')})); break
    except Exception as e: print('LOOKE',s,a,repr(e)[:80],t[:100])
print('LOOK utc',datetime.datetime.now(datetime.UTC))
