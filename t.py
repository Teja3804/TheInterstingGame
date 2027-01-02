# The account's own code on NSE's charts of the last session, as if 1 Jan 2027 were the day before expiry
import sys,json,datetime as dt,pathlib,copy; sys.path.insert(0,'be')
import app.services.nifty_options as s
from app.core import nifty_options as core, nifty_swings as sw
from app.providers.nse_intraday import NseIntraday
from app.config import get_settings
cfg=get_settings(); src=NseIntraday(); day=src.today(); print("LOOK day",day.day,"open",day.open,"known",day.known,"closes",day.closes()[:2],day.closes()[-2:],[day.index(m) for m in (355,359,360,365,374)])
ex=src.expiries(); print("LOOK expiries",ex[:4])
pathlib.Path('data').mkdir(exist_ok=True); s.REPO_ROOT=pathlib.Path('.'); import shutil; shutil.copy('seeds/nifty-swings.parquet','data/')
svc=s.NiftyOptionsService(cfg,src); hist={"swings":[]}
before=svc._swings(hist,day.day); print("LOOK swings before",len(before),before[-1]); 
m=sw.measure(day.day.isoformat(),day.open,day.closes(),before[-1].close); print("LOOK measured from NSE",m); import pandas as pd; t=pd.read_parquet('data/nifty-swings.parquet'); print("LOOK same day in the table",t[t.date==day.day.isoformat()].values.tolist())
st=core.State(value=5e6); seen,plan=svc._replay(st,hist,day,ex); print("LOOK real plan: sessions left",plan.sessions_left,"fills",len(seen.fills))
ask=s.gauge(before,day.day.isoformat(),1,day.open,day.closes(),svc.cfg.day_profile); st=core.State(value=5e6)
seen=core.run(svc.rules,st,core.Plan(day.day,ex[0],1,ask),day,day.known)
print("LOOK pretend: gauges",seen.gauges,"notes",seen.notes,"finished",seen.finished,"failed",day.failed)
for f in seen.fills: print("LOOK",f)
print("LOOK centre",st.centre,"value",round(st.value),"margin",round(core.margin(svc.rules,st.legs,day.closes()[-1],day.day,ex[0],True)) if st.legs else 0)
for mm in (365,): print("LOOK straddle",core.straddle(svc.rules,day,ex[0],day.index(mm),mm))
e=src.earlier(); print("LOOK yahoo sessions",len(e),sorted(e)[-3:],[len(e[k][1]) for k in sorted(e)[-3:]],e[sorted(e)[-1]][0])
