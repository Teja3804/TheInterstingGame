import json,re,urllib.request
b="https://teja3804.github.io/TheInterstingGame/"
g=lambda u: urllib.request.urlopen(b+u,timeout=30).read().decode()
j=lambda u: json.loads(g("data/"+u))
print("LOOK",j("status.json")["snapshot"]["exported_at_utc"])
d=j("together.json"); print("LOOK",d["trades"],d["different"],d["margin"],d["all_wrong"],d["stocks"][:2])
p=j("paper.json"); t=p["backtest"]; print("LOOK",p["account"]["value"],t["shaken"],t.get("redrawn"))
e=j("exits.json"); print("LOOK",e["verdict"]["state"],[x["group"] for x in e["study"]["swaps"]])
o=j("options.json"); print("LOOK",[(a["key"],a["account"]["value"],len(a["orders"]),sum(x["margin"] for x in a["orders"])) for a in o["accounts"]],len(o["accounts"][0]["rules"]))
js=re.findall(r'assets/index-[^"]+\.js',g(""))[0]; s=g(js); print("LOOK","accounts together" in s,"some trades would have to close" in s)
