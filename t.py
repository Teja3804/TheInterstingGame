import urllib.request,time
H={"User-Agent":"Mozilla/5.0"}
for p in ["content/historical/DERIVATIVES/2022/JAN/fo03JAN2022bhav.csv.zip","content/historical/DERIVATIVES/2015/MAR/fo10MAR2015bhav.csv.zip","content/fo/BhavCopy_NSE_FO_0_0_0_20240708_F_0000.csv.zip","content/fo/BhavCopy_NSE_FO_0_0_0_20220103_F_0000.csv.zip","archives/fo/bhav/fo030122.zip"]:
    try:
        r=urllib.request.urlopen(urllib.request.Request("https://nsearchives.nseindia.com/"+p,headers=H),timeout=40); b=r.read(); print("LOOK",p,r.status,r.headers.get("Content-Type"),len(b),b[:160])
    except Exception as e: print("LOOK",p,repr(e)[:200])
    time.sleep(2)
