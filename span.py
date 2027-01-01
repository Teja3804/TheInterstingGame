import urllib.request,io,zipfile,re,sys,csv,time,datetime as dt
H={"User-Agent":"Mozilla/5.0","Accept":"*/*"}; y=int(sys.argv[1]); w=csv.writer(open(f"span_{y}.csv","w")); w.writerow("d sym p scan vol".split())
B="https://nsearchives.nseindia.com/archives/nsccl/span/nsccl.%s.s.zip"
def get(day):
    for n in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(B%day.strftime("%Y%m%d"),headers=H),timeout=90).read()
        except urllib.error.HTTPError as e:
            if e.code==404: return None
            time.sleep(5)
        except Exception: time.sleep(5)
pat=re.compile(r"<pfCode>([^<]+)</pfCode>.*?<p>([\d.]+)</p>.*?<priceScan>([\d.]+)</priceScan>\s*<volScan>([\d.]+)</volScan>",re.S)
mon=dt.date(y,1,1); mon-=dt.timedelta(days=mon.weekday()); n=0
while mon<=min(dt.date(y,12,31),dt.date(2026,12,31)):
    for k in (2,1,3,0,4):  # Wednesday first
        day=mon+dt.timedelta(days=k)
        if day.year!=y or day>dt.date(2026,12,31): continue
        b=get(day)
        if b is None: continue
        try: z=zipfile.ZipFile(io.BytesIO(b)); t=z.read(z.namelist()[0]).decode("latin1")
        except Exception as e: print("bad",day,repr(e)); continue
        c=0
        for blk in t.split("<phyPf>")[1:]:
            m=pat.search(blk.split("</phyPf>")[0])
            if m: w.writerow([day.isoformat(),*m.groups()]); c+=1
        n+=1; print("LOOK",day,c,len(b),flush=True); break
    mon+=dt.timedelta(days=7); time.sleep(.4)
print("LOOK files",n)
