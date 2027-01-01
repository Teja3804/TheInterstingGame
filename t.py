import json,urllib.request
b="https://teja3804.github.io/TheInterstingGame/data/"
j=lambda u: json.loads(urllib.request.urlopen(b+u,timeout=30).read())
print("LOOK",j("status.json")["snapshot"]["exported_at_utc"])
d=j("together.json"); print("LOOK",{k:v for k,v in d.items() if k!="stocks"})
for a in j("options.json")["accounts"]:
    x=a["account"]; print("LOOK",a["key"],x["value"],x["as_of"],len(a["positions"]),len(a["orders"]),[p["symbol"][:-3] for p in a["positions"]],a["backtest"])
js=urllib.request.urlopen(b.replace("data/","")).read().decode(); import re; s=urllib.request.urlopen(b.replace("data/","")+re.findall(r"assets/index-[^\"]+\.js",js)[0]).read().decode(); print("LOOK page has the new line:", "different bets," in s and "Once the" in s)
for f in ("paper.json","world.json","events.json"):
    p=j(f); t=json.dumps(p); print("LOOK",f,list(p)[:30],"IDEA" in t)
p=j("paper.json"); print("LOOK",p["account"]["value"],[ (k,len(v)) for k,v in p.items() if isinstance(v,list)], {k:p["backtest"].get(k) for k in ("shaken","redrawn")})
