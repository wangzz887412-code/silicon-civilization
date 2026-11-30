"""追加第二梯队候选模型到 data/models.json（只加不重复）。"""
import json, os

BASE = "https://ailab.gbu.edu.cn/v1"
KEY = "sk-23a6a1644c38ecbd70e7ad1a153ecadaf603d07f3c131e04"
EXTRA = [
    "gpt-5.4", "gpt-5.5", "gpt-5.6-luna", "gpt-5.6-sol",
    "deepseek-chat", "deepseek-v4-flash", "deepseek-v4-pro",
    "deepseek-flash", "deepseek-v4-1-flash",
    "glm-5.2", "glm-5.1", "glm-4.6", "glm-5.3-flash-se", "glm-5.3-flash",
    "qwen3.8-flash-se", "gpt-6-luna-nostream", "gpt-4o-mini", "kimi-k3",
]

path = "data/models.json"
with open(path, encoding="utf-8") as f:
    data = json.load(f)
existing = {m["id"] for m in data["models"]}
added = 0
for m in EXTRA:
    if m in existing:
        continue
    data["models"].append({
        "id": m, "name": m, "protocol": "chat_completions",
        "provider": "custom", "api_base": BASE, "model": m,
        "api_key": KEY, "temperature": 0.7, "max_tokens": 4096,
        "notes": "核废水候选", "created_at": "2026-11-29",
    })
    added += 1
with open(path, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
print("added", added, "total", len(data["models"]))
