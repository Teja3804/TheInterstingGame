import json,time,urllib.request,urllib.parse,http.cookiejar,datetime as dt
jar=http.cookiejar.CookieJar(); s=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar)); s.addheaders=[("User-Agent","Mozilla/5.0"),("Accept","application/json,*/*"),("Referer","https://www.nseindia.com/")]
def get(u,data=None,h={}):
    time.sleep(.7)
    try:
        r=s.open(urllib.request.Request(u,data=data,headers=h),timeout=25); return r.status,r.read().decode('utf-8','replace')
    except Exception as e: return repr(e)[:150],(e.read().decode('utf-8','replace')[:200] if hasattr(e,'read') else '')
B="https://www.nseindia.com/"
print("LOOK first",get(B+"get-quotes/derivatives?symbol=NIFTY")[0])
c,t=get(B+"api/NextApi/apiClient/GetQuoteApi?"+urllib.parse.urlencode(dict(functionName="getSymbolDerivativesData",symbol="NIFTY")))
print("LOOK deriv",c,len(t))
try:
    d=json.loads(t)["data"]; print("LOOK n",len(d),{k:sum(x.get('instrumentType')==k for x in d) for k in {x.get('instrumentType') for x in d}}); o=[x for x in d if x.get('instrumentType')=='OPTIDX']; o.sort(key=lambda x:-float(x.get('totalTradedVolume') or 0)); print("LOOK row",json.dumps(o[0])); ident=o[0].get('identifier'); print("LOOK exp",sorted({x['expiryDate'] for x in o},key=lambda z:dt.datetime.strptime(z,'%d-%b-%Y'))[:8])
except Exception as e: print("LOOK err",repr(e),t[:300]); ident="OPTIDXNIFTY05-01-2027CE25300.00"
for nm,u in {
 "chain":B+"api/option-chain-v3?"+urllib.parse.urlencode(dict(type="Indices",symbol="NIFTY",expiry="05-Jan-2027")),
 "contract info":B+"api/option-chain-contract-info?symbol=NIFTY",
 "chart old":B+"api/chart-databyindex?"+urllib.parse.urlencode(dict(index=ident)),
 "chart next":B+"api/NextApi/apiClient/GetQuoteApi?"+urllib.parse.urlencode(dict(functionName="getSymbolChartData",symbol=ident,days="1D")),
 "chart next 2":B+"api/NextApi/apiClient/GetQuoteApi?"+urllib.parse.urlencode(dict(functionName="getIntradayChartData",identifier=ident)),
 "index chart":B+"api/NextApi/apiClient/indexTrackerApi?"+urllib.parse.urlencode(dict(functionName="getIndexChart",index="NIFTY 50",flag="1D")),
 "index old":B+"api/chart-databyindex?"+urllib.parse.urlencode(dict(index="NIFTY 50",indices="true")),
}.items():
    c,t=get(u); print("LOOK",nm,c,len(t),t[:420].replace("\n"," "),"...",t[-160:].replace("\n"," "))
print("LOOK charting",get("https://charting.nseindia.com/")[0])
for nm,u,b in (("dyn","https://charting.nseindia.com/v1/exchanges/symbolsDynamic",dict(symbol="NIFTY",segment="FO")),("search","https://charting.nseindia.com/v1/exchanges/symbolsDynamic?symbol=NIFTY&segment=FO",None)):
    c,t=get(u,json.dumps(b).encode() if b else None,{"Content-Type":"application/json"} if b else {}); print("LOOK",nm,c,len(t),t[:500])
y=get("https://query1.finance.yahoo.com/v8/finance/chart/%5ENSEI?interval=1m&range=5d"); print("LOOK yahoo",y[0],len(y[1]),y[1][:300])
