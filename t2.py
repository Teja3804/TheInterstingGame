import sys,json,datetime as dt; sys.path.insert(0,'be')
from app.providers.nse_intraday import *
src=NseIntraday(); raw=json.loads(src._read(INDEX_CHART,{"functionName":"getIndexChart","index":"NIFTY 50","flag":"1D"}))["data"]
g=raw["grapthData"]; f=lambda p:(dt.datetime.fromtimestamp(p[0]/1000,dt.UTC).strftime("%d %H:%M:%S"),*p[1:])
print("LOOK close",raw["closePrice"],len(g)); print("LOOK first",[f(p) for p in g[:14]]); print("LOOK open",[f(p) for p in g if 9*3600+6*60<=p[0]//1000%86400<=9*3600+18*60]); print("LOOK late",[f(p) for p in g if p[0]//1000%86400>=15*3600+12*60])
o=json.loads(src._read(QUOTES,{"functionName":"getSymbolDerivativesData","symbol":"NIFTY"}))["data"] if 'QUOTES' in globals() else []
from app.providers.nse_live import QUOTES as Q
o=json.loads(src._read(Q,{"functionName":"getSymbolDerivativesData","symbol":"NIFTY"}))["data"]; print("LOOK underlying",{x["underlyingValue"] for x in o})
e=src.earlier()
for d in sorted(e)[-4:]: print("LOOK yahoo",d,e[d][0],e[d][1][:2],e[d][1][-5:])
