import obs_server as o
o.refresh()
s = o.snapshot()
print("阶段:", s["round"], "|", s["round_sub"])
print("文件:", s["file"], "| 消息流数:", len(s["streams"]))
print("--- 前12条 ---")
for x in s["streams"][:12]:
    a = x["answer"][:40].replace("\n", " ")
    print(f"[{x['nation']}] {x['kind']} 答{len(x['answer'])}字 思{x['thinking_len']}字 | {a}")
