import json, glob, os
p = sorted(glob.glob('runs/sessions/*.jsonl'), key=os.path.getmtime, reverse=True)[0]
lines = [json.loads(l) for l in open(p, encoding='utf-8').read().splitlines() if l.strip()]
n = 0
for e in lines:
    if e.get('type') == 'message_start':
        m = e.get('message', {})
        print('message_start -> message 字段:', {k: str(v)[:30] for k, v in m.items()})
        n += 1
        if n >= 3:
            break
# 看一个 delta 和 message_end 的 id
for e in lines:
    if e.get('type') == 'delta':
        print('delta 示例:', {k: str(v)[:20] for k, v in e.items()})
        break
for e in lines:
    if e.get('type') == 'message_end':
        print('message_end 示例 keys:', list(e.keys()))
        break
