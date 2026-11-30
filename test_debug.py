import obs_server as o
o.refresh()
print("id_map 大小:", len(o.state["id_map"]), "| streams 大小:", len(o.state["streams"]))
print("--- id_map 前6条 ---")
for k in list(o.state["id_map"].keys())[:6]:
    print(" ", k, o.state["id_map"][k])
print("--- streams 前6条 ---")
for k in list(o.state["streams"].keys())[:6]:
    s = o.state["streams"][k]
    print(" ", k, "answer", len(s["answer"]), "thinking", len(s["thinking"]))
print("--- id_map 的 key 是否都在 streams? ---")
print("  仅在id_map:", len(set(o.state["id_map"]) - set(o.state["streams"])))
print("  仅在streams:", len(set(o.state["streams"]) - set(o.state["id_map"])))
