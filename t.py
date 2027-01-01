import urllib.request,io,zipfile
H={"User-Agent":"Mozilla/5.0","Accept":"*/*"}
def g(u):
    try:
        b=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=40).read(); return b
    except Exception as e: return repr(e)
B="https://nsearchives.nseindia.com/"
for ymd in ("20121015","20150615","20180615","20200316","20231016","20251015","20261230"):
    y,m,d=ymd[:4],ymd[4:6],ymd[6:]
    for n,u in (("volt",f"archives/nsccl/volt/FOVOLT_{d}{m}{y}.csv"),("span",f"archives/nsccl/span/nsccl.{ymd}.s.zip"),("ael",f"archives/exposurelimit/ael_{d}{m}{y}.csv"),("sec_ban",f"archives/fo/mkt/fo{d}{m}{y}.zip")):
        b=g(B+u)
        if isinstance(b,str): print("LOOK",ymd,n,b[:90])
        else:
            t=b[:260] if not b[:2]==b'PK' else [(z.filename,z.file_size) for z in zipfile.ZipFile(io.BytesIO(b)).infolist()][:6]
            print("LOOK",ymd,n,len(b),t)
