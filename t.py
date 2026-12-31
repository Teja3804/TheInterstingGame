import json,urllib.request
b="https://teja3804.github.io/TheInterstingGame/"
g=lambda u: urllib.request.urlopen(b+u,timeout=30).read().decode()
print("LOOK",json.loads(g("data/status.json"))["snapshot"]["exported_at_utc"])
d=json.loads(g("data/options.json")); print("LOOK",[(a["key"],a["account"] is None,(a["backtest"] or {}).get("avg_month")) for a in d["accounts"]])
import re; js=re.findall(r'assets/index-[^"]+\.js',g(""))[0]; print("LOOK options page in the app:","Selling options on ranked stocks" in g(js))
p=json.loads(g("data/paper.json"))["account"]; print("LOOK",p["value"],p["as_of"])
