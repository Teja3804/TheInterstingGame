import json,urllib.request,http.cookiejar
s=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); s.addheaders=[("User-Agent","Mozilla/5.0"),("Accept","application/json,*/*")]
s.open("https://www.nseindia.com/get-quotes/derivatives?symbol=SBIN",timeout=20).read()
def get(q):
    try: return s.open("https://www.nseindia.com/api/NextApi/apiClient/GetQuoteApi?"+q,timeout=20).read().decode('utf-8-sig')
    except Exception as e: return repr(e)
for sym in ('SBIN','BHEL'):
    t=get("functionName=getSymbolDerivativesData&symbol="+sym); print("LOOK",sym,len(t))
    try:
        d=json.loads(t)["data"]; print("LOOK",len(d),{r.get("instrumentType") for r in d}); o=[r for r in d if r.get("instrumentType")!="FUTSTK"]; print("LOOK",json.dumps(o[0]) if o else "no options"); o.sort(key=lambda r:-(r.get("totalTradedVolume") or 0)); print("LOOK",json.dumps(o[:2])); print("LOOK",sorted({r["expiryDate"] for r in o}))
    except Exception as e: print("LOOK",repr(e),t[:300])
for q in ("functionName=getOptionChainData&symbol=SBIN&params=expiryDate=27-Jan-2027","functionName=getOptionChainDropdown&symbol=SBIN"):
    print("LOOK",q,get(q)[:900])
o=[r["identifier"] for r in o[:1]]
print("LOOK",get("functionName=getDerivativesMarketDepth&identifier="+(o[0] if o else ""))[:900])
for u in ("https://www.nseindia.com/api/option-chain-v3?type=Equity&symbol=SBIN&expiry=27-Jan-2027","https://www.nseindia.com/api/option-chain-contract-info?symbol=SBIN"):
    try: print("LOOK",u[28:60],s.open(u,timeout=20).read()[:1500])
    except Exception as e: print("LOOK",u[28:60],repr(e))
