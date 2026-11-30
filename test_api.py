import json, urllib.request
d = json.load(urllib.request.urlopen("http://127.0.0.1:8791/api/state"))
print("阶段:", d["phase"], "| 公共流:", len(d["public"]), "| 思考长度:", d["think_len"])
print("--- 公共频道消息（国家标注）---")
for m in d["public"]:
    print(f"  [{m['nation']}] {m['kind']} {m['round']} | {m['text'][:28]!r}")
for seat in ("1", "2", "3"):
    t = json.load(urllib.request.urlopen(f"http://127.0.0.1:8791/api/think?seat={seat}"))
    tot = sum(len(x["thinking"]) for x in t["items"])
    print(f"{t['seat']}国思考: {len(t['items'])}条 共{tot}字")
