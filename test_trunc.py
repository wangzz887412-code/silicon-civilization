import obs_server as o
o.refresh()
print("乙国（sender=2）公共频道发言完整性：")
for mid, meta in o.state["id_map"].items():
    if meta.get("channel") == "public" and str(meta.get("sender")) == "2":
        s = o.state["streams"][mid]
        tail = s["answer"][-70:].replace("\n", " ")
        print(f"  {mid} {meta.get('round')} 答{len(s['answer'])}字 done={s['done']}")
        print(f"      尾部: ...{tail}")
