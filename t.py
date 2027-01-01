import json,urllib.request
b="https://teja3804.github.io/TheInterstingGame/data/"
j=lambda u: json.loads(urllib.request.urlopen(b+u,timeout=30).read())
print("LOOK",j("status.json")["snapshot"]["exported_at_utc"])
for a in j("options.json")["accounts"]: print("LOOK",a["key"],a["account"],json.dumps(a["orders"])[:300],json.dumps(a.get("trades") or a.get("positions") or a.get("open"))[:700],list(a))
