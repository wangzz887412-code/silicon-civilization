import json, glob, os
from collections import Counter
p = sorted(glob.glob('runs/sessions/*.jsonl'), key=os.path.getmtime, reverse=True)[0]
lines = [json.loads(l) for l in open(p, encoding='utf-8').read().splitlines() if l.strip()]

# 乙国(sender=2) round=r2 的所有消息
msgs = []
for e in lines:
    if e.get('type') == 'message_start':
        m = e.get('message', {})
        if str(m.get('sender')) == '2' and m.get('round') == 'r2':
            msgs.append(m.get('id'))
print("乙国 r2 的消息 id:", msgs)

for mid in msgs:
    evs = [e for e in lines if e.get('id') == mid]
    print(f"\n=== {mid} 事件: {Counter(e.get('type') for e in evs)} ===")
    ans = ''.join(e.get('text', '') for e in evs if e.get('type') == 'delta' and e.get('field') != 'thinking')
    print(f"  delta answer 累积 {len(ans)} 字, 尾部: ...{ans[-60:]!r}")
    for e in evs:
        if e.get('type') == 'message_end':
            t = e.get('text') or ''
            print(f"  message_end text {len(t)} 字, 尾部: ...{t[-60:]!r}")
    # 该消息是否有 validation_failed
    vf = [e for e in lines if e.get('type') == 'validation_failed' and e.get('id') == mid]
    for v in vf:
        print(f"  validation_failed: {str(v.get('reason'))[:40]}")
