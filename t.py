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
seen={}
for a in A.values():
    for x in a['positions']: seen[x['symbol']]=x
D=[]
for s,x in seen.items():
    _,t=g('api/NextApi/apiClient/GetQuoteApi',functionName='getSymbolDerivativesData',symbol=s[:-3])
    r=next(q for q in json.loads(t)['data'] if q.get('instrumentType')=='FUTSTK'); est=x['close_price']*r['underlyingValue']/x['close_spot']; d=(est/r['lastPrice']-1)*100; D.append(abs(d)); print('LOOK',s,'page now',round(est,2),'NSE',r['lastPrice'],f'{d:+.2f}%')
D.sort(); print('LOOK median %.2f worst %.2f n %d'%(D[len(D)//2],D[-1],len(D)))
