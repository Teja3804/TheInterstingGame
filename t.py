import json,re,urllib.request
b="https://teja3804.github.io/TheInterstingGame/"
g=lambda u: urllib.request.urlopen(b+u,timeout=30).read().decode()
print("LOOK",json.loads(g("data/status.json"))["snapshot"]["exported_at_utc"])
d=json.loads(g("data/options.json")); n=d["nifty"]; print("LOOK",{k:n[k] for k in n if k not in("rules",)})
for a in d["accounts"]: print("LOOK",a["key"],a.get("new_trades"),"value",a["account"]["value"],"open",len(a["positions"]),[(o["action"],o["symbol"]) for o in a["orders"]])
print("LOOK together",len(json.loads(g("data/together.json"))["accounts"])); js=g(re.findall(r"assets/index-[^\"]+\.js",g(""))[0]); print("LOOK page",  "The next decision" in js, "four earlier accounts" in js)
for f in ("paper.json","world.json"): 
    a=json.loads(g("data/"+f)); a=a.get("account") or a; print("LOOK",f,a.get("value"))
