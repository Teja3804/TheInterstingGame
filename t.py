import urllib.request,io,zipfile,re
H={"User-Agent":"Mozilla/5.0","Accept":"*/*"}
g=lambda u: urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=60).read()
B="https://nsearchives.nseindia.com/archives/nsccl/"
for ymd in ("20121015","20180615","20261221"):
    z=zipfile.ZipFile(io.BytesIO(g(B+f"span/nsccl.{ymd}.s.zip"))); t=z.read(z.namelist()[0]).decode('latin1')
    print("LOOK",ymd,re.sub(r'\s+',' ',t[:1500]))
    i=t.find("<pfCode>RELIANCE</pfCode>"); print("LOOK A",i,re.sub(r'\s+',' ',t[i-200:i+1500]))
    i=t.find("<futPf>"); print("LOOK F",t.count("<futPf>"),re.sub(r'\s+',' ',t[i:i+1800]))
    for k in ("priceScan","<ccDef>","<scanRate>","<sdRate>","<cc>RELIANCE"): 
        i=t.find(k); print("LOOK K",k,t.count(k),re.sub(r'\s+',' ',t[max(0,i-100):i+500]))
for ymd in ("15102012","21122026"):
    t=g(B+f"volt/FOVOLT_{ymd}.csv").decode('latin1').split('\n'); print("LOOK V",t[0]); print("LOOK V",[x for x in t if ',RELIANCE' in x.replace(' ','')][:2])
