import time,datetime as dt,json,yfinance as yf
from playwright.sync_api import sync_playwright
S=['POLICYBZR.NS','MAZDOCK.NS','MARUTI.NS','BDL.NS','APOLLOHOSP.NS','^NSEI']
JS='''(S)=>{window.L=[];window.E=[];for(const v of ['?version=2','']){try{const w=new WebSocket('wss://streamer.finance.yahoo.com/'+v);
w.onopen=()=>{E.push(v+' open');w.send(JSON.stringify({subscribe:S}))};w.onclose=e=>E.push(v+' close '+e.code+' '+e.reason);w.onerror=()=>E.push(v+' error');
w.onmessage=m=>{L.push([v,Date.now(),typeof m.data==='string'?m.data:'binary'])}}catch(x){E.push(v+' '+x)}}}'''
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(); pg.on('console',lambda m:print('console',m.text[:200])); pg.goto('https://teja3804.github.io/TheInterstingGame/'); print('origin',pg.evaluate('location.origin'))
    pg.evaluate(JS,S); pg.wait_for_timeout(90000); E=pg.evaluate('E'); L=pg.evaluate('L'); print(E); print('messages',len(L)); [print(x) for x in L[:6]]
    b.close()
from yfinance import pricing_pb2
import base64
from collections import defaultdict
seen=defaultdict(list)
for v,t,d in L:
    try:
        raw=json.loads(d)['message'] if v else d; q=pricing_pb2.PricingData(); q.ParseFromString(base64.b64decode(raw)); seen[v,q.id].append((round(t/1000-(q.time/1000 if q.time>1e11 else q.time),1),round(q.price,2),q.market_hours,q.exchange,round(q.previous_close,2)))
    except Exception as e: print('decode',repr(e)[:150]); break
for k,x in seen.items(): print(k,len(x),'updates; delay s',sorted(a[0] for a in x)[len(x)//2],'last',x[-1])
for s in S[:3]:
    i=yf.Ticker(s).get_info(); print(s,i.get('regularMarketPrice'),dt.datetime.fromtimestamp(i.get('regularMarketTime'),dt.UTC),'exchangeDataDelayedBy',i.get('exchangeDataDelayedBy'),i.get('quoteSourceName'),dt.datetime.now(dt.UTC))
