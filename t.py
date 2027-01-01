import urllib.request,time
H={"User-Agent":"Mozilla/5.0"}
for p in ["content/historical/DERIVATIVES/2022/JAN/fo03JAN2022bhav.csv.zip","content/historical/DERIVATIVES/2019/MAR/fo12MAR2019bhav.csv.zip"]:
    r=urllib.request.urlopen(urllib.request.Request("https://nsearchives.nseindia.com/"+p,headers=H),timeout=40); b=r.read(); print("LOOK",p,r.headers.get("Content-Type"),len(b)); time.sleep(2)
