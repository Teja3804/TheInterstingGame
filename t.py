N="APLAPOLLO APOLLOHOSP AUBANK AUROPHARMA BANDHANBNK BDL BHARATFORG CGPOWER CHOLAFIN DELHIVERY DIVISLAB DMART GAIL GODREJPROP GVT&D HINDPETRO ICICIBANK INDIGO INDUSTOWER IOC JIOFIN KOTAKBANK LICI LODHA LT MAXHEALTH MAZDOCK MOTHERSON NATIONALUM PFC POWERINDIA SUNPHARMA TMPV WAAREEENER YESBANK".split()
import json,urllib.request,urllib.parse,http.cookiejar,time
s=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); s.addheaders=[("User-Agent","Mozilla/5.0"),("Accept","application/json,*/*")]
s.open("https://www.nseindia.com/get-quotes/derivatives?symbol=SBIN",timeout=20).read()
bad=0
for n,x in enumerate(N):
    time.sleep(.6)
    try: d=json.loads(s.open("https://www.nseindia.com/api/option-chain-v3?"+urllib.parse.urlencode(dict(type="Equity",symbol=x,expiry="25-Jan-2027")),timeout=20).read())
    except Exception as e:
        print("LOOK",x,repr(e)); bad+=1
        if bad>3: break
        continue
    R=d["records"]; u=R["underlyingValue"]; rows=sorted(R["data"],key=lambda r:abs(float(r["strikePrice"])-u))[:3]
    if n==0: print("LOOK",R.get("timestamp"),json.dumps(rows[0])[:1500])
    for r in rows:
        for k in("CE","PE"):
            q=r.get(k)
            if q: print("LOOK",json.dumps([x,u,r["strikePrice"],k,q.get("buyPrice1"),q.get("sellPrice1"),q.get("lastPrice"),q.get("totalTradedVolume")]))
