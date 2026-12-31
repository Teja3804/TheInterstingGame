"""Read-only: NSE's public live futures prices beside the share prices, once."""
import http.cookiejar,json,time,urllib.request,urllib.parse,datetime
jar=http.cookiejar.CookieJar(); op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar)); op.addheaders=[("User-Agent","Mozilla/5.0"),("Accept","application/json,*/*")]
B='https://www.nseindia.com/'
def g(p,**q):
    time.sleep(.5)
    try: r=op.open(B+p+('?'+urllib.parse.urlencode(q) if q else ''),timeout=20); t=r.read().decode('utf8','ignore'); return r.status,t
    except Exception as e: return repr(e)[:120],''
print('LOOK first',g('get-quotes/derivatives',symbol='SBIN')[0])
B2='https://teja3804.github.io/TheInterstingGame/data/'
def site(n): return json.load(urllib.request.urlopen(f'{B2}{n}.json?x={time.time()}',timeout=60))
p,w,e=site('paper'),site('world'),site('events')
A={'PT':p,'WRT':w if 'positions' in w else w['account'],'PT+':e['pairs'][0]['account'],'WRT+':e['pairs'][1]['account']}
for k,a in A.items(): print('LOOK',k,a['account']['total_pnl'],a['generated_at_utc'])
fills={}
for a in A.values():
    for f in a['fills']:
        if f.get('estimate'): fills[f['symbol'],f['action'],f['reason'][:12]]=f
for (s,act,why),f in fills.items():
    _,t=g('api/NextApi/apiClient/GetQuoteApi',functionName='getSymbolDerivativesData',symbol=urllib.parse.unquote(s[:-3]))
    try: r=next(q for q in json.loads(t)['data'] if q.get('instrumentType')=='FUTSTK'); print('LOOK',s,act,f['side'],why,'site',round(f['price'],2),'NSE first trade',r['openPrice'],'high',r['highPrice'],'low',r['lowPrice'],f"{(f['price']/r['openPrice']-1)*100:+.2f}%")
    except Exception as x: print('LOOK',s,repr(x)[:80])
